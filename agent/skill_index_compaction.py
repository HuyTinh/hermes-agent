"""Fail-closed parsing for the opt-in skills-index compaction experiment."""
from __future__ import annotations


def resolve_compact_categories(config: object) -> frozenset[str]:
    if not isinstance(config, dict):
        return frozenset()
    agent = config.get("agent")
    if not isinstance(agent, dict):
        return frozenset()
    experiment = agent.get("skill_index_compaction")
    if not isinstance(experiment, dict) or experiment.get("enabled") is not True:
        return frozenset()
    categories = experiment.get("categories")
    if not isinstance(categories, list) or not all(isinstance(item, str) for item in categories):
        return frozenset()
    return frozenset(item.split("/", 1)[0] for item in categories if item)


def resolve_compact_skill_tags(config: object) -> dict[str, tuple[str, ...]]:
    if not isinstance(config, dict):
        return {}
    agent = config.get("agent")
    experiment = agent.get("skill_index_compaction") if isinstance(agent, dict) else None
    if not isinstance(experiment, dict) or experiment.get("enabled") is not True:
        return {}
    raw = experiment.get("skill_tags")
    if not isinstance(raw, dict):
        return {}
    result: dict[str, tuple[str, ...]] = {}
    for name, tags in raw.items():
        if isinstance(name, str) and isinstance(tags, list) and tags and all(isinstance(tag, str) and tag for tag in tags):
            result[name] = tuple(tags)
    return result


def render_compact_category(
    category: str, names: list[str], tags: dict[str, tuple[str, ...]]
) -> str | None:
    entries: list[str] = []
    for name in sorted(set(names)):
        value = tags.get(name)
        if not value:
            return None
        entries.append(f"{name} — {', '.join(value)}")
    return f"  {category} [compact]: {'; '.join(entries)}"
