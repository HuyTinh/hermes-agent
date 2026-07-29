"""Deterministic, opt-in repository symbol extraction for ``read_file``.

The index is deliberately narrow: it supports only Python, JavaScript, and
TypeScript declaration nodes, records source bounds rather than source bodies,
and ignores hidden/generated dependency trees.  Consumers keep using the
existing safe file-read path to retrieve a resolved declaration.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
from typing import Iterable

from tree_sitter import Language, Node, Parser
import tree_sitter_javascript as ts_javascript
import tree_sitter_python as ts_python
import tree_sitter_typescript as ts_typescript

from hermes_constants import get_hermes_dir

_CACHE_SCHEMA_VERSION = 1
_IGNORED_DIRS = {
    ".git",
    ".hermes",
    ".serena",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "build",
    "dist",
    "graphify-out",
}
_LANGUAGE_BY_SUFFIX = {
    ".py": ("python", Language(ts_python.language())),
    ".js": ("javascript", Language(ts_javascript.language())),
    ".jsx": ("javascript", Language(ts_javascript.language())),
    ".ts": ("typescript", Language(ts_typescript.language_typescript())),
    ".tsx": ("typescript", Language(ts_typescript.language_tsx())),
}
_DECLARATION_KINDS = {
    "python": {
        "class_definition": "class",
        "function_definition": "function",
    },
    "javascript": {
        "class_declaration": "class",
        "function_declaration": "function",
        "method_definition": "method",
    },
    "typescript": {
        "class_declaration": "class",
        "function_declaration": "function",
        "method_definition": "method",
    },
}


@dataclass(frozen=True)
class Symbol:
    """A declaration with stable relative path and one-based source bounds."""

    name: str
    qualified_name: str
    kind: str
    relative_path: str
    start_line: int
    end_line: int
    language: str
    content_hash: str


class SymbolResolutionError(ValueError):
    """Raised when a requested symbol is absent or cannot be resolved uniquely."""


def _language_for(path: Path) -> tuple[str, Language] | None:
    return _LANGUAGE_BY_SUFFIX.get(path.suffix.lower())


def _content_hash(content: bytes) -> str:
    return sha256(content).hexdigest()


def _declaration_name(node: Node) -> str | None:
    name = node.child_by_field_name("name")
    if name is None:
        return None
    return name.text.decode("utf-8", errors="replace")


def _walk_declarations(
    node: Node,
    *,
    language: str,
    relative_path: str,
    content_hash: str,
    scope: tuple[str, ...] = (),
) -> Iterable[Symbol]:
    kind = _DECLARATION_KINDS[language].get(node.type)
    child_scope = scope
    if kind is not None:
        name = _declaration_name(node)
        if name:
            qualified_name = ".".join((*scope, name))
            effective_kind = "method" if kind == "function" and scope else kind
            yield Symbol(
                name=name,
                qualified_name=qualified_name,
                kind=effective_kind,
                relative_path=relative_path,
                start_line=node.start_point.row + 1,
                end_line=node.end_point.row + 1,
                language=language,
                content_hash=content_hash,
            )
            child_scope = (*scope, name)
    for child in node.named_children:
        yield from _walk_declarations(
            child,
            language=language,
            relative_path=relative_path,
            content_hash=content_hash,
            scope=child_scope,
        )


def index_file(path: str | Path, *, workspace_root: str | Path | None = None) -> tuple[Symbol, ...]:
    """Parse one supported source file and return its declarations in source order."""

    source_path = Path(path)
    language_config = _language_for(source_path)
    if language_config is None:
        return ()
    language, parser_language = language_config
    content = source_path.read_bytes()
    parser = Parser(parser_language)
    tree = parser.parse(content)
    root = Path(workspace_root) if workspace_root is not None else source_path.parent
    try:
        relative_path = source_path.relative_to(root).as_posix()
    except ValueError:
        relative_path = source_path.name
    return tuple(
        _walk_declarations(
            tree.root_node,
            language=language,
            relative_path=relative_path,
            content_hash=_content_hash(content),
        )
    )


def _iter_supported_files(workspace_root: Path) -> Iterable[Path]:
    for current, dirs, files in os.walk(workspace_root, followlinks=False):
        dirs[:] = [name for name in dirs if name not in _IGNORED_DIRS and not name.startswith(".")]
        for name in files:
            path = Path(current) / name
            if not name.startswith(".") and not path.is_symlink() and _language_for(path) is not None:
                yield path


def _cache_path(workspace_root: Path) -> Path:
    cache_root = Path(get_hermes_dir("cache/repo-symbol-index", "repo_symbol_index"))
    key = sha256(str(workspace_root.resolve()).encode("utf-8")).hexdigest()
    return cache_root / f"v{_CACHE_SCHEMA_VERSION}-{key}.json"


def _file_identities(workspace_root: Path, files: tuple[Path, ...]) -> dict[str, str]:
    return {
        path.relative_to(workspace_root).as_posix(): _content_hash(path.read_bytes())
        for path in files
    }


def _cache_payload(
    workspace_root: Path,
    symbols: tuple[Symbol, ...],
    files: tuple[Path, ...],
) -> dict:
    return {
        "schema_version": _CACHE_SCHEMA_VERSION,
        "workspace_root": str(workspace_root.resolve()),
        "files": _file_identities(workspace_root, files),
        "symbols": [asdict(symbol) for symbol in symbols],
    }


def _load_cached_symbols(workspace_root: Path, files: tuple[Path, ...]) -> tuple[Symbol, ...] | None:
    cache_file = _cache_path(workspace_root)
    try:
        payload = json.loads(cache_file.read_text(encoding="utf-8"))
        if payload.get("schema_version") != _CACHE_SCHEMA_VERSION:
            return None
        if payload.get("workspace_root") != str(workspace_root.resolve()):
            return None
        symbols = tuple(Symbol(**item) for item in payload["symbols"])
    except (OSError, ValueError, TypeError, KeyError):
        return None

    current_identities = _file_identities(workspace_root, files)
    if payload.get("files") != current_identities:
        return None
    return symbols


def index_workspace(workspace_root: str | Path) -> tuple[Symbol, ...]:
    """Return a cached symbol index for a workspace without following symlinks."""

    root = Path(workspace_root).resolve()
    if not root.is_dir():
        raise SymbolResolutionError(f"Symbol root is not a directory: {root}")
    files = tuple(_iter_supported_files(root))
    cached = _load_cached_symbols(root, files)
    if cached is not None:
        return cached
    symbols = tuple(symbol for path in files for symbol in index_file(path, workspace_root=root))
    cache_file = _cache_path(root)
    try:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        temporary = cache_file.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(_cache_payload(root, symbols, files), ensure_ascii=False),
            encoding="utf-8",
        )
        temporary.replace(cache_file)
    except OSError:
        pass
    return symbols


def resolve_symbol(symbols: Iterable[Symbol], query: str) -> Symbol:
    """Resolve an exact qualified name or a unique short declaration name."""

    candidates = [symbol for symbol in symbols if symbol.qualified_name == query]
    if not candidates:
        candidates = [symbol for symbol in symbols if symbol.name == query]
    if not candidates:
        raise SymbolResolutionError(f"Symbol not found: {query}")
    if len(candidates) != 1:
        names = ", ".join(sorted(symbol.qualified_name for symbol in candidates)[:10])
        raise SymbolResolutionError(f"Symbol {query!r} is ambiguous; use one of: {names}")
    return candidates[0]
