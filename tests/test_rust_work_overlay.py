from pathlib import Path

from codex_usage_hud.desktop_overlay import _work_overlay_command
from codex_usage_hud.desktop_overlay_setup import _rust_overlay_executable


def test_rust_work_overlay_command_uses_state_file_argument(tmp_path: Path) -> None:
    state_path = tmp_path / "work-overlay-123-456.json"

    command = _work_overlay_command(state_path, "rust")

    assert command == [
        str(_rust_overlay_executable()),
        "--state-file",
        str(state_path),
    ]


def test_pyside_work_overlay_command_remains_default(tmp_path: Path) -> None:
    state_path = tmp_path / "work-overlay-123-456.json"

    command = _work_overlay_command(state_path)

    assert "--work-overlay-helper" in command
    assert str(state_path) in command
