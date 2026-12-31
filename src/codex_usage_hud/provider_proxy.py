"""Loopback-only provider relay, with explicit direct/proxy routing.

Routes carry no credentials. The shared relay runs independently of the HUD,
so a HUD restart cannot close Codex's cached endpoints or active streams.
The relay is idle until Codex sends a request; it has no polling worker.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
import encodings.idna  # noqa: F401 -- preload before frozen relay worker threads resolve hosts.
import http.client
import gzip
import io
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import re
import secrets
import select
import socket
import sqlite3
import time
import uuid
from socketserver import TCPServer
from threading import RLock, Thread
from urllib.parse import SplitResult, parse_qsl, urlencode, urlsplit

from .provider_gateway_auth import GATEWAY_AUTH_HEADER, GATEWAY_PATH_ID, gateway_authorized  # noqa: F401 - compatibility export
from .request_body import BodyFiles, RequestBody, body_field, decode_body, receive_body, replace_body_fields
from .provider_proxy_diagnostics import (
    HUD_REQUEST_HEADER, SseDiagnostics, annotate_http_error, diagnostic_text, error_body_chunks,
    model_availability_error, sample_error_body, upstream_request_id,
)
from .provider_background_failures import record_background_failure
from .provider_privacy import (
    MASKED_BODY_LIMIT, UNCHECKED_ATTACHMENTS_HEADER, MaskedSse, PrivacyMaskingError, RequestMask,
)

MARKER = "# codex-hud-proxy: "
PRIVACY_MASKING_CAPABILITY = "privacyAttachmentPolicySupported"
_METADATA = re.compile(r"(?m)^# codex-hud-proxy: (.+)\r?$")
_HOP_HEADERS = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
                "te", "trailer", "transfer-encoding", "upgrade"}
_LOGGER = logging.getLogger(__name__)
_ROUTE_FIELDS = ("base_url", "enabled", "port", "model", "models", "background_model_mappings")
_MEMORY_TASKS = frozenset({"memory_extraction", "memory_consolidation"})
_MAPPABLE_BACKGROUND_SOURCES = frozenset({
    "thread_title", "thread_description", "thread_summary", "memory_extraction",
    "memory_consolidation", "ambient_suggestions", "commit_message", "pull_request_message",
    "commit_pull_request_message", "ambient_suggestion_safety", "guardian",
    "internal_guardian", "guardian_review", "guardian_classifier", "review",
    "codex-auto-review", "internal_memory_consolidation", "collab_spawn",
    "composer_predictions", "compact", "prewarm",
})

# Gateway clients are Codex transports. Vendor-specific fields must come from
# the selected route, even if an old native identity's definition was deleted.
_GATEWAY_PROTOCOL_HEADERS = {
    "accept", "accept-encoding", "accept-language", "content-type", "user-agent",
    "originator", "version", "client-version", "openai-beta", "session_id",
    "conversation_id", "x-codex-thread-id", "x-codex-turn-metadata", "x-codex-window-id",
    "x-codex-turn-state", "x-codex-beta-features", "x-codex-parent-thread-id",
    "x-openai-subagent", "x-client-request-id", "x-request-id", "traceparent", "tracestate",
    "sec-websocket-key", "sec-websocket-version", "sec-websocket-protocol", "sec-websocket-extensions",
}
_GATEWAY_PROTOCOL_QUERY_PARAMS = {"client_version", "cursor", "limit", "after", "before", "order", "model"}


def _decode_gateway_body(body: bytes | None, encoding: str) -> bytes | None:
    encoding = encoding.strip().lower()
    if not body or not encoding or encoding == "identity":
        return body
    if encoding not in {"gzip", "zstd"}:
        raise ValueError("HUD 代理不支持此请求压缩格式。")
    try:
        errors = (OSError, EOFError)
        if encoding == "gzip":
            reader = gzip.GzipFile(fileobj=io.BytesIO(body))
        else:
            try:
                import zstandard
            except ImportError as exc:
                raise ValueError("缺少 zstandard 依赖，无法解压 Codex 请求。") from exc
            errors += (zstandard.ZstdError,)
            reader = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(body))
        limit = 128 * 1024 * 1024
        with reader:
            result = reader.read(limit + 1)
    except errors as exc:
        raise ValueError("无法解压 Codex 请求。") from exc
    if len(result) > limit:
        raise ValueError("解压后的 Codex 请求超过 128 MiB。")
    return result


class LoopbackHTTPServer(ThreadingHTTPServer):
    def server_bind(self) -> None:
        # HTTPServer.server_bind calls getfqdn, which can block startup on
        # hosts with slow/broken reverse DNS (including macOS runners).
        # These servers bind numeric loopback addresses and need no lookup.
        TCPServer.server_bind(self)
        self.server_name = "localhost"
        self.server_port = self.server_address[1]


def _rewrite_model(body: bytes | None, target_model: object, allowed_models: object = None) -> bytes | None:
    """Pin provider requests to the model selected for the proxy route.

    Codex may issue an automatic compaction request with its native fallback
    model even after a custom provider model was selected.  The proxy route is
    provider-scoped, so correcting only the JSON model field is sufficient and
    leaves non-JSON or streaming framing untouched.
    """
    model = str(target_model or "").strip()
    if not body or not model:
        return body
    try:
        requested_model = body_field(body, "model")
    except (TypeError, ValueError):
        return body
    if not isinstance(requested_model, str):
        return body
    allowed = {str(item).strip() for item in allowed_models} if isinstance(allowed_models, list) else set()
    if requested_model in allowed or requested_model == model:
        return body
    return replace_body_fields(body, {"model": model})


def _rewrite_background_model(body, headers: Mapping, mappings: Mapping[str, str] | None):
    """Apply provider aliases only to explicitly identified background inference."""
    if not body or not isinstance(mappings, Mapping) or not mappings:
        return body
    try:
        model = body_field(body, "model")
    except (OSError, TypeError, ValueError):
        return body
    target = mappings.get(model) if isinstance(model, str) else None
    if isinstance(target, str) and target and _background_request_task(body, headers) not in {"", "prewarm"}:
        return replace_body_fields(body, {"model": target})
    return body


def _background_request_task(body, headers: Mapping) -> str:
    headers = {key.lower(): value for key, value in headers.items()}
    metadata_key = "x-codex-turn-metadata"
    try:
        if not body:
            return ""
        client = body_field(body, "client_metadata", {})
        if not isinstance(client, dict):
            return ""
        metadata = []
        for fields in (headers, client):
            entry = fields.get(metadata_key, {})
            entry = json.loads(entry) if isinstance(entry, str) else entry
            if not isinstance(entry, dict):
                return ""
            metadata.append(entry)
        kinds = {entry["request_kind"] for entry in metadata if entry.get("request_kind")}
        sources = {entry[key] for entry in [*metadata, client] for key in ("thread_source", "turn_trigger") if entry.get(key)}
        subagent = headers.get("x-openai-subagent") or client.get("x-openai-subagent")
        if subagent:
            sources.add(subagent)
    except (OSError, TypeError, ValueError):
        return ""
    if kinds == {"prewarm"} or body_field(body, "generate") is False:
        return "prewarm"
    if kinds == {"memory"}:
        memory_sources = sources & _MEMORY_TASKS
        # A detached extraction can carry its original interactive source,
        # but mixed source labels must not override an explicit conflict.
        if sources == {"user"} or (len(memory_sources) <= 1 and sources == memory_sources):
            return next(iter(memory_sources), "memory_extraction")
    elif kinds <= {"turn"} and len(sources) == 1 and sources <= _MAPPABLE_BACKGROUND_SOURCES:
        return next(iter(sources))
    return ""


def _observe_background_request(headers, body, route, request_id, *, forwarded_body):
    from .core.background_usage import (
        BACKGROUND_SOURCE_FEATURES, BackgroundUsageStore,
    )
    from .runtime_paths import runtime_file_path

    task = _background_request_task(body, headers)
    evidence = _source_evidence_from_request(headers, body)
    feature = evidence[1] if evidence else BACKGROUND_SOURCE_FEATURES.get(task, "")
    if feature == "unknown" or not feature:
        return None
    thread_id = evidence[0] if evidence else ""
    turn_id = evidence[2] if evidence and len(evidence) >= 4 else ""
    owners = [evidence[4]] if evidence and len(evidence) == 5 else []
    detached_owner = route.get("memory_owner")
    if detached_owner:
        owners.append(detached_owner)
        # Keep the background event separate from the visible conversation
        # even when Codex uses the visible conversation ID in its metadata.
        thread_id = "" if thread_id == detached_owner else thread_id
    path = runtime_file_path("background-usage.sqlite3")
    if not path.is_file():
        return None
    try:
        payload = body.background_payload() if isinstance(body, RequestBody) else json.loads(body or b"{}")
        client = payload.get("client_metadata") or {}
        records = [client] if isinstance(client, dict) else []
        normalized = {key.lower(): value for key, value in headers.items()}
        for fields in [normalized, *records]:
            metadata = fields.get("x-codex-turn-metadata")
            if isinstance(metadata, str):
                metadata = json.loads(metadata)
            if isinstance(metadata, dict):
                records.append(metadata)
                if isinstance(metadata.get("extra"), dict):
                    records.append(metadata["extra"])
        from .core.background_usage import valid_background_event_id
        for fields in records:
            for key in ("source_thread_id", "prediction_source_thread_id", "parent_thread_id", "forked_from_thread_id"):
                if owner := valid_background_event_id(fields.get(key)):
                    owners.append(owner.lower())
            for key in ("source_thread_ids", "memory_source_thread_ids"):
                ids = fields.get(key)
                if isinstance(ids, list):
                    owners.extend(owner.lower() for value in ids if (owner := valid_background_event_id(value)))
        # Keep only internal task input. Ordinary conversation history is not persisted here.
        prompt = ""
        items = payload.get("input")
        for item in items[-3:] if isinstance(items, list) else []:
            if not isinstance(item, dict) or item.get("role") != "user":
                continue
            for part in item.get("content") or []:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    from .core.background_usage import classify_background_feature
                    if classify_background_feature(part["text"]).key == feature:
                        prompt = part["text"]
        BackgroundUsageStore.record_request(path, {
            "request_id": request_id, "thread_id": thread_id, "turn_id": turn_id,
            "feature_key": feature, "prompt": prompt, "provider": str(route.get("provider") or ""),
            "model": _background_notice_model(forwarded_body),
            "requested_model": _background_notice_model(body),
            "started_at": int(time.time()),
            "session_ids_json": json.dumps(sorted(set(owners))),
        })
        if evidence and feature != "prewarm" and (thread_id or turn_id):
            store = BackgroundUsageStore(path)
            store.record_source_evidence(
                thread_id, feature, turn_id=turn_id,
                evidence_source=evidence[3] if len(evidence) >= 4 else "provider_prompt_signature",
                session_id=evidence[4] if len(evidence) == 5 else "",
            )
        return path
    except (OSError, TypeError, ValueError, RecursionError, sqlite3.Error):
        _LOGGER.debug("background_request_observation_unavailable", exc_info=True)
        return None


def _background_notice_model(body) -> str:
    try:
        model = body_field(body, "model")
    except (OSError, TypeError, ValueError):
        return ""
    return model if isinstance(model, str) and 0 < len(model) <= 200 else ""


def _record_completed_compaction(payload, session_id, provider, requested_model):
    from .core.background_usage import BackgroundUsageStore, valid_background_event_id
    from .runtime_paths import runtime_file_path

    if not isinstance(payload, dict) or not valid_background_event_id(session_id):
        return
    response_id = payload.get("id")
    usage = payload.get("usage")
    if not isinstance(usage, dict) or not isinstance(response_id, str) or not 0 < len(response_id) <= 256:
        return
    input_tokens, output_tokens = usage.get("input_tokens"), usage.get("output_tokens")
    if any(type(n) is not int or not 0 <= n < 2**31 for n in (input_tokens, output_tokens)):
        return
    details = usage.get("input_tokens_details")
    cached = details.get("cached_tokens", 0) if isinstance(details, dict) else 0
    cached = cached if type(cached) is int and 0 <= cached <= input_tokens else 0
    try:
        BackgroundUsageStore.record_compaction(runtime_file_path("background-usage.sqlite3"), (
            response_id, session_id, int(time.time()), str(provider or ""),
            str(payload.get("model") or requested_model or "")[:200], input_tokens, cached, output_tokens,
        ))
    except (OSError, sqlite3.Error):
        _LOGGER.debug("background_compaction_usage_unavailable", exc_info=True)


def _title_request(headers, body) -> tuple[str, str] | None:
    from .core.background_usage import (
        TITLE_DESCRIPTION_FEATURE_KEY, classify_background_feature, title_description_source_prompt,
    )

    try:
        evidence = _source_evidence_from_request(headers, body)
        if not evidence or not evidence[0] or evidence[1] != TITLE_DESCRIPTION_FEATURE_KEY or len(evidence) == 5:
            return None
        payload = body.background_payload() if isinstance(body, RequestBody) else json.loads(body)
        items = payload.get("input")
        if not isinstance(items, list):
            return None
        prompts = set()
        for item in items[-3:]:
            if not isinstance(item, dict) or item.get("role") != "user" or not isinstance(item.get("content"), list):
                continue
            for part in item["content"]:
                if not isinstance(part, dict) or part.get("type") != "input_text":
                    continue
                text = part.get("text")
                if isinstance(text, str) and classify_background_feature(text).key == TITLE_DESCRIPTION_FEATURE_KEY:
                    prompts.add(title_description_source_prompt(text))
        if len(prompts) == 1:
            prompt = next(iter(prompts))
            if prompt and len(prompt.encode("utf-16-le", "surrogatepass")) <= 4000:
                return evidence[0], prompt
    except (OSError, TypeError, ValueError, RecursionError):
        pass
    return None


def _record_completed_title(payload, request: tuple[str, str]) -> None:
    from .core.background_usage import BackgroundUsageStore, title_result_fingerprint
    from .runtime_paths import runtime_file_path

    if not isinstance(payload, dict) or payload.get("status") not in (None, "completed"):
        return
    output = payload.get("output")
    if not isinstance(output, list):
        return
    messages = [
        item for item in output
        if isinstance(item, dict) and item.get("type") == "message" and item.get("role") == "assistant"
    ]
    if not messages:
        return
    content = messages[-1].get("content")
    if not isinstance(content, list) or len(content) != 1:
        return
    part = content[0]
    if not isinstance(part, dict) or part.get("type") != "output_text":
        return
    text = part.get("text")
    if not isinstance(text, str) or len(text) > 4096:
        return
    try:
        result = json.loads(text)
        if not isinstance(result, dict) or set(result) != {"title", "description"}:
            return
        title, description = result["title"], result["description"]
        if not isinstance(title, str) or not 0 < len(title.strip()) <= 60 or "\n" in title or "\r" in title:
            return
        if not isinstance(description, str) or not description.strip():
            return
        thread_id, prompt = request
        BackgroundUsageStore.record_title_result(
            runtime_file_path("background-usage.sqlite3"), thread_id, title_result_fingerprint(prompt, title),
        )
    except (OSError, ValueError, RecursionError, sqlite3.Error):
        _LOGGER.debug("background_title_result_unavailable", exc_info=True)


def _source_evidence_from_request(
    headers: Mapping[str, object],
    body: bytes | RequestBody | None,
) -> tuple[str, ...] | None:
    from .core.background_usage import (
        BACKGROUND_SOURCE_FEATURES,
        PROVIDER_METADATA_EVIDENCE_SOURCE,
        classify_background_payload,
        valid_background_event_id,
    )

    def metadata(value: object) -> dict:
        if isinstance(value, str):
            value = json.loads(value)
        if not isinstance(value, dict):
            raise ValueError("Invalid Codex metadata")
        return value

    def values(keys, records):
        return {str(fields[key]) for fields in records for key in keys if fields.get(key)}

    headers = {key.lower(): value for key, value in headers.items()}
    metadata_key = "x-codex-turn-metadata"
    try:
        payload = body.background_payload() if isinstance(body, RequestBody) else json.loads(body or b"{}")
        if not isinstance(payload, dict):
            return None
        client = metadata(payload["client_metadata"]) if "client_metadata" in payload else {}
        sources = [
            metadata(fields[metadata_key])
            for fields in (headers, client)
            if metadata_key in fields
        ]
    except (OSError, TypeError, ValueError):
        return None

    thread_ids = values(("thread_id",), [*sources, client, {"thread_id": headers.get("x-codex-thread-id")}])
    if not thread_ids:
        thread_ids = values(("session_id", "conversation_id"), [headers, client])
    turn_ids = values(("turn_id",), [*sources, client])
    kinds = values(("request_kind",), sources)
    source_names = values(("thread_source", "turn_trigger"), [*sources, client])
    subagents = values(("x-openai-subagent",), [headers, client])
    thread_ids = {valid_background_event_id(value).lower() for value in thread_ids}
    turn_ids = {valid_background_event_id(value).lower() for value in turn_ids}
    if "" in thread_ids or "" in turn_ids or any(
        len(items) > 1 for items in (thread_ids, turn_ids, source_names, kinds, subagents)
    ):
        return None
    thread_id = next(iter(thread_ids), "")
    turn_id = next(iter(turn_ids), "")
    source = next(iter(source_names), "")
    subagent = next(iter(subagents), "")
    kind = next(iter(kinds), "")
    prewarm = kind == "prewarm" or body_field(body, "generate") is False
    names = {BACKGROUND_SOURCE_FEATURES[name] for name in (source, subagent) if name in BACKGROUND_SOURCE_FEATURES}
    if len(names) > 1 or (source == "user" and subagent):
        return None
    feature = next(iter(names), "")
    if prewarm:
        feature = "prewarm"
    if kind == "memory":
        if not turn_id or feature not in {"", "memory_extraction", "memory_consolidation"}:
            return None
        if feature != "memory_consolidation":
            feature = "memory_extraction"
    elif kind == "compaction":
        # A compaction shares the visible turn ID with ordinary sampling.
        # Do not tag that entire turn as the compaction.
        return None
    if not (thread_id or turn_id):
        return None
    if not feature and source in {"user", "subagent"}:
        return None
    if not feature:
        signature = classify_background_payload(payload).key
        return (thread_id, signature) if thread_id and signature != "unknown" else None
    owners = values(
        ("parent_thread_id", "forked_from_thread_id", "prediction_source_thread_id", "source_thread_id", "x-codex-parent-thread-id"),
        [*sources, client, headers, *(item["extra"] for item in sources if isinstance(item.get("extra"), dict))],
    )
    normalized_owners = {valid_background_event_id(owner).lower() for owner in owners}
    owner = next(iter(normalized_owners)) if len(normalized_owners) == 1 else ""
    if not owners and feature in {"memory_extraction", "composer_predictions"}:
        owner = thread_id
    evidence = (thread_id, feature, turn_id, PROVIDER_METADATA_EVIDENCE_SOURCE)
    return (*evidence, owner) if owner else evidence


def proxy_metadata(section: str) -> dict:
    match = _METADATA.search(section)
    if not match:
        return {}
    try:
        value = json.loads(match.group(1))
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


def with_proxy_metadata(body: str, metadata: dict, newline: str) -> str:
    body = _METADATA.sub("", body).rstrip("\r\n")
    return body + newline + MARKER + json.dumps(metadata, ensure_ascii=True, separators=(",", ":"))


def updated_proxy_metadata(metadata: dict, **changes) -> dict:
    """Retain immutable committed routes used by already-created sessions."""
    updated = {**metadata, **changes}
    if metadata.get("token") and any(metadata.get(key) != updated.get(key) for key in _ROUTE_FIELDS):
        previous = {key: metadata[key] for key in (*_ROUTE_FIELDS, "token") if key in metadata}
        updated["previous_routes"] = [*metadata.get("previous_routes", []), previous]
        updated.pop("token", None)
    return updated


def proxy_route_required(metadata: Mapping[str, object]) -> bool:
    """Return whether new requests need the loopback relay.

    Providers using a network proxy or model rewriting need a loopback route.
    Activation also warms committed endpoints for already-created sessions.
    """
    if bool(metadata.get("enabled")):
        return True
    if metadata.get("background_model_mappings"):
        return True
    if str(metadata.get("model") or "").strip():
        return True
    models = metadata.get("models")
    return isinstance(models, list) and any(str(item or "").strip() for item in models)


def _validated_proxy_upstream(metadata: Mapping[str, object]) -> SplitResult:
    upstream = urlsplit(str(metadata.get("base_url") or ""))
    if upstream.scheme not in {"http", "https"} or not upstream.hostname or upstream.username:
        raise ValueError("使用代理配置时 Base URL 必须是有效的 HTTP / HTTPS 地址。")
    try:
        port = int(metadata.get("port", 7897))
    except (TypeError, ValueError):
        raise ValueError("代理端口必须为 1–65535。") from None
    if not 1 <= port <= 65535:
        raise ValueError("代理端口必须为 1–65535。")
    return upstream


class ProviderProxyRelay:
    def __init__(self, port: int = 0) -> None:
        self.port = port
        self.server: ThreadingHTTPServer | None = None
        self.thread: Thread | None = None
        self.routes: dict[str, dict] = {}
        self.config_paths: set[Path] = set()
        self.lock = RLock()
        self.source_evidence_listeners: dict[str, Callable[[str, str], None]] = {}
        self.stop_reader = None
        self.stop_writer = None

    def route(self, metadata: dict, config_path: Path) -> str:
        upstream = _validated_proxy_upstream(metadata)
        with self.lock:
            # Restore old immutable endpoints as well as the current one. Only
            # committed metadata survives a restart; failed saves cannot alter
            # the route used by existing sessions.
            for previous in metadata.get("previous_routes", []):
                self.route({key: previous[key] for key in
                            (*_ROUTE_FIELDS, "token") if key in previous}, config_path)
            self._start()
            token = str(metadata.get("token") or secrets.token_urlsafe(24))
            if token == GATEWAY_PATH_ID:
                raise ValueError("The HUD gateway path cannot be used as a secret token.")
            metadata["token"] = token
            path_id = metadata.get("path_id")
            if path_id:
                if path_id != GATEWAY_PATH_ID or not metadata.get("gateway_config"):
                    raise ValueError("Readable routes are reserved for the HUD gateway.")
                existing = self.routes.get(path_id)
                if existing and Path(existing["gateway_config"]).resolve() != config_path.resolve():
                    raise ValueError("The readable HUD route already belongs to another config.")
            self.routes[token] = dict(metadata)
            if path_id:
                self.routes[path_id] = dict(metadata)
            self.config_paths.add(config_path)
            if metadata.get("gateway_config"):
                # This acknowledgement comes from the current request-handler
                # generation, even when an older helper owns the HTTP listener.
                metadata["privacyMaskingSupported"] = True
                metadata[PRIVACY_MASKING_CAPABILITY] = True
            return f"http://127.0.0.1:{self.server.server_port}/{path_id or token}{upstream.path.rstrip('/')}"

    def config_base_url(self, metadata: dict, config_path: Path) -> str:
        """Select the persisted URL and retain any existing relay endpoints."""
        _validated_proxy_upstream(metadata)
        if metadata.get("gateway"):
            from .provider_gateway import gateway_info

            info = gateway_info(config_path)
            if info:
                return str(info["endpoint"])
        if proxy_route_required(metadata):
            return self.route(metadata, config_path)
        # Direct providers never need a new loopback endpoint. Warm only
        # already-committed tokens; helper availability must not prevent
        # restoring an independent upstream URL for new sessions.
        for route in [*metadata.get("previous_routes", []), metadata]:
            if not route.get("token"):
                continue
            try:
                self.route({key: value for key, value in route.items()
                            if key != "previous_routes"}, config_path)
            except (OSError, RuntimeError, ValueError, http.client.HTTPException) as exc:
                _LOGGER.warning("provider_previous_route_warm_failed error=%s", type(exc).__name__)
        return str(metadata["base_url"])

    def require_background_model_mappings(self, gateway_endpoint: str = "") -> None:
        """An in-process relay already supports background model mappings."""

    def require_privacy_masking(self, endpoint: str, metadata: dict, config_path: Path) -> None:
        if self.route(metadata, config_path) != endpoint:
            raise ValueError("无法确认当前 Codex 请求代理地址，未开启脱敏。")

    def _start(self) -> None:
        if self.server is not None:
            return
        self.server = LoopbackHTTPServer(("127.0.0.1", self.port), self._handler_type())
        self.port = self.server.server_port
        self.stop_reader, self.stop_writer = socket.socketpair()
        self.thread = Thread(target=self._serve, name="provider-proxy-relay", daemon=True)
        self.thread.start()

    def add_source_evidence_listener(
        self,
        listener: Callable[[str, str], None],
    ) -> str:
        token = secrets.token_urlsafe(16)
        with self.lock:
            self.source_evidence_listeners[token] = listener
        return token

    def remove_source_evidence_listener(self, token: object) -> None:
        with self.lock:
            self.source_evidence_listeners.pop(str(token or ""), None)

    def _report_source_evidence(
        self,
        headers: Mapping[str, object],
        body: bytes | RequestBody | None,
    ) -> None:
        with self.lock:
            listeners = tuple(self.source_evidence_listeners.values())
        if not listeners:
            return
        try:
            evidence = _source_evidence_from_request(headers, body)
        except (OSError, RecursionError, ValueError):
            return
        if evidence is None:
            return
        # Warm-up shares the thread/turn of the following real request. Its
        # response is tracked independently without labelling that turn.
        if evidence[1] == "prewarm":
            return
        self._deliver_source_evidence(*evidence)

    def _deliver_source_evidence(
        self, thread_id: str, feature_key: str, *attribution: str,
    ) -> None:
        with self.lock:
            listeners = tuple(self.source_evidence_listeners.values())
        for listener in listeners:
            try:
                listener(thread_id, feature_key, *attribution)
            except Exception:
                continue

    def _serve(self) -> None:
        server, stop_reader = self.server, self.stop_reader
        while True:
            ready = select.select([server, stop_reader], [], [])[0]
            if stop_reader in ready:
                return
            server._handle_request_noblock()

    def _handler_type(self):
        relay = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            rbufsize = 0

            def log_message(self, *_args):
                pass

            def _send_relay_failure(self, error, route=None, upstream_id="", upstream_status=None):
                context = diagnostic_text(route or {}, self.hud_request_id, upstream_id, upstream_status)
                explanation = ("Codex HUD provider relay could not read the upstream HTTP response."
                               if upstream_status is not None else
                               "Codex HUD provider relay did not receive an upstream HTTP response.")
                detail = (f"[Codex HUD] {context}\n"
                          f"{explanation}\n"
                          f"{type(error).__name__}: {error}\n").encode("utf-8", errors="replace")
                _LOGGER.warning("provider_relay_failure %s error=%s", context, type(error).__name__)
                try:
                    self.send_response_only(502, "Bad Gateway")
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(detail)))
                    self.send_header("Connection", "close")
                    self.send_header(HUD_REQUEST_HEADER, self.hud_request_id)
                    self.end_headers()
                    self.wfile.write(detail)
                    self.wfile.flush()
                except OSError:
                    pass

            def _forward(self):
                self.hud_request_id = "hud_" + uuid.uuid4().hex
                path = urlsplit(self.path)
                token, _, suffix = path.path.lstrip("/").partition("/")
                with relay.lock:
                    route = relay.routes.get(token)
                if not route:
                    self.send_error(404)
                    return
                if token == GATEWAY_PATH_ID and not gateway_authorized(self.headers, str(route.get("token") or "")):
                    self.send_error(401, "HUD gateway authentication required")
                    self.close_connection = True
                    return
                gateway = bool(route.get("gateway_config"))
                body_files = BodyFiles()
                body = None
                body_received = False
                encoding = self.headers.get("Content-Encoding")
                upgrade = self.headers.get("Upgrade", "").lower() == "websocket"
                if gateway:
                    from .provider_gateway import request_thread_id, resolve_route

                    gateway_path = Path(route["gateway_config"])
                    try:
                        request_path = suffix.rstrip("/")
                        generation = (self.command == "POST" or upgrade) and ("/" + request_path).endswith(
                            ("/responses", "/responses/compact")
                        )
                        memory_metadata = None
                        if (self.command == "POST" and not upgrade and request_path.endswith("/responses")
                                and not request_thread_id(self.headers)):
                            body = receive_body(self.rfile, self.headers, body_files)
                            body_received = True
                            if encoding:
                                body = decode_body(body, encoding)
                            task = _background_request_task(body, self.headers)
                            if task in _MEMORY_TASKS:
                                memory_metadata = body_field(body, "client_metadata", {})
                        route = resolve_route(
                            gateway_path, self.headers, generation=generation, memory_metadata=memory_metadata,
                        )
                        if memory_metadata is not None:
                            route["memory_owner"] = route["thread_id"]
                    except (ValueError, RuntimeError, OSError, sqlite3.Error) as exc:
                        self._send_relay_failure(exc, {"provider": "unresolved", "base_url": ""})
                        body_files.close()
                        self.close_connection = True
                        return
                upstream = urlsplit(route["base_url"])
                target = "/" + suffix if suffix else upstream.path or "/"
                if gateway:
                    target = upstream.path.rstrip("/") + "/" + suffix.removeprefix("v1/")
                    # The built-in ChatGPT client includes /codex beneath its
                    # configured backend root; custom Responses clients do not.
                    if suffix.startswith("v1/codex/"):
                        target = upstream.path.rstrip("/") + "/" + suffix[len("v1/codex/"):]
                query = "&".join(filter(None, (upstream.query, path.query)))
                if gateway:
                    # The selected upstream owns configured keys, including
                    # api-version; cached native-provider values cannot win.
                    params = route.get("query_params") or {}
                    caller = [(key, value) for key, value in parse_qsl(path.query, keep_blank_values=True)
                              if key in _GATEWAY_PROTOCOL_QUERY_PARAMS
                              and key not in route.get("provider_query_names", ()) and key not in params]
                    pairs = [(key, value) for key, value in [*parse_qsl(upstream.query, keep_blank_values=True), *caller]
                             if key not in params]
                    query = urlencode([*pairs, *params.items()])
                if query:
                    target += "?" + query
                connection = None
                response = None
                upstream_id = ""
                upstream_response_received = False
                try:
                    mask = None
                    if gateway and route.get("privacy_options") is not None:
                        if upgrade:
                            raise PrivacyMaskingError("开启文本脱敏时，请使用 HTTP Responses 传输。")
                        mask = RequestMask(**route["privacy_options"], scope=route["thread_id"])
                    if route.get("enabled"):
                        cls = http.client.HTTPSConnection if upstream.scheme == "https" else http.client.HTTPConnection
                        connection = cls("127.0.0.1", int(route["port"]), timeout=120)
                        if upstream.scheme == "https":
                            connection.set_tunnel(upstream.hostname, upstream.port or 443)
                        else:
                            target = f"{upstream.scheme}://{upstream.netloc}{target}"
                    else:
                        cls = http.client.HTTPSConnection if upstream.scheme == "https" else http.client.HTTPConnection
                        connection = cls(upstream.hostname, upstream.port, timeout=120)
                    class UnbufferedResponse(http.client.HTTPResponse):
                        def __init__(self, sock, **kwargs):
                            super().__init__(sock, **kwargs)
                            self.fp.close()
                            self.fp = sock.makefile("rb", buffering=0)
                            self.fp.read1 = self.fp.read

                        def begin(self):
                            super().begin()
                            if self.status == 101:
                                self.will_close = False

                    connection.response_class = UnbufferedResponse
                    nominated = {x.strip().lower() for x in self.headers.get("Connection", "").split(",")}
                    headers = {k: v for k, v in self.headers.items()
                               if k.lower() not in _HOP_HEADERS | nominated | {"host", "content-length"}}
                    if gateway:
                        headers = {k: v for k, v in headers.items()
                                   if k.lower() in _GATEWAY_PROTOCOL_HEADERS
                                   and k.lower() not in route.get("provider_header_names", ())}
                        headers.update(route.get("headers") or {})
                    headers["Host"] = upstream.netloc
                    if upgrade:
                        headers.update({"Connection": "Upgrade", "Upgrade": "websocket"})
                    if not body_received:
                        body = receive_body(self.rfile, self.headers, body_files)
                    request_path = urlsplit(target).path.rstrip("/")
                    observe_background = (
                        self.command == "POST" and not upgrade and request_path.endswith("/responses")
                    )
                    mappings = route.get("background_model_mappings") if observe_background else None
                    if gateway and encoding:
                        if not body_received:
                            body = decode_body(body, encoding)
                        headers = {k: v for k, v in headers.items() if k.lower() != "content-encoding"}
                    if gateway and body is not None and not any(key.lower() == "content-type" for key in headers):
                        headers["Content-Type"] = "application/json"
                    task = original_model = ""
                    compaction_session = ""
                    title_request = None
                    observation_path = None
                    if request_path.endswith(("/responses", "/responses/compact")):
                        if self.command == "POST" and not upgrade:
                            from .provider_gateway import request_thread_id

                            try:
                                turn_metadata = json.loads(self.headers.get("x-codex-turn-metadata", "{}"))
                                is_compaction = request_path.endswith("/compact") or (
                                    isinstance(turn_metadata, dict) and turn_metadata.get("request_kind") == "compaction"
                                )
                                if is_compaction:
                                    compaction_session = route.get("thread_id") or request_thread_id(self.headers)
                            except ValueError:
                                pass
                        detached_memory = bool(route.get("memory_owner"))
                        if gateway and request_path.endswith("/responses") and not upgrade and not detached_memory:
                            from .provider_gateway import bind_image_draft

                            body = bind_image_draft(gateway_path, route, body)
                        if (gateway or not encoding) and not detached_memory:
                            relay._report_source_evidence(self.headers, body)
                        if gateway and not detached_memory:
                            from .image_generation import image_request_mode

                            route["image_generation"] = image_request_mode(route, body)
                        if gateway and route.get("image_generation"):
                            if upgrade or request_path.endswith("/compact"):
                                raise ValueError("图片模型需要 HTTP Responses 请求，不支持 WebSocket 或上下文压缩。")
                            from .image_generation import serve_image_generation

                            serve_image_generation(self, gateway_path, route, body, mask=mask)
                            return
                        original_body = mapping_body = body
                        if not gateway and observe_background and encoding:
                            try:
                                mapping_body = decode_body(body, encoding)
                            except ValueError:
                                pass
                        if observe_background:
                            if not gateway and encoding:
                                relay._report_source_evidence(self.headers, mapping_body)
                            task = _background_request_task(mapping_body, self.headers)
                            if task:
                                original_model = _background_notice_model(mapping_body)
                            if task == "thread_title":
                                title_request = _title_request(self.headers, mapping_body)
                        mapped = _rewrite_background_model(mapping_body, self.headers, mappings)
                        if mapped is not mapping_body:
                            body = mapped
                            if not gateway and encoding:
                                headers = {k: v for k, v in headers.items() if k.lower() != "content-encoding"}
                        else:
                            body = _rewrite_model(body, route.get("model"), route.get("models"))
                        if gateway:
                            from .provider_gateway import prepare_request_body

                            if upgrade and route.get("foreign_history"):
                                raise ValueError("跨供应商副本需要 HTTP Responses 传输；请重新打开副本后重试。")
                            body = prepare_request_body(gateway_path, route, body)
                            if not upgrade and request_path.endswith("/responses") and not detached_memory:
                                from .provider_gateway import apply_request_service_tier

                                body = apply_request_service_tier(body, route.get("service_tier_override"))
                    if mask is not None:
                        body = mask.mask_body(body)
                        if mask.values:
                            headers = {key: value for key, value in headers.items() if key.lower() != "accept-encoding"}
                            headers["Accept-Encoding"] = "identity"
                    if observe_background:
                        forwarded_body = mapping_body if body is original_body else body
                        observation_path = _observe_background_request(
                            self.headers, mapping_body, route, self.hud_request_id,
                            forwarded_body=forwarded_body,
                        )
                    attempted_model = _background_notice_model(forwarded_body) if original_model else ""
                    provider = route.get("provider")

                    def report_model_failure(error):
                        if not model_availability_error(error, attempted_model):
                            return
                        provider_id = provider or relay._legacy_notice_provider(token)
                        if not provider_id:
                            return
                        try:
                            record_background_failure(provider_id, task, original_model, attempted_model)
                        except (OSError, sqlite3.Error):
                            _LOGGER.debug("background_model_failure_notice_unavailable", exc_info=True)

                    on_model_error = report_model_failure if attempted_model and provider != "openai" else None
                    def report_completed(payload):
                        if observation_path:
                            from .core.background_usage import BackgroundUsageStore

                            try:
                                BackgroundUsageStore.complete_request(observation_path, self.hud_request_id, payload)
                            except (OSError, sqlite3.Error):
                                _LOGGER.debug("background_response_observation_unavailable", exc_info=True)
                        if compaction_session:
                            _record_completed_compaction(
                                payload, compaction_session, provider or relay._legacy_notice_provider(token),
                                _background_notice_model(body),
                            )
                        if title_request:
                            _record_completed_title(payload, title_request)

                    on_completed = report_completed if observation_path or compaction_session or title_request else None
                    if isinstance(body, RequestBody):
                        headers = {k: v for k, v in headers.items() if k.lower() != "content-length"}
                        headers["Content-Length"] = str(body.size)
                        body.rewind()
                    connection.request(self.command, target or "/", body=body, headers=headers)
                    response = connection.getresponse()
                    upstream_id = upstream_request_id(response.headers)
                    restoring = bool(mask and mask.values and response.status < 300)
                    if restoring and str(response.getheader("Content-Encoding", "")).lower() not in {"", "identity"}:
                        raise PrivacyMaskingError("供应商返回了无法还原的压缩回复。")
                    error_chunks = error_body_chunks(response) if response.status >= 400 and self.command != "HEAD" else None
                    sample = sample_error_body(error_chunks) if error_chunks is not None else b""
                    if error_chunks is not None:
                        if observation_path:
                            report_completed({"status": "failed"})
                        upstream_id = upstream_request_id(response.headers, sample)
                        if on_model_error is not None and response.status in {400, 403, 404, 422, 503}:
                            on_model_error(sample)
                    upstream_response_received = True
                    self.send_response_only(response.status, response.reason)
                    omitted = _HOP_HEADERS | {"content-length", HUD_REQUEST_HEADER.lower(), "x-codex-hud-upstream-request-id", "x-codex-hud-diagnostic"}
                    omitted |= {UNCHECKED_ATTACHMENTS_HEADER.lower()}
                    if error_chunks is not None:
                        omitted |= {"content-encoding", "content-md5", "digest", "etag"}
                    if restoring:
                        omitted |= {"content-md5", "digest", "etag"}
                    for key, value in response.getheaders():
                        if key.lower() not in omitted:
                            self.send_header(key, value)
                    self.send_header(HUD_REQUEST_HEADER, self.hud_request_id)
                    if mask and mask.unchecked_attachments:
                        self.send_header(UNCHECKED_ATTACHMENTS_HEADER, "true")
                    if upstream_id:
                        self.send_header("X-Codex-Hud-Upstream-Request-Id", upstream_id)
                    if response.status >= 400:
                        context = diagnostic_text(route, self.hud_request_id, upstream_id, response.status)
                        self.send_header("X-Codex-Hud-Diagnostic", context.encode("ascii", "backslashreplace").decode("ascii"))
                    if upgrade and response.status == 101:
                        self.send_header("Connection", "Upgrade")
                        self.send_header("Upgrade", "websocket")
                        self.end_headers()
                        self.wfile.flush()
                        remote = connection.sock
                        if remote is None:
                            raise OSError("Missing upstream socket")
                        remote.settimeout(None)
                        self.connection.settimeout(None)
                        # Both handshake readers are unbuffered: frames stay on the sockets.
                        while True:
                            pending = getattr(remote, "pending", lambda: 0)()
                            readable = [remote] if pending else select.select([self.connection, remote], [], [], 120)[0]
                            if not readable:
                                break
                            for source in readable:
                                data = source.recv(65536)
                                if not data:
                                    return
                                (remote if source is self.connection else self.connection).sendall(data)
                    else:
                        self.send_header("Connection", "close")
                        self.end_headers()
                        if self.command != "HEAD":
                            if error_chunks is not None:
                                context = diagnostic_text(route, self.hud_request_id, upstream_id, response.status)
                                _LOGGER.warning("provider_upstream_error %s", context)
                                self.wfile.write(annotate_http_error(sample, context))
                                self.wfile.flush()
                                for data in error_chunks:
                                    self.wfile.write(data)
                                    self.wfile.flush()
                            else:
                                sse = SseDiagnostics(route, self.hud_request_id, response.headers, on_model_error, on_completed) if (
                                    "text/event-stream" in str(response.getheader("Content-Type", "")).lower()
                                    and str(response.getheader("Content-Encoding", "")).lower() in {"", "identity"}
                                ) else None
                                masked_sse = MaskedSse(mask) if restoring and sse else None
                                capture = bytearray() if (
                                    on_completed and not sse and response.status < 300
                                    and str(response.getheader("Content-Encoding", "")).lower() in {"", "identity"}
                                ) else None
                                restored_body = bytearray() if restoring and not sse else None
                                while data := response.read1(65536):
                                    if capture is not None:
                                        if len(capture) + len(data) <= 2 * 1024 * 1024:
                                            capture.extend(data)
                                        else:
                                            capture = None
                                    if restored_body is not None:
                                        restored_body.extend(data)
                                        if len(restored_body) > MASKED_BODY_LIMIT:
                                            raise PrivacyMaskingError("脱敏回复超过 16 MiB 上限。")
                                        continue
                                    if sse:
                                        data = sse.feed(data)
                                    self.wfile.write(masked_sse.feed(data) if masked_sse else data)
                                    self.wfile.flush()
                                if sse:
                                    tail = sse.finish()
                                    self.wfile.write(masked_sse.feed(tail) + masked_sse.finish() if masked_sse else tail)
                                    self.wfile.flush()
                                if restored_body is not None:
                                    self.wfile.write(mask.restore_json(bytes(restored_body)))
                                    self.wfile.flush()
                                if capture:
                                    try:
                                        on_completed(json.loads(capture))
                                    except (ValueError, RecursionError):
                                        pass
                except (OSError, ValueError, LookupError, sqlite3.Error, http.client.HTTPException) as exc:
                    if not upstream_response_received and not getattr(self, "hud_image_response_started", False):
                        if isinstance(exc, PrivacyMaskingError):
                            payload = json.dumps({"error": {"message": str(exc), "type": "hud_privacy_masking"}}).encode()
                            self.send_response_only(503, "Privacy masking unavailable")
                            self.send_header("Content-Type", "application/json")
                            self.send_header("Content-Length", str(len(payload)))
                            self.send_header("Connection", "close")
                            self.send_header(HUD_REQUEST_HEADER, self.hud_request_id)
                            self.end_headers()
                            self.wfile.write(payload)
                        else:
                            self._send_relay_failure(exc, route, upstream_id, response.status if response else None)
                    else:
                        _LOGGER.warning("provider_upstream_stream_failure %s error=%s", diagnostic_text(route, self.hud_request_id, upstream_id), type(exc).__name__)
                finally:
                    body_files.close()
                    self.close_connection = True
                    if connection is not None:
                        connection.close()

            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _forward

        return Handler

    def _legacy_notice_provider(self, token: str) -> str:
        from .codex_provider_config import read_provider_definitions

        with self.lock:
            paths = tuple(self.config_paths)
        for path in paths:
            try:
                for provider, definition in read_provider_definitions(path).items():
                    metadata = proxy_metadata(definition.section_text)
                    if any(route.get("token") == token for route in (metadata, *metadata.get("previous_routes", []))):
                        return provider
            except (OSError, TypeError, ValueError):
                continue
        return ""

    def activate(self, config_path: Path) -> None:
        self._rewrite(config_path, activate=True)

    def _rewrite(self, path: Path, *, activate: bool) -> None:
        from . import codex_provider_config as config

        if not path.exists():
            return
        original = config._read_text_exact(path)
        candidate = original
        activation_error: Exception | None = None
        for provider, definition in config.read_provider_definitions(path).items():
            metadata = proxy_metadata(config._provider_section_text(original, provider))
            if not metadata:
                continue
            metadata = updated_proxy_metadata(
                metadata, base_url=definition.base_url,
                model=definition.desktop_model, models=list(definition.desktop_models),
            )
            section = config._section_range(candidate, provider)
            if section is None:
                continue
            if activate:
                try:
                    base_url = self.config_base_url(metadata, path)
                except (OSError, RuntimeError, ValueError, http.client.HTTPException) as exc:
                    # Finish direct-provider migration even if an unrelated
                    # provider still requires an unavailable helper.
                    if activation_error is None:
                        activation_error = exc
                    continue
            else:
                base_url = str(metadata["base_url"])
            newline = config._preferred_newline(candidate)
            body = config._set_quoted_value(section[2], "base_url", base_url, newline)
            body = with_proxy_metadata(body, metadata, newline)
            candidate = config._replace_section_body(candidate, provider, body)
        if candidate != original:
            config._validate_toml(candidate)
            config._write_text_atomically(path, candidate, original)
        if activation_error is not None:
            raise activation_error

    def close(self) -> None:
        try:
            for path in list(self.config_paths):
                self._rewrite(path, activate=False)
        finally:
            if self.server is not None:
                self.stop_writer.send(b"x")
                if self.thread is not None:
                    self.thread.join(timeout=2)
                self.server.server_close()
                self.server = None
            self.thread = None
            for sock in (self.stop_reader, self.stop_writer):
                if sock is not None:
                    sock.close()
            self.stop_reader = self.stop_writer = None
            self.routes.clear()
            self.config_paths.clear()


class DetachedProviderProxyRelay(ProviderProxyRelay):
    """HUD-side configuration facade; closing it never owns the network relay."""

    def __init__(self, port: int = 57323, *, state_path: Path | None = None) -> None:
        super().__init__(port)
        self.state_path = state_path
        self._service = None
        self._gateway_service = None

    def _route_service(self, *, gateway: bool):
        from .provider_proxy_service import ProviderProxyServiceClient
        from .runtime_paths import runtime_file_path

        legacy_state = self.state_path or runtime_file_path("provider-proxy-service.json")
        gateway_state = (self.state_path.with_name("gateway-" + self.state_path.name)
                         if self.state_path else runtime_file_path("provider-gateway-service.json"))
        if gateway:
            if self._gateway_service is None:
                self._gateway_service = ProviderProxyServiceClient(
                    self.port + 1, state_path=gateway_state, on_evidence=self._deliver_source_evidence,
                    peer=(self.port, legacy_state),
                )
            return self._gateway_service
        if self._service is None:
            self._service = ProviderProxyServiceClient(
                self.port, state_path=legacy_state, on_evidence=self._deliver_source_evidence,
                peer=(self.port + 1, gateway_state),
            )
        return self._service

    def route(self, metadata: dict, config_path: Path) -> str:
        with self.lock:
            endpoint = self._route_service(gateway=False).route(metadata, config_path)
            self.config_paths.add(config_path)
            return endpoint

    def require_background_model_mappings(self, gateway_endpoint: str = "") -> None:
        from .provider_proxy_service import ProviderProxyServiceClient
        from .runtime_paths import runtime_file_path

        legacy_state = self.state_path or runtime_file_path("provider-proxy-service.json")
        gateway_state = (self.state_path.with_name("gateway-" + self.state_path.name)
                         if self.state_path else runtime_file_path("provider-gateway-service.json"))
        port = urlsplit(gateway_endpoint).port if gateway_endpoint else self.port
        if port == self.port + 1:
            client = ProviderProxyServiceClient(port, state_path=gateway_state, peer=(self.port, legacy_state))
        elif port == self.port:
            client = ProviderProxyServiceClient(port, state_path=legacy_state, peer=(self.port + 1, gateway_state))
        else:
            raise RuntimeError("无法确认统一代理监听端口。后台模型映射未保存。")
        client.ensure(require_background_mappings=True)

    def require_privacy_masking(self, endpoint: str, metadata: dict, config_path: Path) -> None:
        address = urlsplit(endpoint)
        if address.hostname != "127.0.0.1" or address.port not in {self.port, self.port + 1}:
            raise ValueError("无法确认当前 Codex 请求代理地址，未开启脱敏。")
        with self.lock:
            self._route_service(gateway=address.port == self.port + 1).require_privacy_masking(
                endpoint, metadata, config_path,
            )

    def activate(self, config_path: Path) -> None:
        from .provider_gateway import activate_gateway

        activate_gateway(config_path, self)

    def restore_legacy_routes(self, config_path: Path) -> None:
        """Warm committed private URLs without opting into gateway takeover."""
        from . import codex_provider_config as config

        # Do not rewrite config or mint tokens. Old windows can retain any of
        # these endpoints even when the current provider now uses the gateway.
        for definition in config.read_provider_definitions(config_path).values():
            metadata = proxy_metadata(definition.section_text)
            for route in [*metadata.get("previous_routes", []), metadata]:
                if route.get("token"):
                    try:
                        self.route({key: route[key] for key in
                                    (*_ROUTE_FIELDS, "token")
                                    if key in route}, config_path)
                    except (OSError, RuntimeError, ValueError, http.client.HTTPException) as exc:
                        _LOGGER.warning("provider_legacy_route_restore_failed error=%s", type(exc).__name__)

    def gateway_route(self, metadata: dict, config_path: Path, *, minimum_version: int = 2) -> str:
        # The legacy helper can keep servicing cached URLs and active streams.
        # A separate stable endpoint upgrades the protocol without killing it.
        with self.lock:
            return self._route_service(gateway=True).route(metadata, config_path, minimum_version=minimum_version)

    def close(self) -> None:
        with self.lock:
            service, self._service = self._service, None
            gateway_service, self._gateway_service = self._gateway_service, None
            self.config_paths.clear()
        if service is not None:
            service.close()
        if gateway_service is not None:
            gateway_service.close()


# Stable endpoint across HUD restarts; never redirect to an arbitrary free port.
provider_proxy_relay = DetachedProviderProxyRelay()
