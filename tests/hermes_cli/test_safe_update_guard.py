"""Regression coverage for the opt-in local direct-update guard."""

from __future__ import annotations


def test_safe_update_guard_requires_wrapper_bypass(monkeypatch):
    from hermes_cli import config
    from hermes_cli.main import _safe_update_guard_blocks_direct_update

    monkeypatch.setattr(
        config,
        "load_config",
        lambda: {"updates": {"safe_update_guard": True}},
    )
    monkeypatch.delenv("HERMES_SAFE_UPDATE_WRAPPER", raising=False)
    assert _safe_update_guard_blocks_direct_update() is True

    monkeypatch.setenv("HERMES_SAFE_UPDATE_WRAPPER", "1")
    assert _safe_update_guard_blocks_direct_update() is False


def test_cmd_update_rejects_direct_call_when_guard_is_active(monkeypatch, capsys):
    import pytest
    from types import SimpleNamespace
    from hermes_cli import main

    monkeypatch.setattr(main, "_safe_update_guard_blocks_direct_update", lambda: True)
    monkeypatch.setattr(
        main,
        "_cmd_update_check",
        lambda **_kwargs: pytest.fail("direct update reached update logic"),
    )

    with pytest.raises(SystemExit) as exc_info:
        main.cmd_update(SimpleNamespace(check=True, branch=None))

    assert exc_info.value.code == 64
    output = capsys.readouterr().out
    assert "hermes-safe-update" in output
    assert "hermes safe-update" not in output
