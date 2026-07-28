import json

from hermes_cli import prompt_size


def test_tool_schema_inventory_reconciles_bytes_and_names(monkeypatch):
    monkeypatch.setattr(
        "tools.registry.registry.get_tool_to_toolset_map",
        lambda: {"read_file": "file", "plugin_lookup": "plugins"},
    )
    tools = [
        {"name": "read_file", "description": "Read", "parameters": {}},
        {"name": "plugin_lookup", "description": "Optional", "parameters": {}},
    ]

    inventory = prompt_size._compute_tool_schema_inventory(tools)

    assert [entry["name"] for entry in inventory] == ["plugin_lookup", "read_file"]
    assert sum(entry["json_bytes"] for entry in inventory) == sum(
        len(json.dumps(tool, ensure_ascii=False).encode("utf-8")) for tool in tools
    )
    assert inventory[0]["toolset"] == "plugins"
    assert inventory[0]["deferral_candidate"] is True
    assert inventory[1]["deferral_candidate"] is False
    assert inventory[1]["fallback"] == "direct_visible"
