"""Synthetic, redacted skill fixtures for private skill-index benchmarks."""
from __future__ import annotations

import hashlib
import json
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Iterator


CREATIVE_SKILL_TAGS: dict[str, tuple[str, ...]] = {
    "architecture-diagram": ("architecture", "SVG", "cloud"),
    "ascii-art": ("ASCII", "figlet", "image"),
    "ascii-video": ("ASCII", "video", "GIF"),
    "baoyu-infographic": ("infographic", "layouts", "visualization"),
    "claude-design": ("HTML", "landing page", "prototype"),
    "code-flow-story": ("code flow", "source", "HTML"),
    "comfyui": ("diffusion", "image", "video"),
    "design-md": ("DESIGN.md", "tokens", "validation"),
    "excalidraw": ("diagram", "Excalidraw", "JSON"),
    "frontend-visual-preflight": ("frontend", "visual QA", "usability"),
    "humanizer": ("writing", "voice", "AI-isms"),
    "manim-video": ("Manim", "math", "animation"),
    "p5js": ("p5.js", "shaders", "interactive"),
    "popular-web-designs": ("design systems", "HTML", "CSS"),
    "pretext": ("browser demo", "text layout", "creative"),
    "short-form-video-production": ("TikTok", "Reels", "Shorts"),
    "sketch": ("HTML mockup", "variants", "compare"),
    "songwriting-and-ai-music": ("songwriting", "Suno", "music"),
    "touchdesigner-mcp": ("TouchDesigner", "MCP", "visuals"),
}


@dataclass(frozen=True)
class SyntheticSkillCatalogue:
    root: Path
    category: str
    skill_tags: dict[str, tuple[str, ...]]
    identity: str


def _catalogue_identity(skill_tags: dict[str, tuple[str, ...]]) -> str:
    canonical = json.dumps(
        {name: list(tags) for name, tags in sorted(skill_tags.items())},
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _skill_markdown(name: str, tags: tuple[str, ...]) -> str:
    return (
        "---\n"
        f"name: {name}\n"
        f"description: Synthetic benchmark skill for {', '.join(tags)}\n"
        "---\n"
    )


@contextmanager
def temporary_creative_skill_catalogue() -> Iterator[SyntheticSkillCatalogue]:
    """Yield an internally-created, disposable creative-only skill root."""
    with TemporaryDirectory(prefix="hermes-skill-index-") as temporary_root:
        root = Path(temporary_root)
        for name, tags in CREATIVE_SKILL_TAGS.items():
            skill_file = root / "creative" / name / "SKILL.md"
            skill_file.parent.mkdir(parents=True, exist_ok=True)
            skill_file.write_text(_skill_markdown(name, tags), encoding="utf-8", newline="\n")
        yield SyntheticSkillCatalogue(
            root=root,
            category="creative",
            skill_tags=dict(CREATIVE_SKILL_TAGS),
            identity=_catalogue_identity(CREATIVE_SKILL_TAGS),
        )
