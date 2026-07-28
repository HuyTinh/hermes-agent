from hermes_cli.config import DEFAULT_CONFIG


def test_skill_index_compaction_is_canonical_default_off():
    assert DEFAULT_CONFIG["agent"]["skill_index_compaction"] == {
        "enabled": False,
        "categories": [],
        "skill_tags": {},
    }
