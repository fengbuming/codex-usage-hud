from pathlib import Path

from codex_usage_hud import desktop_overlay_setup
from codex_usage_hud.desktop_overlay import DesktopWorkOverlay, _work_overlay_command
from codex_usage_hud.desktop_overlay_setup import _rust_overlay_executable


def test_rust_work_overlay_command_uses_state_file_argument(tmp_path: Path) -> None:
    state_path = tmp_path / "work-overlay-123-456.json"

    command = _work_overlay_command(state_path, "rust")

    assert command == [
        str(_rust_overlay_executable()),
        "--state-file",
        str(state_path),
    ]


def test_default_work_overlay_command_on_windows(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("sys.platform", "win32")
    state_path = tmp_path / "work-overlay-123-456.json"
    assert _work_overlay_command(state_path) == [
        str(_rust_overlay_executable()), "--state-file", str(state_path)
    ]


def test_pyside_work_overlay_command_can_be_selected(tmp_path: Path) -> None:
    state_path = tmp_path / "work-overlay-123-456.json"

    command = _work_overlay_command(state_path, "pyside6")

    assert "--work-overlay-helper" in command
    assert str(state_path) in command


def test_qt_free_windows_package_uses_rust_for_existing_pyside6_setting(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr("sys.platform", "win32")
    monkeypatch.setattr("sys.frozen", True, raising=False)
    monkeypatch.setattr("sys._MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setattr(desktop_overlay_setup, "_pyside6_runtime_available", lambda **_: False)
    bundled = tmp_path / "codex_usage_hud" / "bin" / desktop_overlay_setup.RUST_OVERLAY_EXECUTABLE
    bundled.parent.mkdir(parents=True)
    bundled.touch()

    overlay = DesktopWorkOverlay(backend="pyside6", runtime_dir=lambda: tmp_path)
    assert overlay.backend == "rust"
    assert _work_overlay_command(overlay._state_path, overlay.backend)[0] == str(bundled)
    dependency = desktop_overlay_setup._desktop_overlay_dependency_status("pyside6")
    assert dependency["rustAvailable"]
    assert not dependency["pyside6Selectable"]
    assert dependency["selectedBackend"] == "rust"

    monkeypatch.setattr(desktop_overlay_setup, "_pyside6_runtime_available", lambda **_: True)
    assert DesktopWorkOverlay(backend="pyside6", runtime_dir=lambda: tmp_path).backend == "pyside6"


def test_native_bubble_uses_latest_running_command_and_shared_palette() -> None:
    from codex_usage_hud.ui.work_overlay.native import prepare_native_state
    from codex_usage_hud.ui.work_overlay.theme import _completed_badge_palette

    item = {
        "id": "a", "sessionId": "a", "status": "tool", "clientKind": "cli",
        "workdir": "E:/Project/codex-usage-hud", "profileName": "dev",
        "outputSpeedMode": "measured", "outputTokensPerSecond": 31.7,
        "lastText": "正在检查",
        "nativeCollapsedTitle": "Checking production log filenames",
        "activitySteps": [
            {"title": "思考", "detail": "Setting up footer gradient"},
            {"title": "执行命令", "toolName": "exec", "detail": "git status", "status": "running"},
            {"title": "执行命令", "toolName": "exec", "detail": "cargo test", "status": "running"},
            {"title": "读文件", "toolName": "read_file", "detail": "README.md", "status": "running"},
            {"title": "命令完成", "toolName": "exec", "detail": "git diff", "status": "completed"},
        ],
    }
    state = {"items": [item], "theme": {"accent": "#0099FF"}}
    prepare_native_state(state)
    view = state["items"][0]["presentation"]
    assert view["footer"] == "命令：cargo test"
    assert view["speed"] == "31.7 tok/s"
    assert view["vehicle"]["key"] == "walk"
    assert view["directory"] == "[dev] codex-usage-hud"
    assert view["clickable"]
    assert state["theme"]["badge"] == _completed_badge_palette({"accent": "#0099FF"})
    assert "presentation" not in item
    steps = [dict(step, status="completed") for step in item["activitySteps"]]
    state = {"items": [dict(item, activitySteps=steps)]}
    prepare_native_state(state)
    assert state["items"][0]["presentation"]["footer"] == "Checking production log filenames"


def test_native_speed_art_covers_every_tier() -> None:
    from codex_usage_hud.speed_title_model import SPEED_TITLE_STEPS
    from codex_usage_hud.ui.work_overlay.native import _vehicle

    for key, _, _ in SPEED_TITLE_STEPS:
        assert all(part.get("commands") or part.get("circle") for part in _vehicle(key)["parts"])
