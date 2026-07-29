import time

import pytest

from hermes_state import SessionDB


@pytest.fixture
def db(tmp_path):
    database = SessionDB(tmp_path / "state.db")
    try:
        yield database
    finally:
        database.close()


def _compression_pair(db: SessionDB):
    base = time.time() - 100
    db.create_session("root", source="cli")
    db.create_session("tip", source="cli", parent_session_id="root")
    db._conn.execute(
        "UPDATE sessions SET started_at = ?, ended_at = ?, end_reason = 'compression', message_count = 1 WHERE id = 'root'",
        (base, base + 10),
    )
    db._conn.execute(
        "UPDATE sessions SET started_at = ?, message_count = 1 WHERE id = 'tip'",
        (base + 20,),
    )
    db._conn.commit()


def test_archiving_compression_tip_archives_projected_root(db):
    _compression_pair(db)

    assert db.set_session_archived("tip", True) is True

    assert db.get_session("root")["archived"] == 1
    assert db.get_session("tip")["archived"] == 1
    assert [s["id"] for s in db.list_sessions_rich(order_by_last_active=True)] == []
    assert [s["id"] for s in db.list_sessions_rich(order_by_last_active=True, archived_only=True)] == ["tip"]


def test_unarchiving_compression_tip_unarchives_projected_root(db):
    _compression_pair(db)
    db.set_session_archived("tip", True)

    assert db.set_session_archived("tip", False) is True

    assert db.get_session("root")["archived"] == 0
    assert db.get_session("tip")["archived"] == 0
    assert [s["id"] for s in db.list_sessions_rich(order_by_last_active=True)] == ["tip"]


def test_archived_metadata_list_omits_content_bearing_fields(db):
    db.create_session("archived-test", source="cli")
    db.append_message("archived-test", role="user", content="must-not-read")
    db.set_session_title("archived-test", "private-title")
    db.set_session_archived("archived-test", True)

    statements = []
    db._conn.set_trace_callback(statements.append)
    try:
        rows = db.list_archived_session_metadata(source="cli")
    finally:
        db._conn.set_trace_callback(None)

    assert len(rows) == 1
    row = rows[0]
    assert set(row) == {"id", "source", "last_active", "message_count"}
    assert row["id"] == "archived-test"
    assert row["source"] == "cli"
    assert row["message_count"] == 1
    assert "content" not in "\n".join(statements).lower()


def test_archived_metadata_list_excludes_delegate_sessions(db):
    db.create_session("visible", source="cli")
    db.create_session("delegate", source="cli")
    db._conn.execute(
        "UPDATE sessions SET archived = 1, model_config = ? WHERE id = 'visible'",
        ('{}',),
    )
    db._conn.execute(
        "UPDATE sessions SET archived = 1, model_config = ? WHERE id = 'delegate'",
        ('{"_delegate_from":"visible"}',),
    )
    db._conn.commit()

    rows = db.list_archived_session_metadata(source="cli")

    assert [row["id"] for row in rows] == ["visible"]
