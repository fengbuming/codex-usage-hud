"""Local text masking for the HUD's HTTP Responses gateway."""

from __future__ import annotations

import json
import re
import secrets
from collections import deque
from dataclasses import dataclass
from datetime import date
from hashlib import blake2s

from .request_body import RequestBody


_PREFIX = "{{HUD_PRIVATE_"
_PLACEHOLDER = re.compile(r"\{\{HUD_PRIVATE_[a-f0-9]{32}\}\}")
_KEY = secrets.token_bytes(32)
MASKED_BODY_LIMIT = 16 * 1024 * 1024
_SECRET_RULES = (
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(
        r"\b(?:sk-[\w-]{16,}|(?:gh[pousr]_|github_pat_|glpat-|xox[baprs]-|hf_|gsk_|npm_|"
        r"pypi-|xai-|sk_live_|rk_live_|dop_v1_|cfut_|cfat_|cfk_|cfoat_|oc_sk_)[\w-]{12,}|"
        r"AIza[\w-]{35}|(?:AKIA|ASIA)[A-Z0-9]{16}|SG\.[\w-]{22}\.[\w-]{43})\b",
        re.ASCII,
    ),
    re.compile(r"\beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}\b", re.ASCII),
    re.compile(r"(?i)\bBearer[ \t]+(?P<value>[\w./~+=-]{8,})"),
    re.compile(r"\b[a-zA-Z][a-zA-Z0-9+.-]*://[^/\s:@]+:(?P<value>[^/\s@]+)@"),
    re.compile(
        r"""(?ix)(?<![\w-])(?:[\w-]+[_-])?(?:password|passwd|pwd|passphrase|api[_ -]?key|"""
        r"""client[_ -]?secret|access[_ -]?token|refresh[_ -]?token|secret|token|credential|密码|口令|密钥)"""
        r"""["'\x60*_]*[ \t]*(?:[:=：]|\|)[ \t]*(?P<value>"(?:\\.|[^"\\\r\n])+"|'[^'\r\n]+'|"""
        r"""\x60[^\x60\r\n]+\x60|[^\s,;|'"<>\x60，；]+)""",
    ),
)
_PERSONAL_RULES = (
    re.compile(r"(?i)(?<![\w.+-])[a-z0-9.!#$%&'*+/=?^_\x60{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+"),
    re.compile(r"(?<![A-Za-z0-9_/$-])(?:\+86[ -]?)?1[3-9][0-9]{9}(?![A-Za-z0-9_/])"),
    re.compile(r"(?<![A-Za-z0-9])[1-9][0-9]{16}[0-9Xx](?![A-Za-z0-9])"),
    re.compile(r"(?<![A-Za-z0-9])(?:[0-9][ -]?){12,18}[0-9](?![A-Za-z0-9])"),
    re.compile(r"(?i)\b[0-9a-f]{2}(?::[0-9a-f]{2}){5}\b"),
    re.compile(r"\b(?!000|666|9[0-9]{2})[0-9]{3}-(?!00)[0-9]{2}-(?!0000)[0-9]{4}\b"),
    re.compile(r"(?i)(?:\bpassport(?:[ \t]+(?:no\.?|number))?|护照(?:号)?)[ \t]*[:：=]?[ \t]*(?P<value>[A-Z][A-Z0-9]{5,11})\b"),
    re.compile(r"(?i)(?:\bDOB\b|\bbirthday\b|生日)[ \t]*[:：=]?[ \t]*(?P<value>[0-9]{4}[-/][0-9]{1,2}[-/][0-9]{1,2})"),
    re.compile(r"(?i)\bS/N[ \t]*[:：=]?[ \t]*(?P<value>[A-Z0-9][A-Z0-9-]{5,31})\b"),
    re.compile(r"\b[A-Z]{2}[0-9]{2}(?:[ ]?[A-Z0-9]){11,30}\b"),
)
_PERSONAL_NONVALUE_FIELD = re.compile(r"(?i)(?:^|[_-])(?:id|count|bytes|amount|size|total)$")
_CREDENTIAL_FIELD = re.compile(
    r"(?i)(?:^|[_-])(?:password|passwd|pwd|passphrase|api[_-]?key|secret|token|credential)$|^(?:密码|口令|密钥)$"
)
_VARIABLE = re.compile(
    r"\$\w+|\$\{[\w.:-]+\}|%[sd]|<[\w-]+>|(?:true|false|null|none)", re.IGNORECASE
)
_PROTOCOL_FIELDS = frozenset({
    "id", "item_id", "call_id", "previous_response_id", "model", "type", "role", "status",
    "name", "service_tier", "encrypted_content", "signature", "file_id",
})
_ATTACHMENT_FIELDS = {
    "input_image": frozenset({"image_url", "image_data"}),
    "image_url": frozenset({"image_url"}),
    "computer_screenshot": frozenset({"image_url"}),
    "input_file": frozenset({"file_url", "file_data"}),
    "file": frozenset({"file_url", "file_data", "file"}),
    "input_audio": frozenset({"audio", "input_audio", "audio_data"}),
}
UNCHECKED_ATTACHMENTS_HEADER = "X-Codex-Hud-Unchecked-Attachments"
_SSE_BOUNDARY = re.compile(br"(?:\r\n|\n){2}")
_SSE_LINE = re.compile(br"\r?\n")


class PrivacyMaskingError(ValueError):
    """An enabled filter could not safely process the request or response."""


def normalize_terms(value: str) -> tuple[str, ...]:
    if not isinstance(value, str) or len(value) > 8192:
        raise PrivacyMaskingError("自定义脱敏词最多 100 条，总长度最多 8192 个字符。")
    terms = tuple(dict.fromkeys(part.strip() for part in re.split(r"[\r\n,，]", value) if part.strip()))
    if len(terms) > 100:
        raise PrivacyMaskingError("自定义脱敏词最多 100 条。")
    return terms


def _personal_match(index: int, text: str, start: int, end: int) -> bool:
    value = text[start:end]
    if index == 1:
        before = text[max(0, start - 40):start]
        after = text[end:end + 12]
        return not (
            re.search(r"(?i)(?:order[_ ]?id|trace[_ ]?id|req(?:uest)?[_ ]?id|订单号|共)[ :：='\"\t]*$", before)
            or re.match(r"(?i)[ \t]*(?:bytes?\b|条|元|个)", after)
        )
    if index == 2:
        try:
            date(int(value[6:10]), int(value[10:12]), int(value[12:14]))
        except ValueError:
            return False
        weights = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
        check = sum(int(number) * weight for number, weight in zip(value[:17], weights)) % 11
        return value[-1].upper() == "10X98765432"[check]
    if index == 3:
        digits = re.sub(r"[ -]", "", value)
        numbers = [int(digit) for digit in reversed(digits)]
        return len(set(numbers)) > 1 and sum(
            number if i % 2 == 0 else number * 2 - 9 * (number > 4)
            for i, number in enumerate(numbers)
        ) % 10 == 0
    if index == 7:
        try:
            parts = [int(part) for part in re.split(r"[-/]", value)]
            birthday = date(*parts)
        except ValueError:
            return False
        return (date.today() - birthday).days >= 365
    if index == 9:
        iban = value.replace(" ", "")
        digits = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in iban[4:] + iban[:4])
        return int(digits) % 97 == 1
    return True


class RequestMask:
    def __init__(
        self, terms: tuple[str, ...], *, scope: str = "", secrets_enabled: bool = False,
        personal: bool = False, ignore_case: bool = False, block_attachments: bool = False,
    ):
        self.values: dict[str, str] = {}
        self.markers: dict[str, str] = {}
        self.total_chars = 0
        self.scope = scope.encode()
        self.secrets_enabled = secrets_enabled
        self.personal = personal
        self.block_attachments = block_attachments
        self.unchecked_attachments = False
        self.terms = (
            re.compile("|".join(map(re.escape, sorted(terms, key=len, reverse=True))),
                       re.IGNORECASE if ignore_case else 0) if terms else None
        )

    def _remember(self, value: str) -> str:
        if value in self.markers:
            return self.markers[value]
        self.total_chars += len(value)
        if len(self.values) >= 4096 or self.total_chars > 128 * 1024:
            raise PrivacyMaskingError("请求包含过多待脱敏的值。")
        digest = blake2s(self.scope + b"\0" + value.encode(), key=_KEY, digest_size=16)
        marker = _PREFIX + digest.hexdigest() + "}}"
        self.values[marker] = value
        self.markers[value] = marker
        return marker

    def _text(self, text: str, *, personal: bool) -> str:
        if _PREFIX in text:
            chunks = []
            start = 0
            for marker in _PLACEHOLDER.finditer(text):
                chunks.extend((self._scan(text[start:marker.start()], personal), marker[0]))
                start = marker.end()
            chunks.append(self._scan(text[start:], personal))
            return "".join(chunks)
        return self._scan(text, personal)

    def _scan(self, text: str, personal: bool) -> str:
        spans = []
        rules = _SECRET_RULES if self.secrets_enabled else ()
        if personal:
            rules += _PERSONAL_RULES
        if self.terms:
            rules += (self.terms,)
        for rule in rules:
            for match in rule.finditer(text):
                start, end = match.span("value" if "value" in rule.groupindex else 0)
                if "value" in rule.groupindex and text[start] in "\"'\x60" and text[start] == text[end - 1]:
                    start, end = start + 1, end - 1
                if rule in _PERSONAL_RULES and not _personal_match(_PERSONAL_RULES.index(rule), text, start, end):
                    continue
                if start < end and (rule is self.terms or not _VARIABLE.fullmatch(text[start:end])):
                    spans.append((start, end))
        merged = []
        for start, end in sorted(spans):
            if merged and start < merged[-1][1]:
                merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
            else:
                merged.append((start, end))
        chunks = []
        cursor = 0
        for start, end in merged:
            chunks.extend((text[cursor:start], self._remember(text[start:end])))
            cursor = end
        return "".join((*chunks, text[cursor:])) if chunks else text

    def _mask(self, value, field="", repeat=None, *, protocol=False):
        if isinstance(value, str):
            if field in {"arguments", "output"} and value.lstrip().startswith(("{", "[", '"')):
                try:
                    nested = json.loads(value)
                except ValueError:
                    pass
                else:
                    masked = self._mask(nested, repeat=repeat)
                    return value if masked == nested else _json(masked).decode()
            if repeat is not None:
                return repeat(value)
            if self.secrets_enabled and field and _CREDENTIAL_FIELD.search(field) and value and not _VARIABLE.fullmatch(value):
                return self._remember(value)
            return self._text(value, personal=self.personal and not _PERSONAL_NONVALUE_FIELD.search(field))
        if isinstance(value, list):
            return [self._mask(item, repeat=repeat, protocol=protocol) for item in value]
        if isinstance(value, dict):
            kind = value.get("type")
            attachment_fields = _ATTACHMENT_FIELDS.get(kind) if protocol and isinstance(kind, str) else None
            if attachment_fields is not None:
                if self.block_attachments:
                    raise PrivacyMaskingError("已开启「拦截未经检查的附件」。请求包含图片、音频或文件，可能来自聊天历史。")
                self.unchecked_attachments = True
            excluded = _PROTOCOL_FIELDS | attachment_fields if attachment_fields is not None else _PROTOCOL_FIELDS
            return {
                key: item if key in excluded else self._mask(
                    item, key, repeat, protocol=protocol and key in {"input", "messages", "content", "output"},
                )
                for key, item in value.items()
            }
        if self.secrets_enabled and field and _CREDENTIAL_FIELD.search(field) and isinstance(value, int) and not isinstance(value, bool):
            return self._remember(str(value))
        if self.personal and isinstance(value, int) and not isinstance(value, bool) and not _PERSONAL_NONVALUE_FIELD.search(field):
            masked = self._text(str(value), personal=True)
            if masked != str(value):
                return masked
        return value

    def mask_body(self, body):
        try:
            size = body.size if isinstance(body, RequestBody) else len(body or b"")
            if size > MASKED_BODY_LIMIT:
                raise PrivacyMaskingError("请求超过文本脱敏的 16 MiB 上限。")
            value = body.load() if isinstance(body, RequestBody) else json.loads(body or b"")
            if not isinstance(value, dict):
                raise PrivacyMaskingError("文本脱敏需要 JSON 对象。")
            masked = self._mask(value, protocol=True)
            if not self.values:
                return body
            alternatives = "|".join(map(re.escape, sorted(self.markers, key=len, reverse=True)))
            repeated = re.compile(f"{_PLACEHOLDER.pattern}|{alternatives}")
            masked = self._mask(masked, repeat=lambda text: repeated.sub(
                lambda match: self.markers.get(match[0], match[0]), text
            ), protocol=True)
            return body.dump(masked) if isinstance(body, RequestBody) else _json(masked)
        except PrivacyMaskingError:
            raise
        except (ValueError, TypeError, RecursionError) as exc:
            raise PrivacyMaskingError("无法检查 Responses 请求正文。") from exc

    def restore_text(self, text: str) -> str:
        return _PLACEHOLDER.sub(lambda match: self.values.get(match[0], match[0]), text)

    def preview(self, text: str) -> dict:
        if not isinstance(text, str) or len(text) > 4000:
            raise PrivacyMaskingError("试一试最多支持 4000 个字符。")
        result = json.loads(self.mask_body(_json({"input": text})))["input"]
        marker_numbers = {key: index for index, key in enumerate(self.values, 1)}
        return {"text": _PLACEHOLDER.sub(
            lambda match: f"【已脱敏 {marker_numbers[match[0]]}】" if match[0] in marker_numbers else match[0],
            result,
        ), "hitCount": len(marker_numbers)}

    def restore_output(self, value):
        if isinstance(value, list):
            return [self.restore_output(item) for item in value]
        if isinstance(value, dict):
            if value.get("type") == "output_text" and isinstance(value.get("text"), str):
                return {**value, "text": self.restore_text(value["text"])}
            # Keep tool arguments, reasoning, provider state, and annotations intact.
            return {
                key: self.restore_output(item) if key in {"output", "response", "item", "part", "content"} else item
                for key, item in value.items()
            }
        return value

    def restore_json(self, body: bytes) -> bytes:
        try:
            value = json.loads(body)
            restored = self.restore_output(value)
            return body if restored == value else _json(restored)
        except (ValueError, TypeError, RecursionError):
            return body


def _json(value) -> bytes:
    return json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode()


@dataclass
class _Frame:
    raw: bytes
    delta: dict | None = None
    tail: str = ""

    def encode(self) -> bytes:
        if self.delta is None:
            return self.raw
        lines = [line for line in _SSE_LINE.split(self.raw) if line and not line.startswith(b"data:")]
        newline = b"\r\n" if b"\r\n" in self.raw else b"\n"
        return newline.join([*lines, b"data: " + _json(self.delta), b"", b""])


class MaskedSse:
    """Restore placeholders even when their characters span several text deltas."""

    def __init__(self, mask: RequestMask):
        self.mask = mask
        self.buffer = bytearray()
        self.frames: deque[_Frame] = deque()
        self.pending: dict[tuple, _Frame] = {}
        self.queued_bytes = 0
        self.scan_from = 0

    def _delta(self, text: str) -> tuple[str, str]:
        # Look only at a proper prefix of a marker at the end of this delta.
        start = text.rfind("{", max(0, len(text) - len(_PREFIX) - 33))
        if start > 0 and text[start - 1] == "{":
            start -= 1
        if start >= 0:
            tail = text[start:]
            if _PREFIX.startswith(tail) or (
                tail.startswith(_PREFIX) and re.fullmatch(r"(?:[a-f0-9]{0,32}|[a-f0-9]{32}\})", tail[len(_PREFIX):])
            ):
                return self.mask.restore_text(text[:start]), tail
        return self.mask.restore_text(text), ""

    def _frame(self, frame: bytes) -> _Frame:
        lines = [line for line in _SSE_LINE.split(frame) if line]
        data = [line[5:].removeprefix(b" ") for line in lines if line.startswith(b"data:")]
        try:
            value = json.loads(b"\n".join(data))
        except (ValueError, RecursionError):
            return _Frame(frame)
        if not isinstance(value, dict):
            return _Frame(frame)
        event = value.get("type")
        if event in {"response.output_text.delta", "response.output_text.done"}:
            key = (value.get("output_index"), value.get("content_index"), value.get("item_id"))
            prior = self.pending.pop(key, None)
            tail = prior.tail if prior else ""
            if prior:
                prior.tail = ""
            if event == "response.output_text.delta" and isinstance(value.get("delta"), str):
                delta, pending = self._delta(tail + value["delta"])
                value["delta"] = delta
                current = _Frame(frame, value, pending)
                if pending:
                    self.pending[key] = current
                return current
            if prior:
                prior.delta["delta"] += tail
            if event == "response.output_text.done" and isinstance(value.get("text"), str):
                value["text"] = self.mask.restore_text(value["text"])
            return _Frame(frame, value)
        restored = self.mask.restore_output(value)
        return _Frame(frame, restored if restored != value else None)

    def _flush(self) -> bytes:
        result = bytearray()
        while self.frames and not self.frames[0].tail:
            frame = self.frames.popleft()
            self.queued_bytes -= len(frame.raw)
            result.extend(frame.encode())
        return bytes(result)

    def feed(self, data: bytes) -> bytes:
        self.buffer.extend(data)
        result = bytearray()
        while boundary := _SSE_BOUNDARY.search(self.buffer, self.scan_from):
            end = boundary.end()
            if end + self.queued_bytes > MASKED_BODY_LIMIT:
                raise PrivacyMaskingError("脱敏回复事件超过 16 MiB 上限。")
            self.frames.append(self._frame(bytes(self.buffer[:end])))
            self.queued_bytes += end
            del self.buffer[:end]
            self.scan_from = 0
            result.extend(self._flush())
        if len(self.buffer) + self.queued_bytes > MASKED_BODY_LIMIT:
            raise PrivacyMaskingError("脱敏回复事件超过 16 MiB 上限。")
        self.scan_from = max(0, len(self.buffer) - 3)
        return bytes(result)

    def finish(self) -> bytes:
        if self.buffer:
            self.frames.append(self._frame(bytes(self.buffer)))
            self.queued_bytes += len(self.buffer)
        for frame in self.pending.values():
            frame.delta["delta"] += frame.tail
            frame.tail = ""
        self.pending.clear()
        return self._flush()
