import json
import subprocess
import sys
from pathlib import Path

from tool_schema_lint import lint_tool, lint_tools

GOOD = {
    "name": "search_docs",
    "description": "Search the product docs and return the top passages.",
    "input_schema": {
        "type": "object",
        "properties": {"query": {"type": "string", "description": "What to search for"}},
        "required": ["query"],
    },
}


def msgs(issues):
    return [i.message for i in issues]


def test_good_tool_has_no_issues():
    assert lint_tool(GOOD) == []


def test_openai_parameters_key_is_accepted():
    t = dict(GOOD)
    t["parameters"] = t.pop("input_schema")
    assert lint_tool(t) == []


def test_bad_name():
    t = dict(GOOD, name="get weather")
    assert any("name must match" in m for m in msgs(lint_tool(t)))


def test_missing_and_short_description():
    assert any(i.level == "error" for i in lint_tool(dict(GOOD, description="")))
    issues = lint_tool(dict(GOOD, description="Search"))
    assert [i.level for i in issues] == ["warning"]


def test_required_field_not_in_properties():
    t = json.loads(json.dumps(GOOD))
    t["input_schema"]["required"].append("lang")
    assert "required field 'lang' is not in properties" in msgs(lint_tool(t))


def test_unknown_type_and_missing_param_description():
    t = json.loads(json.dumps(GOOD))
    t["input_schema"]["properties"]["k"] = {"type": "int"}
    m = msgs(lint_tool(t))
    assert "unknown type 'int'" in m
    assert "parameter has no description" in m


def test_array_without_items_and_nested_items_checked():
    t = json.loads(json.dumps(GOOD))
    t["input_schema"]["properties"]["tags"] = {"type": "array", "description": "Tags"}
    assert "array has no 'items' schema" in msgs(lint_tool(t))
    t["input_schema"]["properties"]["tags"]["items"] = {"type": "strng"}
    assert "unknown type 'strng'" in msgs(lint_tool(t))


def test_enum_rules():
    t = json.loads(json.dumps(GOOD))
    t["input_schema"]["properties"]["mode"] = {"type": "string", "description": "Mode", "enum": []}
    assert "'enum' must be a non-empty list" in msgs(lint_tool(t))
    t["input_schema"]["properties"]["mode"]["enum"] = ["a", "a"]
    assert "'enum' has duplicate values" in msgs(lint_tool(t))


def test_top_level_must_be_object_and_schema_required():
    t = dict(GOOD, input_schema={"type": "string"})
    assert any("top-level schema" in m for m in msgs(lint_tool(t)))
    t = {k: v for k, v in GOOD.items() if k != "input_schema"}
    assert any("no 'input_schema'" in m for m in msgs(lint_tool(t)))


def test_duplicate_tool_names():
    assert "tool name used 2 times" in msgs(lint_tools([GOOD, GOOD]))


def test_cli_exit_codes(tmp_path):
    root = Path(__file__).resolve().parents[1]
    ok = tmp_path / "ok.json"
    ok.write_text(json.dumps([GOOD]), encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "tool_schema_lint", str(ok)], cwd=root, capture_output=True, text=True)
    assert r.returncode == 0 and "0 errors" in r.stdout
    r = subprocess.run([sys.executable, "-m", "tool_schema_lint", str(root / "examples" / "tools.json")],
                       cwd=root, capture_output=True, text=True)
    assert r.returncode == 1 and "ERROR" in r.stdout
