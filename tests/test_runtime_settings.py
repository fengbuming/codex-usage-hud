from dataclasses import replace

from codex_usage_hud.config import ModelPrice, ProviderSettings, UserConfig
from codex_usage_hud.runtime_settings import (
    background_usage_response_status,
    changed_config_keys,
    partial_domains_for_changed_config,
    partial_domains_for_command,
)


def test_background_usage_response_correlates_request() -> None:
    status = background_usage_response_status(
        "detail", "request-1", payload={"id": "event-1"}, event_id="event-1"
    )

    assert status["backgroundUsageResponse"] == {
        "kind": "detail",
        "requestId": "request-1",
        "payload": {"id": "event-1"},
        "error": "",
        "eventId": "event-1",
    }


def test_partial_domains_follow_changed_settings() -> None:
    previous = UserConfig.defaults()
    current = UserConfig.from_dict(
        {**previous.to_dict(), "daily_budget_usd": previous.daily_budget_usd + 1}
    )

    assert "daily_budget_usd" in changed_config_keys(previous, current)
    assert partial_domains_for_command(
        {"action": "save"},
        previous_config=previous,
        current_config=current,
    ) == {"settings", "currentSession", "budget"}


def test_background_usage_workdir_uses_settings_partial_domain() -> None:
    current = UserConfig.defaults()

    assert partial_domains_for_command(
        {"action": "openBackgroundUsageWorkdir"},
        previous_config=current,
        current_config=current,
    ) == {"settings"}


def test_provider_clone_delivers_settings_status_despite_price_table_change() -> None:
    previous = UserConfig.defaults()
    current = replace(
        previous,
        provider_settings={
            "custom-copy": ProviderSettings(
                model_prices={
                    "gpt-clone": ModelPrice(
                        input=1.0,
                        cached_input=0.5,
                        cache_write=0.75,
                        output=2.0,
                        reasoning=2.0,
                        model="gpt-clone",
                        provider="custom-copy",
                    )
                }
            )
        },
    )

    assert previous.price_table() != current.price_table()
    assert partial_domains_for_command(
        {"action": "providerCloneSwitch"},
        previous_config=previous,
        current_config=current,
    ) == {"settings"}


def test_default_provider_switch_uses_settings_partial_domain() -> None:
    config = UserConfig.defaults()
    assert partial_domains_for_command(
        {"action": "providerSetDefault"},
        previous_config=config, current_config=config,
    ) == {"settings"}


def test_overlay_side_save_uses_overlay_partial_domain() -> None:
    previous = UserConfig.defaults()
    current = UserConfig.from_dict(
        {**previous.to_dict(), "work_overlay_side": "left"}
    )

    assert "work_overlay_side" in changed_config_keys(previous, current)
    assert partial_domains_for_command(
        {"action": "save"},
        previous_config=previous,
        current_config=current,
    ) == {"settings", "overlay"}


def test_overlay_backend_save_uses_overlay_partial_domain(monkeypatch) -> None:
    monkeypatch.setattr("sys.platform", "win32")
    previous = UserConfig.defaults()
    current = UserConfig.from_dict(
        {**previous.to_dict(), "work_overlay_backend": "pyside6"}
    )

    assert "work_overlay_backend" in changed_config_keys(previous, current)
    assert partial_domains_for_command(
        {"action": "save"},
        previous_config=previous,
        current_config=current,
    ) == {"settings", "overlay"}


def test_lock_screen_stop_save_uses_settings_partial_domain() -> None:
    previous = UserConfig.defaults()
    current = UserConfig.from_dict(
        {**previous.to_dict(), "stop_hud_on_lock_screen": True}
    )

    assert "stop_hud_on_lock_screen" in changed_config_keys(previous, current)
    assert partial_domains_for_command(
        {"action": "save"},
        previous_config=previous,
        current_config=current,
    ) == {"settings"}


def test_session_cleanup_workdir_uses_settings_partial_domain() -> None:
    current = UserConfig.defaults()

    assert partial_domains_for_command(
        {"action": "openSessionCleanupWorkdir"},
        previous_config=current,
        current_config=current,
    ) == {"settings"}


def test_pricing_sync_status_change_only_refreshes_settings_domain() -> None:
    previous = UserConfig.defaults()
    payload = previous.to_dict()
    payload["pricing_sync"] = {**payload["pricing_sync"], "last_result": "success"}
    current = UserConfig.from_dict(payload)

    assert changed_config_keys(previous, current) == {"pricing_sync"}
    assert partial_domains_for_command(
        {"action": "save"}, previous_config=previous, current_config=current
    ) == {"settings"}


def test_changed_model_price_rebuilds_budget_snapshot() -> None:
    previous = UserConfig.defaults()
    current = replace(
        previous,
        model_prices={
            **previous.model_prices,
            "gpt-6-sol": ModelPrice(2.0, 0.2, 10.0, 10.0),
        },
    )

    assert partial_domains_for_changed_config({"model_prices"}) is None
    for action in ("save", "savePricing", "applyPricingSync"):
        assert partial_domains_for_command(
            {"action": action},
            previous_config=previous,
            current_config=current,
        ) is None


def test_pricing_import_commit_reuses_current_session_snapshot() -> None:
    previous = UserConfig.defaults()
    current = replace(
        previous,
        provider_settings={
            "custom": ProviderSettings(
                model_prices={
                    "gpt-imported": ModelPrice(
                        1.0, 0.1, 0.0, 2.0, 2.0,
                        model="gpt-imported", provider="custom",
                    )
                }
            )
        },
    )
    assert partial_domains_for_command(
        {"action": "pricingImportCommit"},
        previous_config=previous,
        current_config=current,
    ) == {"settings", "currentSession"}
