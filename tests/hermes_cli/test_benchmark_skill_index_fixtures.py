from pathlib import Path

from hermes_cli.benchmark_skill_index_fixtures import (
    CREATIVE_SKILL_TAGS,
    temporary_creative_skill_catalogue,
)


def test_synthetic_creative_catalogue_has_all_reviewed_skills_and_tags():
    with temporary_creative_skill_catalogue() as catalogue:
        skill_files = sorted(catalogue.root.glob("creative/*/SKILL.md"))
        names = [path.parent.name for path in skill_files]

        assert names == sorted(CREATIVE_SKILL_TAGS)
        assert len(names) == 19
        assert catalogue.category == "creative"
        for skill_file in skill_files:
            content = skill_file.read_text(encoding="utf-8")
            name = skill_file.parent.name
            assert f"name: {name}" in content
            assert "description: Synthetic benchmark skill for" in content
            assert ", ".join(CREATIVE_SKILL_TAGS[name]) in content
            assert tuple(catalogue.skill_tags[name]) == CREATIVE_SKILL_TAGS[name]


def test_synthetic_creative_catalogue_content_is_redacted_and_removed_after_use():
    with temporary_creative_skill_catalogue() as catalogue:
        root = catalogue.root
        contents = "\n".join(
            path.read_text(encoding="utf-8")
            for path in root.glob("creative/*/SKILL.md")
        )
        lowered = contents.lower()

        assert str(root) not in contents
        assert ":\\" not in contents
        assert "/users/" not in lowered
        assert "api_key" not in lowered
        assert "session_id" not in lowered
        assert "prompt:" not in lowered
        assert catalogue.identity

    assert not root.exists()


def test_synthetic_catalogue_identity_is_stable_for_equivalent_catalogues():
    with temporary_creative_skill_catalogue() as first, temporary_creative_skill_catalogue() as second:
        assert first.identity == second.identity
        assert first.root != second.root
