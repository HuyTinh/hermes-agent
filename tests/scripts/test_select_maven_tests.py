from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))


def _test_source(path: str, content: str = "") -> tuple[Path, str]:
    return Path(path), content


def test_selects_only_same_name_and_explicit_import_dependents():
    from select_maven_tests import select_direct_tests

    changed = [
        Path("src/main/java/com/example/imports/ImportReceiptServiceImpl.java"),
    ]
    tests = [
        _test_source("src/test/java/com/example/imports/ImportReceiptServiceImplTest.java"),
        _test_source(
            "src/test/java/com/example/imports/ManualImportStrategyTest.java",
            "import com.example.imports.ImportReceiptServiceImpl;",
        ),
        _test_source("src/test/java/com/example/assets/AssetServiceImplTest.java"),
    ]

    result = select_direct_tests(changed, tests)

    assert result.selector == "ImportReceiptServiceImplTest,ManualImportStrategyTest"
    assert result.reason == "exact Java test matches"


def test_selects_an_explicitly_changed_test_even_without_a_production_change():
    from select_maven_tests import select_direct_tests

    changed = [Path("src/test/java/com/example/orders/OrderControllerTest.java")]
    tests = [_test_source("src/test/java/com/example/orders/OrderControllerTest.java")]

    result = select_direct_tests(changed, tests)

    assert result.selector == "OrderControllerTest"


@pytest.mark.parametrize(
    "changed_path",
    [
        "src/main/resources/application.yml",
        "database/2026-07-15-import-receipt.sql",
        "pom.xml",
    ],
)
def test_returns_no_selector_for_non_java_change_without_a_direct_test(changed_path: str):
    from select_maven_tests import select_direct_tests

    result = select_direct_tests([Path(changed_path)], [])

    assert result.selector == ""
    assert result.reason == "no exact Java test match"


def test_cli_reports_no_focused_test_instead_of_expanding_to_full_suite(tmp_path: Path, capsys):
    from select_maven_tests import main

    project = tmp_path / "project"
    project.mkdir()
    (project / "src/test/java/com/example").mkdir(parents=True)

    exit_code = main(["--project", str(project), "--changed-file", "src/main/resources/application.yml"])

    assert exit_code == 0
    assert "SELECTOR: NONE" in capsys.readouterr().out
