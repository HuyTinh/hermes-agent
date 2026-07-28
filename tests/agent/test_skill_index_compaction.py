from agent.skill_index_compaction import (
    render_compact_category,
    resolve_compact_categories,
    resolve_compact_skill_tags,
)


def test_compact_categories_are_disabled_by_default_and_unknown_values_fail_closed():
    assert resolve_compact_categories({}) == frozenset()
    assert resolve_compact_categories({"agent": {"skill_index_compaction": {"categories": ["creative"]}}}) == frozenset()


def test_compact_categories_require_explicit_opt_in_and_are_top_level_names():
    cfg = {"agent": {"skill_index_compaction": {"enabled": True, "categories": ["creative", "creative/sub"]}}}
    assert resolve_compact_categories(cfg) == frozenset({"creative"})


def test_compact_skill_tags_require_explicit_opt_in_and_fail_closed_for_bad_metadata():
    cfg = {"agent": {"skill_index_compaction": {"enabled": True, "skill_tags": {"xlsx": ["Excel", "CSV"], "bad": ["ok", 1]}}}}
    assert resolve_compact_skill_tags(cfg) == {"xlsx": ("Excel", "CSV")}
    assert resolve_compact_skill_tags({"agent": {"skill_index_compaction": {"enabled": False, "skill_tags": {"xlsx": ["Excel"]}}}}) == {}


def test_compact_renderer_keeps_names_and_tags_or_fails_closed():
    assert render_compact_category("office", ["xlsx", "pdf"], {"xlsx": ("Excel",), "pdf": ("PDF", "forms")}) == "  office [compact]: pdf — PDF, forms; xlsx — Excel"
    assert render_compact_category("office", ["xlsx", "pdf"], {"xlsx": ("Excel",)}) is None
