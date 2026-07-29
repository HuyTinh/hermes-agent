import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from tools.file_tools import READ_FILE_SCHEMA, read_file_tool
from tools.repo_symbol_index import Symbol


def test_read_file_schema_exposes_opt_in_symbol_selector():
    assert READ_FILE_SCHEMA["parameters"]["properties"]["symbol"]["type"] == "string"


@patch("tools.file_tools._get_file_ops")
@patch("tools.file_tools.index_file")
def test_read_file_symbol_reads_only_resolved_declaration_lines(mock_index_file, mock_get_file_ops, tmp_path: Path):
    source = tmp_path / "sample.py"
    source.write_text("class Service:\n    def run(self):\n        return 1\n", encoding="utf-8")
    mock_index_file.return_value = (
        Symbol(
            name="run",
            qualified_name="Service.run",
            kind="method",
            relative_path="sample.py",
            start_line=2,
            end_line=3,
            language="python",
            content_hash="a" * 64,
        ),
    )
    result_obj = MagicMock()
    result_obj.content = "2|    def run(self):\n3|        return 1"
    result_obj.to_dict.return_value = {
        "content": result_obj.content,
        "total_lines": 3,
        "file_size": source.stat().st_size,
        "truncated": False,
    }
    mock_ops = MagicMock()
    mock_ops.read_file.return_value = result_obj
    mock_get_file_ops.return_value = mock_ops

    result = json.loads(read_file_tool(str(source), symbol="Service.run"))

    mock_ops.read_file.assert_called_once_with(str(source), 2, 2)
    assert result["symbol"] == {
        "qualified_name": "Service.run",
        "kind": "method",
        "start_line": 2,
        "end_line": 3,
    }
