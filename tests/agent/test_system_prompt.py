"""Tests for agent/system_prompt.py — context-file cwd wiring."""

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from agent.system_prompt import (
    apply_full_skill_index_override,
    build_system_prompt,
    build_system_prompt_parts,
)


def _make_agent(**overrides):
    base = dict(
        load_soul_identity=False,
        skip_context_files=False,
        valid_tool_names=[],
        _task_completion_guidance=False,
        _tool_use_enforcement=False,
        _environment_probe=False,
        _kanban_worker_guidance="",
        _memory_store=None,
        _memory_manager=None,
        model="",
        provider="",
        platform="",
        pass_session_id=False,
        session_id="",
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _captured_context_cwd(agent):
    """The cwd build_system_prompt_parts hands to build_context_files_prompt."""
    captured = {}

    def fake_context_files(
        cwd=None, skip_soul=False, context_length=None,
        allow_install_tree_fallback=False,
    ):
        captured["cwd"] = cwd
        return ""

    with (
        patch("run_agent.load_soul_md", return_value=""),
        patch("run_agent.build_nous_subscription_prompt", return_value=""),
        patch("run_agent.build_environment_hints", return_value=""),
        patch("run_agent.build_context_files_prompt", side_effect=fake_context_files),
    ):
        build_system_prompt_parts(agent)
    return captured["cwd"]


class TestContextFileCwd:
    def test_none_when_terminal_cwd_unset(self, monkeypatch):
        # Unset → None, so discovery falls back to the launch dir inside
        # build_context_files_prompt (the local-CLI #19242 contract).
        monkeypatch.delenv("TERMINAL_CWD", raising=False)
        assert _captured_context_cwd(_make_agent()) is None

    def test_configured_dir_when_terminal_cwd_set(self, monkeypatch, tmp_path):
        monkeypatch.setenv("TERMINAL_CWD", str(tmp_path))
        assert _captured_context_cwd(_make_agent()) == tmp_path


def _stable_prompt(agent):
    with (
        patch("run_agent.load_soul_md", return_value=""),
        patch("run_agent.build_nous_subscription_prompt", return_value=""),
        patch("run_agent.build_environment_hints", return_value=""),
        patch("run_agent.build_context_files_prompt", return_value=""),
    ):
        return build_system_prompt_parts(agent)["stable"]


def _prompt_parts(agent):
    with (
        patch("run_agent.load_soul_md", return_value=""),
        patch("run_agent.build_nous_subscription_prompt", return_value=""),
        patch("run_agent.build_environment_hints", return_value=""),
        patch("run_agent.build_context_files_prompt", return_value=""),
    ):
        return build_system_prompt_parts(agent)




def test_two_tier_policy_reaches_rendered_system_prompt(monkeypatch, tmp_path):
    skill_dir = tmp_path / "skills" / "office" / "xlsx"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("---\nname: xlsx\ndescription: Excel formulas and CSV\n---\n")
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    from agent.prompt_builder import clear_skills_system_prompt_cache
    clear_skills_system_prompt_cache(clear_snapshot=True)
    agent = _make_agent(
        valid_tool_names=["skills_list", "skill_view", "skill_manage"],
        _skill_index_compaction={
            "enabled": True,
            "categories": ["office"],
            "skill_tags": {"xlsx": ["Excel", "CSV"]},
        },
    )
    stable = _stable_prompt(agent)
    assert "office [compact]: xlsx — Excel, CSV" in stable
    assert "Excel formulas and CSV" not in stable


def test_two_tier_default_policy_keeps_full_description(monkeypatch, tmp_path):
    skill_dir = tmp_path / "skills" / "office" / "xlsx"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("---\nname: xlsx\ndescription: Excel formulas and CSV\n---\n")
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    from agent.prompt_builder import clear_skills_system_prompt_cache
    clear_skills_system_prompt_cache(clear_snapshot=True)
    stable = _stable_prompt(_make_agent(valid_tool_names=["skills_list", "skill_view"]))
    assert "xlsx: Excel formulas and CSV" in stable
    assert "[compact]" not in stable


def test_two_tier_missing_tag_falls_back_to_full_category(monkeypatch, tmp_path):
    for name, description in (("xlsx", "Excel formulas"), ("pdf", "PDF forms")):
        skill_dir = tmp_path / "skills" / "office" / name
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {description}\n---\n")
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    from agent.prompt_builder import clear_skills_system_prompt_cache
    clear_skills_system_prompt_cache(clear_snapshot=True)
    agent = _make_agent(
        valid_tool_names=["skills_list", "skill_view"],
        _skill_index_compaction={"enabled": True, "categories": ["office"], "skill_tags": {"xlsx": ["Excel"]}},
    )
    stable = _stable_prompt(agent)
    assert "xlsx: Excel formulas" in stable and "pdf: PDF forms" in stable
    assert "office [compact]" not in stable


def test_two_tier_invalid_policy_keeps_full_description(monkeypatch, tmp_path):
    skill_dir = tmp_path / "skills" / "office" / "xlsx"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("---\nname: xlsx\ndescription: Excel formulas\n---\n")
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    from agent.prompt_builder import clear_skills_system_prompt_cache
    clear_skills_system_prompt_cache(clear_snapshot=True)
    agent = _make_agent(valid_tool_names=["skills_list", "skill_view"], _skill_index_compaction={"enabled": True, "categories": "office"})
    stable = _stable_prompt(agent)
    assert "xlsx: Excel formulas" in stable
    assert "[compact]" not in stable


def test_two_tier_force_full_index_override_is_byte_identical(monkeypatch, tmp_path):
    skill_dir = tmp_path / "skills" / "office" / "xlsx"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("---\nname: xlsx\ndescription: Excel formulas\n---\n")
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    from agent.prompt_builder import clear_skills_system_prompt_cache
    clear_skills_system_prompt_cache(clear_snapshot=True)
    full = _stable_prompt(_make_agent(valid_tool_names=["skills_list", "skill_view"]))
    policy = {"enabled": True, "categories": ["office"], "skill_tags": {"xlsx": ["Excel"]}}
    forced = _stable_prompt(_make_agent(valid_tool_names=["skills_list", "skill_view"], _skill_index_compaction=policy, _force_full_skill_index=True))
    assert forced == full


def test_full_index_override_rebuilds_and_persists_session_prompt():
    db = MagicMock()
    agent = _make_agent(
        _force_full_skill_index=False,
        _cached_system_prompt="OLD",
        _cached_system_prompt_static="OLD_STATIC",
        _session_db=db,
        session_id="session-1",
        _build_system_prompt=MagicMock(return_value="FULL"),
    )
    assert apply_full_skill_index_override(agent, True, system_message="message") == "FULL"
    assert agent._force_full_skill_index is True
    assert agent._cached_system_prompt == "FULL"
    db.update_system_prompt.assert_called_once_with("session-1", "FULL")
    agent._build_system_prompt.assert_called_once_with("message")


def test_full_index_override_rolls_back_when_prompt_build_fails():
    db = MagicMock()
    build_error = RuntimeError("build failed")
    agent = _make_agent(
        _force_full_skill_index=True,
        _cached_system_prompt="OLD",
        _cached_system_prompt_static="OLD_STATIC",
        _session_db=db,
        session_id="session-1",
        _build_system_prompt=MagicMock(side_effect=build_error),
    )

    with pytest.raises(RuntimeError, match="build failed"):
        apply_full_skill_index_override(agent, False)

    assert agent._force_full_skill_index is True
    assert agent._cached_system_prompt == "OLD"
    assert agent._cached_system_prompt_static == "OLD_STATIC"
    db.update_system_prompt.assert_not_called()


def test_full_index_override_rolls_back_when_session_persistence_fails():
    persist_error = RuntimeError("persistence failed")
    db = MagicMock()
    db.update_system_prompt.side_effect = persist_error
    agent = _make_agent(
        _force_full_skill_index=False,
        _cached_system_prompt="OLD",
        _cached_system_prompt_static="OLD_STATIC",
        _session_db=db,
        session_id="session-1",
        _build_system_prompt=MagicMock(return_value="FULL"),
    )

    with pytest.raises(RuntimeError, match="persistence failed"):
        apply_full_skill_index_override(agent, True)

    assert agent._force_full_skill_index is False
    assert agent._cached_system_prompt == "OLD"
    assert agent._cached_system_prompt_static == "OLD_STATIC"
    db.update_system_prompt.assert_called_once_with("session-1", "FULL")


def test_full_index_override_disable_rebuilds_and_persists_default_rendering():
    db = MagicMock()
    agent = _make_agent(
        _force_full_skill_index=True,
        _cached_system_prompt="COMPACT",
        _cached_system_prompt_static="COMPACT_STATIC",
        _session_db=db,
        session_id="session-1",
        _build_system_prompt=MagicMock(return_value="DEFAULT_FULL"),
    )

    assert apply_full_skill_index_override(agent, False) == "DEFAULT_FULL"
    assert agent._force_full_skill_index is False
    assert agent._cached_system_prompt == "DEFAULT_FULL"
    db.update_system_prompt.assert_called_once_with("session-1", "DEFAULT_FULL")


def _init_code_repo(path):
    """A git repo that actually holds code — the coding posture requires a source
    file (or manifest), not a bare ``.git`` (a prose/notes repo stays general)."""
    import subprocess

    subprocess.run(["git", "-C", str(path), "init", "-q"], check=True)
    (path / "main.py").write_text("print('hi')\n")


class TestCodingContextBlock:
    def test_injected_when_active(self, monkeypatch, tmp_path):
        _init_code_repo(tmp_path)
        monkeypatch.setenv("TERMINAL_CWD", str(tmp_path))
        agent = _make_agent(valid_tool_names=["read_file"], platform="cli")
        parts = _prompt_parts(agent)
        assert "coding agent" in parts["stable"]
        assert "Workspace" in parts["context"]

    def test_absent_when_off(self, monkeypatch, tmp_path):
        _init_code_repo(tmp_path)
        monkeypatch.setenv("TERMINAL_CWD", str(tmp_path))
        agent = _make_agent(valid_tool_names=["read_file"], platform="cli")
        # Drive the real path: force the resolved mode to "off" via config.
        with patch("agent.coding_context._coding_mode", return_value="off"):
            stable = _stable_prompt(agent)
        assert "coding agent" not in stable

    def test_absent_without_tools(self, monkeypatch, tmp_path):
        _init_code_repo(tmp_path)
        monkeypatch.setenv("TERMINAL_CWD", str(tmp_path))
        agent = _make_agent(valid_tool_names=[], platform="cli")
        assert "coding agent" not in _stable_prompt(agent)


class TestLookupToolContextBlock:
    def test_injected_for_read_file_tools(self):
        from agent.prompt_builder import LOOKUP_TOOLS_CONTEXT_GUIDANCE

        agent = _make_agent(valid_tool_names=["read_file"])
        stable = _stable_prompt(agent)
        assert LOOKUP_TOOLS_CONTEXT_GUIDANCE in stable

    def test_absent_without_lookup_tools(self):
        from agent.prompt_builder import LOOKUP_TOOLS_CONTEXT_GUIDANCE

        agent = _make_agent(valid_tool_names=["terminal"])
        stable = _stable_prompt(agent)
        assert LOOKUP_TOOLS_CONTEXT_GUIDANCE not in stable


def test_build_system_prompt_records_stable_prefix():
    agent = _make_agent()
    with (
        patch("run_agent.load_soul_md", return_value=""),
        patch("run_agent.build_nous_subscription_prompt", return_value=""),
        patch("run_agent.build_environment_hints", return_value=""),
        patch("run_agent.build_context_files_prompt", return_value="context"),
    ):
        prompt = build_system_prompt(agent)

    assert prompt.startswith(agent._cached_system_prompt_static)
    assert prompt[len(agent._cached_system_prompt_static):].startswith("\n\ncontext")


def test_coding_prompt_preserves_legacy_workspace_order(monkeypatch):
    """The cache split must not reorder the stored coding prompt."""
    import agent.system_prompt as system_prompt

    agent = _make_agent(
        valid_tool_names=["read_file"],
        _parallel_tool_call_guidance=False,
    )
    monkeypatch.setattr(system_prompt, "DEFAULT_AGENT_IDENTITY", "IDENTITY")
    monkeypatch.setattr(system_prompt, "HERMES_AGENT_HELP_GUIDANCE", "HELP")
    monkeypatch.setattr(system_prompt, "STEER_CHANNEL_NOTE", "STEER")
    monkeypatch.setattr(system_prompt, "get_hermes_home", lambda: Path("/hermes"))

    expected_profile = (
        "Active Hermes profile: default. Other profiles (if any) live "
        "under " + str(Path("/hermes")) + "/profiles/<name>/. Each profile has its own skills/, "
        "plugins/, cron/, and memories/ that affect a different session than "
        "this one. Do not modify another profile's skills/plugins/cron/memories "
        "unless the user explicitly directs you to."
    )
    expected = "\n\n".join((
        "IDENTITY",
        "HELP",
        "When lookup tools are loaded, search/list first. Use exact symbols/paths, start with the smallest useful line window, widen only when needed, and keep web_extract char_limit bounded.",
        "STEER",
        "CODING_STABLE",
        "WORKSPACE",
        "Operator instructions (from config):\nOPERATOR",
        expected_profile,
        "SYSTEM_MESSAGE",
        "CONTEXT_FILES",
        "Conversation started: Friday, January 02, 2026",
    ))

    with (
        patch("run_agent.load_soul_md", return_value=""),
        patch("run_agent.build_nous_subscription_prompt", return_value=""),
        patch("run_agent.build_environment_hints", return_value=""),
        patch("run_agent.build_context_files_prompt", return_value="CONTEXT_FILES"),
        patch(
            "agent.coding_context.coding_system_prompt_parts",
            return_value=(
                ["CODING_STABLE"],
                ["WORKSPACE"],
                ["Operator instructions (from config):\nOPERATOR"],
            ),
        ),
        patch("agent.file_safety._resolve_active_profile_name", return_value="default"),
        patch("hermes_time.now", return_value=datetime(2026, 1, 2)),
    ):
        prompt = build_system_prompt(agent, system_message="SYSTEM_MESSAGE")

    assert prompt == expected
    assert agent._cached_system_prompt_static == "\n\n".join(expected.split("\n\n")[:5])


class TestTelegramRichMessagesHint:
    """Verify that TELEGRAM_RICH_MESSAGES_HINT is conditionally included."""

    def test_base_hint_without_rich_messages(self, monkeypatch):
        """When rich_messages is False (default), only the base hint is used."""
        agent = _make_agent(platform="telegram")
        # Mock config to return rich_messages: false (default)
        with patch("hermes_cli.config.load_config_readonly") as mock_cfg:
            mock_cfg.return_value = {
                "platforms": {"telegram": {"extra": {"rich_messages": False}}}
            }
            stable = _stable_prompt(agent)
        # Base hint should be present
        assert "Standard Markdown is automatically converted" in stable
        # Rich-messages extension should NOT be present
        assert "lean into it" not in stable
        assert "task lists" not in stable

    def test_rich_hint_with_rich_messages_enabled(self, monkeypatch):
        """When rich_messages is True, the rich-messages extension is appended."""
        agent = _make_agent(platform="telegram")
        with patch("hermes_cli.config.load_config_readonly") as mock_cfg:
            mock_cfg.return_value = {
                "platforms": {"telegram": {"extra": {"rich_messages": True}}}
            }
            stable = _stable_prompt(agent)
        # Base hint should be present
        assert "Standard Markdown is automatically converted" in stable
        # Rich-messages extension should be present
        assert "lean into it" in stable
        assert "task lists" in stable
        assert "math/formulas" in stable

    def test_base_hint_without_config(self, monkeypatch):
        """When config has no telegram section, only base hint is used."""
        agent = _make_agent(platform="telegram")
        with patch("hermes_cli.config.load_config_readonly") as mock_cfg:
            mock_cfg.return_value = {}
            stable = _stable_prompt(agent)
        assert "Standard Markdown is automatically converted" in stable
        assert "lean into it" not in stable
