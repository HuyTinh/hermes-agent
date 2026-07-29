import sys


def test_sessions_archived_lists_only_metadata(monkeypatch, capsys):
    """Archived discovery must not render or request transcript-bearing fields."""
    import hermes_cli.main as main_mod
    import hermes_state

    seen = {}

    class FakeDB:
        def list_archived_session_metadata(self, **kwargs):
            seen.update(kwargs)
            return [
                {
                    "id": "archived-test",
                    "source": "cli",
                    "last_active": 0,
                    "message_count": 3,
                }
            ]

        def close(self):
            seen["closed"] = True

        def __getattr__(self, name):
            raise AssertionError(f"unexpected DB access: {name}")

    monkeypatch.setattr(hermes_state, "SessionDB", lambda: FakeDB())
    monkeypatch.setattr(
        sys, "argv", ["hermes", "sessions", "archived", "--source", "cli"]
    )

    main_mod.main()

    output = capsys.readouterr().out
    assert seen == {
        "source": "cli",
        "exclude_sources": None,
        "limit": 20,
        "closed": True,
    }
    assert "archived-test" in output
    assert "cli" in output
    assert "Title" not in output
    assert "Preview" not in output


def test_sessions_unarchive_restores_one_resolved_session(monkeypatch, capsys):
    import hermes_cli.main as main_mod
    import hermes_state

    seen = {}

    class FakeDB:
        def resolve_session_id(self, session_id):
            seen["resolved_from"] = session_id
            return "archived-test"

        def set_session_archived(self, session_id, archived):
            seen["archive_call"] = (session_id, archived)
            return True

        def close(self):
            seen["closed"] = True

        def __getattr__(self, name):
            raise AssertionError(f"unexpected DB access: {name}")

    monkeypatch.setattr(hermes_state, "SessionDB", lambda: FakeDB())
    monkeypatch.setattr(
        sys,
        "argv",
        ["hermes", "sessions", "unarchive", "archive-prefix", "--yes"],
    )

    main_mod.main()

    output = capsys.readouterr().out
    assert seen == {
        "resolved_from": "archive-prefix",
        "archive_call": ("archived-test", False),
        "closed": True,
    }
    assert "Restored archived session 'archived-test'." in output


def test_sessions_unarchive_cancels_without_confirmation(monkeypatch, capsys):
    import hermes_cli.main as main_mod
    import hermes_state

    seen = {}

    class FakeDB:
        def resolve_session_id(self, session_id):
            return "archived-test"

        def set_session_archived(self, *_args):
            raise AssertionError("unarchive must not run after cancellation")

        def close(self):
            seen["closed"] = True

    monkeypatch.setattr(hermes_state, "SessionDB", lambda: FakeDB())
    monkeypatch.setattr(
        sys, "argv", ["hermes", "sessions", "unarchive", "archive-prefix"]
    )
    monkeypatch.setattr("builtins.input", lambda _prompt="": "n")

    main_mod.main()

    assert seen == {"closed": True}
    assert "Cancelled." in capsys.readouterr().out


def test_sessions_archived_and_unarchive_roundtrip_on_isolated_db(
    monkeypatch, capsys, tmp_path
):
    import hermes_cli.main as main_mod
    import hermes_state

    monkeypatch.setattr(hermes_state, "DEFAULT_DB_PATH", tmp_path / "state.db")
    db = hermes_state.SessionDB()
    try:
        db.create_session("archived-test", source="cli")
        db.append_message("archived-test", role="user", content="must-not-render")
        db.set_session_title("archived-test", "private-title")
        db.set_session_archived("archived-test", True)
    finally:
        db.close()

    monkeypatch.setattr(
        sys, "argv", ["hermes", "sessions", "archived", "--source", "cli"]
    )
    main_mod.main()
    archived_output = capsys.readouterr().out
    assert "archived-test" in archived_output
    assert "private-title" not in archived_output
    assert "must-not-render" not in archived_output

    monkeypatch.setattr(
        sys, "argv", ["hermes", "sessions", "unarchive", "archived-test", "--yes"]
    )
    main_mod.main()
    assert "Restored archived session 'archived-test'." in capsys.readouterr().out

    db = hermes_state.SessionDB()
    try:
        assert db.get_session("archived-test")["archived"] == 0
        assert db.get_messages("archived-test")[0]["content"] == "must-not-render"
    finally:
        db.close()
