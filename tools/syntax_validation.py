"""Local, side-effect-free syntax validation for patch candidates."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SyntaxValidationResult:
    """Syntax verdict for candidate source text."""

    status: str
    language: str | None = None
    diagnostic: str | None = None
    line: int | None = None
    column: int | None = None


_LANGUAGE_LOADERS = {
    ".py": ("python", "tree_sitter_python", "language"),
    ".js": ("javascript", "tree_sitter_javascript", "language"),
    ".ts": ("typescript", "tree_sitter_typescript", "language_typescript"),
    ".tsx": ("tsx", "tree_sitter_typescript", "language_tsx"),
}


def _first_problem(node):
    if node.type == "ERROR" or node.is_missing:
        return node
    for child in node.children:
        problem = _first_problem(child)
        if problem is not None:
            return problem
    return None


def validate_syntax(path: str, content: str) -> SyntaxValidationResult:
    """Validate supported candidate source without reading or writing files."""
    spec = _LANGUAGE_LOADERS.get(Path(path).suffix.lower())
    if spec is None:
        return SyntaxValidationResult(status="skipped")

    language_name, module_name, factory_name = spec
    try:
        from importlib import import_module
        from tree_sitter import Language, Parser

        grammar = import_module(module_name)
        parser = Parser(Language(getattr(grammar, factory_name)()))
    except Exception as exc:  # parser availability is an opt-in enhancement
        return SyntaxValidationResult(
            status="skipped",
            language=language_name,
            diagnostic=f"Parser unavailable: {type(exc).__name__}",
        )

    root = parser.parse(content.encode("utf-8")).root_node
    problem = _first_problem(root)
    if problem is None:
        return SyntaxValidationResult(status="valid", language=language_name)

    row, column = problem.start_point
    problem_kind = "missing syntax" if problem.is_missing else "parse error"
    return SyntaxValidationResult(
        status="invalid",
        language=language_name,
        diagnostic=f"Tree-sitter {problem_kind}: {problem.type}",
        line=row + 1,
        column=column + 1,
    )
