# Creative Skill-Index Tag Audit — 2026-07-28

Status: offline, default-off candidate audit. This is not runtime configuration and does not enable skill-index compaction.

## Boundary

- Candidate category: `creative`.
- All 19 currently visible candidate skills have manually curated, short trigger tags below.
- No skill body is trimmed or copied here; only names and index-level tags are represented.
- No category is marked mandatory/protected for this narrowly scoped visual/creative candidate. This is a review finding, not a claim that the skills are unimportant: capability names and tags remain visible, and `skill_view` remains unchanged.
- Tags are source-reviewed labels, not generated at runtime from descriptions.

## Curated tag manifest

| Skill | Trigger tags |
|---|---|
| architecture-diagram | architecture; SVG; cloud |
| ascii-art | ASCII; figlet; image |
| ascii-video | ASCII; video; GIF |
| baoyu-infographic | infographic; layouts; visualization |
| claude-design | HTML; landing page; prototype |
| code-flow-story | code flow; source; HTML |
| comfyui | diffusion; image; video |
| design-md | DESIGN.md; tokens; validation |
| excalidraw | diagram; Excalidraw; JSON |
| frontend-visual-preflight | frontend; visual QA; usability |
| humanizer | writing; voice; AI-isms |
| manim-video | Manim; math; animation |
| p5js | p5.js; shaders; interactive |
| popular-web-designs | design systems; HTML; CSS |
| pretext | browser demo; text layout; creative |
| short-form-video-production | TikTok; Reels; Shorts |
| sketch | HTML mockup; variants; compare |
| songwriting-and-ai-music | songwriting; Suno; music |
| touchdesigner-mcp | TouchDesigner; MCP; visuals |

## Exact rendered-index measurement

Measured through `build_skills_system_prompt()` with the current local skill view, not estimated from source length:

```text
Full skills index:      17,630 UTF-8 bytes
Creative two-tier view: 16,980 UTF-8 bytes
Reduction:                 650 UTF-8 bytes
```

The candidate passes the predeclared structural threshold:

```text
>= 500 bytes: PASS
>= 3% of the 15,867-byte active skills-index baseline (476 bytes): PASS
all 19 tags present: PASS
```

## Decision

`creative` is eligible only for the next deterministic configuration/rollback test phase. It remains **default-off** and is not enabled in the current profile. The measurement is not provider-token evidence and is insufficient for promotion.

Before any provider-backed report-only pilot, require:

1. a source-controlled test fixture that applies precisely this manifest;
2. full-index override and missing-tag fallback verification using this candidate;
3. confirmation that no active profile config is changed;
4. bounded paired quality/token protocol approval.
