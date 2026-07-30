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


def test_changed_test_uses_fully_qualified_selector_when_simple_name_is_duplicated():
    from select_maven_tests import select_direct_tests

    changed = [Path("src/test/java/com/example/first/ApiTest.java")]
    tests = [
        _test_source("src/test/java/com/example/first/ApiTest.java"),
        _test_source("src/test/java/com/example/second/ApiTest.java"),
    ]

    result = select_direct_tests(changed, tests)

    assert result.selector == "com.example.first.ApiTest"


def test_duplicate_name_in_another_reactor_module_also_uses_fully_qualified_selector():
    from select_maven_tests import select_direct_tests

    changed = [Path("modules/api/src/test/java/com/example/api/ApiTest.java")]
    tests = [
        _test_source("modules/api/src/test/java/com/example/api/ApiTest.java"),
        _test_source("modules/core/src/test/java/com/example/core/ApiTest.java"),
    ]

    result = select_direct_tests(changed, tests)

    assert result.selector == "com.example.api.ApiTest"


def test_selection_preserves_legacy_selector_constructor_contract():
    from select_maven_tests import Selection

    result = Selection(selector="LegacyTest", reason="legacy caller")

    assert result.selector == "LegacyTest"
    assert [
        (target.module, target.kind, target.goal, target.selector)
        for target in result.targets
    ] == [(".", "unit", "test", "LegacyTest")]


def test_groups_cross_module_test_under_its_own_reactor_module():
    from select_maven_tests import select_direct_tests

    changed = [Path("modules/core/src/main/java/com/example/core/ClockService.java")]
    tests = [
        _test_source(
            "modules/api/src/test/java/com/example/api/ApiControllerTest.java",
            "import com.example.core.ClockService;",
        )
    ]

    result = select_direct_tests(changed, tests)

    assert [
        (target.module, target.kind, target.goal, target.selector)
        for target in result.targets
    ] == [("modules/api", "unit", "test", "ApiControllerTest")]


def test_classifies_changed_failsafe_test_as_integration_target():
    from select_maven_tests import select_direct_tests

    changed = [Path("services/orders/src/test/java/com/example/orders/OrderFlowIT.java")]
    tests = [_test_source("services/orders/src/test/java/com/example/orders/OrderFlowIT.java")]

    result = select_direct_tests(changed, tests)

    assert [
        (target.module, target.kind, target.goal, target.selector)
        for target in result.targets
    ] == [("services/orders", "integration", "verify", "OrderFlowIT")]


@pytest.mark.parametrize("name", ["OrderTests", "LegacyTestCase"])
def test_classifies_all_default_surefire_name_patterns_as_unit(name: str):
    from select_maven_tests import select_direct_tests

    path = Path(f"src/test/java/com/example/{name}.java")
    result = select_direct_tests([path], [_test_source(path.as_posix())])

    assert [(target.kind, target.goal, target.selector) for target in result.targets] == [
        ("unit", "test", name)
    ]


def test_ambiguous_surefire_failsafe_name_fails_closed_without_a_focused_target():
    from select_maven_tests import select_direct_tests

    path = Path("src/test/java/com/example/ITest.java")
    result = select_direct_tests([path], [_test_source(path.as_posix())])

    assert result.targets == ()
    assert result.reason == "no exact Java test match"


def test_reads_java_test_sources_from_nested_modules(tmp_path):
    from select_maven_tests import _read_test_sources

    source = (
        tmp_path
        / "modules"
        / "api"
        / "src"
        / "test"
        / "java"
        / "com"
        / "example"
        / "ApiControllerTest.java"
    )
    source.parent.mkdir(parents=True)
    source.write_text("class ApiControllerTest {}", encoding="utf-8")

    discovered = _read_test_sources(tmp_path)

    assert discovered == [
        (
            Path("modules/api/src/test/java/com/example/ApiControllerTest.java"),
            "class ApiControllerTest {}",
        )
    ]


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
