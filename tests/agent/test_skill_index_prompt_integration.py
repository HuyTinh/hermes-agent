from agent.prompt_builder import build_skills_system_prompt, clear_skills_system_prompt_cache


def _skill(root, category, name, description):
    path = root / "skills" / category / name
    path.mkdir(parents=True)
    (path / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {description}\n---\n")


def test_tagged_compaction_preserves_names_and_falls_back_when_a_tag_is_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    _skill(tmp_path, "office", "xlsx", "Excel formulas and CSV")
    _skill(tmp_path, "office", "pdf", "PDF forms and edits")
    clear_skills_system_prompt_cache(clear_snapshot=True)

    full = build_skills_system_prompt()
    partial = build_skills_system_prompt(
        compact_categories=frozenset({"office"}),
        compact_skill_tags={"xlsx": ("Excel", "CSV")},
    )
    compact = build_skills_system_prompt(
        compact_categories=frozenset({"office"}),
        compact_skill_tags={"xlsx": ("Excel", "CSV"), "pdf": ("PDF", "forms")},
    )

    assert partial == full
    assert "office [compact]: pdf — PDF, forms; xlsx — Excel, CSV" in compact
    assert "xlsx" in compact and "pdf" in compact
    assert "Excel formulas and CSV" not in compact
