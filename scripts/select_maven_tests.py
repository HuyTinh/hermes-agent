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
class TestTarget:
    module: str
    kind: str
    goal: str
    selector: str


@dataclass(frozen=True, init=False)
class Selection:
    targets: tuple[TestTarget, ...]
    reason: str

    def __init__(
        self,
        selector: str = "",
        reason: str = "",
        *,
        targets: Iterable[TestTarget] | None = None,
    ) -> None:
        """Accept the legacy selector constructor and the structured target form."""
        if targets is not None and selector:
            raise ValueError("provide selector or targets, not both")
        resolved_targets = tuple(targets) if targets is not None else ()
        if selector:
            resolved_targets = (
                TestTarget(
                    module=".",
                    kind="unit",
                    goal="test",
                    selector=selector,
                ),
            )
        object.__setattr__(self, "targets", resolved_targets)
        object.__setattr__(self, "reason", reason)

    @property
    def selector(self) -> str:
        """Backward-compatible aggregate selector for existing callers."""
        names = {
            name
            for target in self.targets
            for name in target.selector.split(",")
        }
        return ",".join(sorted(names))


def _java_fqn(path: Path, marker: str) -> str | None:
    parts = path.as_posix().split(marker, 1)
    if len(parts) != 2 or not parts[1].endswith(".java"):
        return None
    return parts[1][:-5].replace("/", ".")


def _test_kind(path: Path) -> str | None:
    stem = path.stem
    unit_match = stem.startswith("Test") or stem.endswith(("Test", "Tests", "TestCase"))
    integration_match = stem.startswith("IT") or stem.endswith(("IT", "ITCase"))
    if unit_match and integration_match:
        return None
    if integration_match:
        return "integration"
    if unit_match:
        return "unit"
    return None


def _module_for_path(path: Path, marker: str) -> str | None:
    parts = path.as_posix().split(marker, 1)
    if len(parts) != 2:
        return None
    return parts[0].rstrip("/") or "."


def select_direct_tests(
    changed_paths: Iterable[Path], test_sources: Iterable[tuple[Path, str]]
) -> Selection:
    """Return exact Maven test targets grouped by module and test lane."""
    test_list = list(test_sources)
    selected: dict[tuple[str, str], set[str]] = {}
    main_classes: list[tuple[str, str]] = []
    test_name_counts: dict[tuple[str, str], int] = {}
    for test_path, _ in test_list:
        test_kind = _test_kind(test_path)
        module = _module_for_path(test_path, "src/test/java/")
        if test_kind and module is not None:
            key = (test_kind, test_path.stem)
            test_name_counts[key] = test_name_counts.get(key, 0) + 1

    def exact_selector(path: Path, module: str, kind: str) -> str:
        if test_name_counts.get((kind, path.stem), 0) > 1:
            return _java_fqn(path, "src/test/java/") or path.stem
        return path.stem

    for changed in changed_paths:
        posix = changed.as_posix()
        changed_kind = _test_kind(changed) if "src/test/java/" in posix else None
        if changed_kind:
            module = _module_for_path(changed, "src/test/java/") or "."
            selected.setdefault((module, changed_kind), set()).add(
                exact_selector(changed, module, changed_kind)
            )
        fqn = _java_fqn(changed, "src/main/java/")
        if fqn:
            main_classes.append((fqn.rsplit(".", 1)[-1], fqn))

    for test_path, content in test_list:
        test_kind = _test_kind(test_path)
        module = _module_for_path(test_path, "src/test/java/")
        if not test_kind or module is None:
            continue
        for class_name, fqn in main_classes:
            conventional_names = {
                f"Test{class_name}",
                f"{class_name}Test",
                f"{class_name}Tests",
                f"{class_name}TestCase",
                f"{class_name}IT",
                f"IT{class_name}",
                f"{class_name}ITCase",
            }
            if test_path.stem in conventional_names or f"import {fqn};" in content:
                selected.setdefault((module, test_kind), set()).add(
                    exact_selector(test_path, module, test_kind)
                )
                break

    if not selected:
        return Selection(targets=(), reason="no exact Java test match")
    targets = tuple(
        TestTarget(
            module=module,
            kind=kind,
            goal="verify" if kind == "integration" else "test",
            selector=",".join(sorted(names)),
        )
        for (module, kind), names in sorted(selected.items())
    )
    return Selection(targets=targets, reason="exact Java test matches")


def _read_test_sources(project_dir: Path) -> list[tuple[Path, str]]:
    sources: list[tuple[Path, str]] = []
    for source_root in project_dir.glob("**/src/test/java"):
        if not source_root.is_dir():
            continue
        for path in source_root.rglob("*.java"):
            try:
                sources.append(
                    (
                        path.relative_to(project_dir),
                        path.read_text(encoding="utf-8", errors="replace"),
                    )
                )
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
        completed = subprocess.run(
            command,
            cwd=project_dir,
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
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
    for target in selection.targets:
        print(
            "TARGET: "
            f"module={target.module} kind={target.kind} "
            f"goal={target.goal} selector={target.selector}"
        )
    print(f"Reason: {selection.reason}")
    print(f"Changed paths inspected: {len(changed)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
