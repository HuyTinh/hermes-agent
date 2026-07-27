#!/usr/bin/env python
"""Select only directly matched Maven test classes from a project diff.

This intentionally conservative helper never widens an unclear change to a full
suite. It selects a changed test itself plus tests with the exact production
class name or an explicit import of that class.
"""
from __future__ import annotations

import argparse
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence


@dataclass(frozen=True)
class Selection:
    selector: str
    reason: str


def _java_fqn(path: Path, marker: str) -> str | None:
    parts = path.as_posix().split(marker, 1)
    if len(parts) != 2 or not parts[1].endswith(".java"):
        return None
    return parts[1][:-5].replace("/", ".")


def _test_class_name(path: Path) -> str | None:
    stem = path.stem
    return stem if stem.endswith("Test") else None


def select_direct_tests(
    changed_paths: Iterable[Path], test_sources: Iterable[tuple[Path, str]]
) -> Selection:
    """Return a comma-separated Surefire selector without heuristic expansion."""
    test_list = list(test_sources)
    selected: set[str] = set()
    main_classes: list[tuple[str, str]] = []

    for changed in changed_paths:
        posix = changed.as_posix()
        changed_test = _test_class_name(changed) if "src/test/java/" in posix else None
        if changed_test:
            selected.add(changed_test)
        fqn = _java_fqn(changed, "src/main/java/")
        if fqn:
            main_classes.append((fqn.rsplit(".", 1)[-1], fqn))

    for test_path, content in test_list:
        test_name = _test_class_name(test_path)
        if not test_name:
            continue
        for class_name, fqn in main_classes:
            if test_name == f"{class_name}Test" or f"import {fqn};" in content:
                selected.add(test_name)
                break

    if not selected:
        return Selection(selector="", reason="no exact Java test match")
    return Selection(selector=",".join(sorted(selected)), reason="exact Java test matches")


def _read_test_sources(project_dir: Path) -> list[tuple[Path, str]]:
    root = project_dir / "src" / "test" / "java"
    if not root.exists():
        return []
    sources: list[tuple[Path, str]] = []
    for path in root.rglob("*.java"):
        try:
            sources.append((path.relative_to(project_dir), path.read_text(encoding="utf-8", errors="replace")))
        except OSError:
            continue
    return sources


def _git_changed_paths(project_dir: Path, base: str) -> list[Path]:
    commands = [
        ["git", "diff", "--name-only", base],
        ["git", "ls-files", "--others", "--exclude-standard"],
    ]
    changed: set[Path] = set()
    for command in commands:
        completed = subprocess.run(command, cwd=project_dir, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        if completed.returncode:
            raise ValueError(f"could not inspect project diff: {' '.join(command)}")
        changed.update(Path(line) for line in completed.stdout.splitlines() if line)
    return sorted(changed)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--base", default="HEAD", help="Git revision used when no --changed-file is supplied")
    parser.add_argument("--changed-file", action="append", help="Project-relative changed path; repeatable")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    project_dir = args.project.resolve()
    if not project_dir.is_dir():
        print(f"maven_test_selector: project directory does not exist: {project_dir}")
        return 2
    try:
        changed = [Path(item) for item in args.changed_file] if args.changed_file else _git_changed_paths(project_dir, args.base)
        selection = select_direct_tests(changed, _read_test_sources(project_dir))
    except (OSError, ValueError) as exc:
        print(f"maven_test_selector: {exc}")
        return 2
    print(f"SELECTOR: {selection.selector or 'NONE'}")
    print(f"Reason: {selection.reason}")
    print(f"Changed paths inspected: {len(changed)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
