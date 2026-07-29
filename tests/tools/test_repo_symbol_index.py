from pathlib import Path

import pytest

from tools.repo_symbol_index import SymbolResolutionError, index_file, index_workspace, resolve_symbol


def test_index_file_returns_qualified_python_symbols_with_one_based_bounds(tmp_path: Path):
    source = tmp_path / "sample.py"
    source.write_text(
        "class Service:\n"
        "    def run(self):\n"
        "        return 1\n"
        "\n"
        "def helper():\n"
        "    return 2\n",
        encoding="utf-8",
    )

    symbols = index_file(source)

    assert [(symbol.qualified_name, symbol.kind, symbol.start_line, symbol.end_line) for symbol in symbols] == [
        ("Service", "class", 1, 3),
        ("Service.run", "method", 2, 3),
        ("helper", "function", 5, 6),
    ]


@pytest.mark.parametrize(
    ("filename", "source", "expected"),
    [
        ("sample.js", "class Service { run() { return 1; } }", [("Service", "class"), ("Service.run", "method")]),
        ("sample.ts", "class Service { run(): number { return 1; } }", [("Service", "class"), ("Service.run", "method")]),
    ],
)
def test_index_file_extracts_javascript_and_typescript_declarations(
    tmp_path: Path,
    filename: str,
    source: str,
    expected: list[tuple[str, str]],
):
    path = tmp_path / filename
    path.write_text(source, encoding="utf-8")

    assert [(symbol.qualified_name, symbol.kind) for symbol in index_file(path)] == expected


def test_resolve_symbol_rejects_ambiguous_unqualified_name(tmp_path: Path):
    source = tmp_path / "sample.py"
    source.write_text(
        "class First:\n"
        "    def run(self):\n"
        "        pass\n"
        "\n"
        "class Second:\n"
        "    def run(self):\n"
        "        pass\n",
        encoding="utf-8",
    )

    with pytest.raises(SymbolResolutionError, match="First.run.*Second.run"):
        resolve_symbol(index_file(source), "run")


def test_resolve_symbol_accepts_exact_qualified_name(tmp_path: Path):
    source = tmp_path / "sample.py"
    source.write_text(
        "class First:\n"
        "    def run(self):\n"
        "        pass\n",
        encoding="utf-8",
    )

    symbol = resolve_symbol(index_file(source), "First.run")

    assert symbol.start_line == 2
    assert symbol.end_line == 3


def test_workspace_cache_invalidates_when_a_previously_empty_file_gains_a_symbol(tmp_path: Path, monkeypatch):
    import tools.repo_symbol_index as indexer

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    source = workspace / "sample.py"
    source.write_text("# intentionally empty\n", encoding="utf-8")
    monkeypatch.setattr(indexer, "_cache_path", lambda _root: tmp_path / "symbols.json")

    assert index_workspace(workspace) == ()

    source.write_text("def added():\n    return 1\n", encoding="utf-8")

    assert [symbol.qualified_name for symbol in index_workspace(workspace)] == ["added"]
