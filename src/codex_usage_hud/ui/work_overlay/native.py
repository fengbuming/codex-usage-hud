"""Qt-free presentation data for the native work overlay."""

from __future__ import annotations

from collections.abc import Mapping
from functools import lru_cache
import re

from ...output_speed import format_output_speed, positive_output_speed
from ...speed_title_model import SPEED_TITLE_STEPS, speed_title_color
from . import model, theme


@lru_cache(maxsize=13)
def _vehicle(key: str) -> dict:
    from ...renderer_assets.speed_titles import VEHICLE_ART

    art = VEHICLE_ART[key]
    parts = []
    pivots = {}
    for part in art["parts"]:
        role = part["role"]
        if "circle" in part:
            pivots[role] = part["circle"][:2]
            parts.append(part)
            continue
        pivot = part.get("origin") or pivots.get({"spoke": "wheel", "crank": "crank"}.get(role))
        commands = []
        x = y = 0.0
        for command, data in re.findall(r"([MLCZmlcz])([^MLCZmlcz]*)", part["d"]):
            values = [float(v) for v in re.findall(r"[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?", data)]
            kind = command.upper()
            if kind == "Z":
                commands.append([kind])
                continue
            stride = 6 if kind == "C" else 2
            for start in range(0, len(values), stride):
                coords = values[start:start + stride]
                if command.islower():
                    coords = [v + (x if i % 2 == 0 else y) for i, v in enumerate(coords)]
                commands.append([kind, *coords])
                x, y = coords[-2:]
                if kind == "M":
                    kind = "L"
        parts.append({"role": role, "pivot": pivot, "commands": commands})
    return {"key": key, "viewBox": art["viewBox"], "parts": parts}


def _present(item: Mapping, colors: dict[str, str]) -> dict:
    status = item.get("status", "")
    accent, pill, panel, border = theme._color_for(status, colors)
    background = model._item_is_background_usage(item)
    special = background or model._item_is_system_action(item) or model._item_is_system_notice(item) or model._item_is_rest_reminder(item)
    live = not special and status in {"running", "active", "tool"}
    footer = item.get("statusText") or item.get("statusLabel") or ""
    body = item.get("lastText") or (item.get("detail") if special or status == "draft" else "") or ""
    body = " ".join(str(body).split())
    rows = []
    if background:
        footer = " · ".join(filter(None, (f"{item['tokensText']} tokens" if item.get("tokensText") else "", item.get("costText"))))
        secondary = " · ".join(filter(None, (item.get("modelName"), item.get("progress") or item.get("detail"))))
        body = "\n".join(filter(None, (item.get("title"), secondary)))
    elif not special and status not in {"draft", "recent"}:
        running_command = ""
        if live:
            for step in reversed(model._overlay_activity_steps(item)):
                if (
                    str(step.get("status") or "").strip().lower() == "running"
                    and model._overlay_activity_step_prefix(step) == "命令"
                ):
                    command = step.get("detail") or step.get("commandRaw") or ""
                    running_command = " ".join(str(command).split())
                    if running_command:
                        break
        if running_command:
            footer = f"命令：{running_command}"
        else:
            title, _ = model.activity_step_display_text(item, spinner=model._overlay_feed_spinner_frame(0))
            footer = title or footer
        if model._overlay_feed_active(item):
            rows = model._overlay_execution_rows(item)
    speed = positive_output_speed(item.get("outputTokensPerSecond")) if live and item.get("outputSpeedMode") in {"measured", "estimated"} else None
    kind = model._overlay_footer_selection(item)[0]
    ink = colors["muted"]
    if kind == "wait" or status == "waiting_user":
        ink = theme._color_for("waiting_user", colors)[0]
    elif kind == "failed" or status == "error":
        ink = theme._color_for("error", colors)[0]
    elif background:
        ink = accent
    profile = model._profile_display_name(item)
    if str(item.get("clientKind")).lower() == "app":
        profile = model._compact_work_text(item.get("modelProvider"), 24)
    view = {
        "accent": accent, "panel": panel, "border": border, "pill": pill,
        "round": theme._round_badge_palette(status, colors),
        "headerInk": accent if background else theme._theme_mix(colors["text"], colors["muted"], 0.36, fallback=colors["text"]),
        "title": model._compact_work_text((item.get("statusLabel") if background else item.get("title")) or "Codex 工作", 28),
        "body": body, "rows": rows, "footer": model._compact_work_text(footer, 240), "footerInk": ink,
        "directory": model._workdir_footer_display_name(item, limit=96),
        "leaf": model._workdir_display_name(item), "clickable": model._workdir_external_link_for_item(item),
        "profile": profile if profile.lower() not in {"unknown", "n/a"} else "",
        "speed": format_output_speed(speed), "rate": speed,
        "start": model._overlay_item_timestamp_seconds(item, "taskStartedAt", "startedAt") if live else 0,
        "dismissKey": model._item_dismiss_key(item),
    }
    if speed:
        key = next((key for key, _, threshold in reversed(SPEED_TITLE_STEPS) if speed >= threshold), "walk")
        view["vehicle"] = _vehicle(key)
        view["vehicleColor"] = speed_title_color(speed)
    return dict(item, presentation=view)


def prepare_native_state(state: dict) -> None:
    colors = theme._resolved_overlay_theme(state.get("theme"))
    state["theme"] = dict(colors, badge=theme._completed_badge_palette(colors))
    state["items"] = [_present(item, colors) for item in model._ordered_overlay_items(state["items"])]
    reminder = model._normalized_rest_reminder(state.get("restReminder"))
    if reminder:
        state["restCard"] = _present(model._rest_reminder_overlay_item(reminder), colors)
