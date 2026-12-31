import gzip
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import socket
from threading import Event, Thread
from urllib.parse import urlsplit

import pytest

from codex_usage_hud import provider_gateway as gateway, provider_proxy_service
from codex_usage_hud.provider_gateway_auth import GATEWAY_AUTH_HEADER
from codex_usage_hud.provider_privacy import UNCHECKED_ATTACHMENTS_HEADER, MaskedSse, RequestMask, normalize_terms
from codex_usage_hud.provider_proxy import DetachedProviderProxyRelay, PRIVACY_MASKING_CAPABILITY, ProviderProxyRelay


def _sse(event, **fields):
    return f"event: {event}\r\ndata: ".encode() + json.dumps({"type": event, **fields}).encode() + b"\r\n\r\n"


def test_rules_mask_text_without_changing_protocol_fields():
    mask = RequestMask(("内测项目 X",), secrets_enabled=True, personal=True)
    original = "密码：\"含 空格的口令\"，联系 person@example.test，手机号 +86 13912345678，项目：内测项目 X"
    payload = {
        "model": "内测项目 X",
        "input": [
            {"role": "user", "content": [{"type": "input_text", "text": original}]},
            {"type": "function_call", "arguments": '{"access_token":"synthetic example","n":5}'},
            {"type": "reasoning", "encrypted_content": "person@example.test"},
        ],
        "instructions": "Leave DB_PASSWORD=${DB_PASSWORD} and mask DB_PASSWORD=hello-world\nhello-world",
    }
    wire = json.loads(mask.mask_body(json.dumps(payload).encode()))
    masked = wire["input"][0]["content"][0]["text"]
    for value in ("含 空格的口令", "person@example.test", "13912345678", "内测项目 X"):
        assert value not in masked
    assert mask.restore_text(masked) == original
    assert wire["model"] == payload["model"]
    assert wire["input"][2] == payload["input"][2]
    assert "${DB_PASSWORD}" in wire["instructions"]
    assert "hello-world" not in wire["instructions"]
    arguments = json.loads(wire["input"][1]["arguments"])
    assert arguments["n"] == 5
    assert mask.restore_text(arguments["access_token"]) == "synthetic example"


def test_preview_uses_independent_categories_and_literal_draft_terms():
    terms = normalize_terms("张小明，Nightjar\n git.example.internal ,Nightjar\n")
    assert terms == ("张小明", "Nightjar", "git.example.internal")
    sample = "NIGHTJAR password: demo-secret\n邮箱 demo@example.com，手机号 13912345678"
    terms_only = RequestMask(terms, ignore_case=True).preview(sample)
    assert terms_only["hitCount"] == 1
    assert "NIGHTJAR" not in terms_only["text"]
    assert "demo-secret" in terms_only["text"]
    assert "demo@example.com" in terms_only["text"]
    assert RequestMask(terms).preview(sample)["hitCount"] == 0
    personal = RequestMask((), personal=True).preview(sample)
    assert personal["hitCount"] == 2
    assert "demo-secret" in personal["text"]
    secrets = RequestMask((), secrets_enabled=True).preview(sample)
    assert secrets["hitCount"] == 1
    assert "demo-secret" not in secrets["text"]
    assert "demo@example.com" in secrets["text"]


def test_personal_rules_validate_numeric_ids_and_skip_lookalikes():
    mask = RequestMask((), personal=True)
    sample = ("身份证 11010519491231002X，银行卡 4111 1111 1111 1111，IBAN GB82 WEST 1234 5698 7654 32\n"
              "订单号 13900000001，/users/13900000002，共 13900000003 条，13900000004 bytes，"
              "校验失败 110105194912310029 和 4111 1111 1111 1112")
    preview = mask.preview(sample)
    assert preview["hitCount"] == 3
    for retained in ("13900000001", "13900000002", "13900000003", "13900000004", "110105194912310029",
                     "4111 1111 1111 1112"):
        assert retained in preview["text"]


def test_stream_preserves_event_order_and_restores_split_markers_and_incomplete_literals():
    mask = RequestMask(("private sample",))
    token = json.loads(mask.mask_body(b'{"input":"private sample"}'))["input"]
    stream = MaskedSse(mask)
    text_event = "response.output_text.delta"
    common = {"item_id": "msg_1", "content_index": 0, "output_index": 0}
    frames = (
        _sse(text_event, delta="begin " + token[:6], sequence_number=1, **common)
        + _sse("response.reasoning_summary_text.delta", delta="kept", sequence_number=2)
        + _sse(text_event, delta=token[6:22], sequence_number=3, **common)
        + _sse(text_event, delta=token[22:] + " {{HUD_", sequence_number=4, **common)
        + _sse("response.output_text.done", text="begin " + token + " {{HUD_", sequence_number=5, **common)
    )
    transformed = b"".join(stream.feed(frames[i:i + 7]) for i in range(0, len(frames), 7)) + stream.finish()
    events = [json.loads(line[6:]) for line in transformed.splitlines() if line.startswith(b"data: ")]
    assert [event["sequence_number"] for event in events] == [1, 2, 3, 4, 5]
    assert "".join(event["delta"] for event in events if event["type"] == text_event) == "begin private sample {{HUD_"
    assert events[-1]["text"] == "begin private sample {{HUD_"


def test_masking_refuses_to_enable_on_an_older_relay(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(
        'model_provider = "test"\n[model_providers.test]\nname = "Test"\n'
        'base_url = "https://example.test/v1"\nwire_api = "responses"\n'
        'experimental_bearer_token = "test-only"\n',
        encoding="utf-8",
    )

    class OldRelay(ProviderProxyRelay):
        def require_privacy_masking(self, endpoint, metadata, config_path):
            raise RuntimeError("unsupported")

    relay = OldRelay()
    try:
        gateway.activate_gateway(path, relay)
        config_before = path.read_bytes()
        with pytest.raises(RuntimeError, match="unsupported"):
            gateway.set_privacy_masking(True, "private sample", path=path, relay=relay)
        assert gateway.privacy_masking_status(path) == {
            "enabled": False, "secrets_enabled": False, "personal": False, "ignore_case": False,
            "block_attachments": False, "termCount": 0,
        }
        assert path.read_bytes() == config_before
    finally:
        relay.close()


def test_capability_check_does_not_trust_echoes_or_replace_an_unsupported_helper(tmp_path, monkeypatch):
    client = provider_proxy_service.ProviderProxyServiceClient(57324, state_path=tmp_path / "proxy.json")
    endpoint = "http://127.0.0.1:57324/codex_hud/v1"
    actions = []

    def call(action, payload=None):
        actions.append(action)
        if action == "route":
            return {"endpoint": endpoint, "metadata": payload["metadata"]}
        return {"version": 4, "reloadSupported": False, "activeRequests": 0}

    monkeypatch.setattr(client, "ensure", lambda **_: None)
    monkeypatch.setattr(client, "_call", call)
    with pytest.raises(RuntimeError, match="不支持脱敏或热切换"):
        client.require_privacy_masking(endpoint, {PRIVACY_MASKING_CAPABILITY: True}, tmp_path / "config.toml")
    assert actions == ["route", "health"]


@pytest.mark.parametrize("inflight", [False, True])
def test_enable_privacy_hot_swaps_old_handler_on_same_listener(tmp_path, monkeypatch, inflight):
    calls = []
    release = Event()

    class Upstream(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append(payload["input"])
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(b"data: first\n\n")
            self.wfile.flush()
            if payload["input"] == "start old stream":
                release.wait(10)
            self.wfile.write(b"data: last\n\n")

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    path = tmp_path / "config.toml"
    path.write_text(
        'model_provider = "test"\n[model_providers.test]\nname = "Test"\n'
        f'base_url = "http://127.0.0.1:{server.server_port}/v1"\nwire_api = "responses"\n'
        'experimental_bearer_token = "test-only"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(provider_proxy_service, "PROTOCOL_VERSION", 4)
    relay = DetachedProviderProxyRelay(port - 1, state_path=tmp_path / "relay.json")
    helper = provider_proxy_service._start_helper(tmp_path / "gateway-relay.json", port)
    route = helper.route

    def legacy_route(metadata, config_path):
        endpoint = route(metadata, config_path)
        metadata.pop(PRIVACY_MASKING_CAPABILITY, None)
        return endpoint

    monkeypatch.setattr(helper, "route", legacy_route)
    old_client = None
    try:
        gateway.activate_gateway(path, relay)
        config_before = path.read_bytes()
        info = gateway.gateway_info(path)
        address = urlsplit(info["endpoint"])
        client = relay._gateway_service
        original_call = client._call
        actions = []

        def track(action, payload=None):
            actions.append(action)
            return original_call(action, payload)

        monkeypatch.setattr(client, "_call", track)

        def send(conn, text):
            conn.request("POST", address.path + "/responses", json.dumps({"input": text}), {
                GATEWAY_AUTH_HEADER: info["token"], "session_id": "10000000-0000-4000-8000-000000000001",
            })
            return conn.getresponse()

        if inflight:
            old_client = http.client.HTTPConnection(address.hostname, address.port, timeout=5)
            old_stream = send(old_client, "start old stream")
            assert old_stream.readline() == b"data: first\n"
        before = client._call("health")
        assert before["activeRequests"] == int(inflight)
        assert before["version"] == 4

        assert gateway.set_privacy_masking(True, "private sample", path=path, relay=relay)["enabled"]
        assert path.read_bytes() == config_before
        after = client._call("health")
        assert after["pid"] == before["pid"] and after["version"] == 4
        assert after["generation"] != before["generation"]
        assert after["activeRequests"] == int(inflight)
        assert after["retiredGenerations"] == int(inflight)

        new_client = http.client.HTTPConnection(address.hostname, address.port, timeout=5)
        try:
            new_stream = send(new_client, "test private sample")
            assert new_stream.status == 200
            assert b"data: last" in new_stream.read()
            assert "private sample" not in calls[-1] and "{{HUD_PRIVATE_" in calls[-1]
        finally:
            new_client.close()

        assert gateway.set_privacy_masking(True, "private sample", path=path, relay=relay)["enabled"]
        assert actions.count("reload") == 1
        if inflight:
            assert not release.is_set()
            release.set()
            assert old_stream.read() == b"\ndata: last\n\n"
    finally:
        release.set()
        if old_client:
            old_client.close()
        relay.close()
        helper.close()
        helper.reload_manager.close()
        server.shutdown()
        server.server_close()
        worker.join(2)


@pytest.mark.parametrize("streaming", [False, True])
def test_gateway_masks_before_upstream_and_restores_only_response_text(tmp_path, streaming):
    calls = []

    class Upstream(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append((body, self.headers["Authorization"], self.headers["Accept-Encoding"]))
            text = body["input"]
            if isinstance(text, list):
                text = text[-1]["content"][0]["text"]
            marker = text.split(": ", 1)[1]
            self.send_response(200)
            self.send_header(UNCHECKED_ATTACHMENTS_HEADER, "spoof")
            if streaming:
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for part in (marker[:10], marker[10:]):
                    self.wfile.write(_sse("response.output_text.delta", delta=part, item_id="msg_1"))
            else:
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"output": [
                    {"type": "message", "content": [{"type": "output_text", "text": marker}]},
                    {"type": "function_call", "arguments": marker},
                ]}).encode())

    server = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    relay = ProviderProxyRelay()
    path = tmp_path / "config.toml"
    path.write_text(
        'model_provider = "test"\n[model_providers.test]\nname = "Test"\n'
        f'base_url = "http://127.0.0.1:{server.server_port}/v1"\nwire_api = "responses"\n'
        'experimental_bearer_token = "authorized-for-upstream"\n',
        encoding="utf-8",
    )
    try:
        gateway.activate_gateway(path, relay)
        assert gateway.privacy_masking_status(path)["enabled"] is False
        settings = gateway.set_privacy_masking(True, "private sample", secrets_enabled=True, path=path, relay=relay)
        assert gateway.privacy_masking_status(path) == settings
        assert "terms" not in settings
        assert gateway.privacy_masking_status(path, include_terms=True)["terms"] == "private sample"
        info = gateway.gateway_info(path)
        endpoint = urlsplit(info["endpoint"])

        def request(payload):
            conn = http.client.HTTPConnection(endpoint.hostname, endpoint.port, timeout=3)
            try:
                conn.request("POST", endpoint.path + "/responses", gzip.compress(json.dumps(payload).encode()), {
                    GATEWAY_AUTH_HEADER: info["token"], "Content-Encoding": "gzip",
                    "session_id": "10000000-0000-4000-8000-000000000001",
                })
                response = conn.getresponse()
                return response.status, response.read(), response.getheader(UNCHECKED_ATTACHMENTS_HEADER)
            finally:
                conn.close()

        status, response, unchecked = request({"input": "password: private sample"})
        assert status == 200
        assert unchecked is None
        sent, auth, encoding = calls[0]
        assert "private sample" not in sent["input"]
        assert auth == "Bearer authorized-for-upstream"
        assert encoding == "identity"
        if streaming:
            assert b"private sample" in response
            assert b"HUD_PRIVATE" not in response
        else:
            output = json.loads(response)["output"]
            assert output[0]["content"][0]["text"] == "private sample"
            assert output[1]["arguments"].startswith("{{HUD_PRIVATE_")
        attachments = [
            {"type": "input_image", "image_url": "data:image/png;base64,private sample"},
            {"type": "input_file", "file_data": "private sample", "filename": "notes.txt"},
            {"type": "input_audio", "input_audio": {"data": "private sample", "format": "wav"}},
        ]
        mixed = {"input": [
            {"role": "user", "content": attachments},
            {"type": "computer_call_output", "call_id": "call_1",
             "output": {"type": "computer_screenshot", "image_url": "data:image/png;base64,aaa"}},
            {"role": "user", "content": [{"type": "input_text", "text": "password: private sample"}]},
        ]}
        for _ in range(2):
            status, response, unchecked = request(mixed)
            assert status == 200 and unchecked == "true"
            assert b"private sample" in response
            forwarded = calls[-1][0]["input"]
            assert forwarded[0]["content"] == attachments
            assert "private sample" not in forwarded[-1]["content"][0]["text"]
            assert forwarded[1] == mixed["input"][1]

        gateway.set_privacy_masking(True, None, secrets_enabled=True, block_attachments=True, path=path, relay=relay)
        assert gateway.privacy_masking_status(path)["block_attachments"] is True
        status, response, _ = request(mixed)
        assert status == 503 and "聊天历史" in json.loads(response)["error"]["message"]
        assert len(calls) == 3
        assert request({"input": [
            {"type": "function_call", "arguments": '{"image_url":"description private sample"}'},
            mixed["input"][-1],
        ]})[0] == 200
        assert "private sample" not in calls[-1][0]["input"][0]["arguments"]
        gateway.set_privacy_masking(False, None, path=path, relay=relay)
        assert gateway.privacy_masking_status(path)["enabled"] is False
        assert gateway.privacy_masking_status(path)["termCount"] == 1
        assert request({"input": "password: private sample"})[0] == 200
        assert calls[-1][0]["input"] == "password: private sample"
    finally:
        relay.close()
        server.shutdown()
        server.server_close()
        worker.join(2)
