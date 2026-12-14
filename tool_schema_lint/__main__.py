"""CLI: python -m tool_schema_lint tools.json [--strict]"""
import argparse
import json
import sys

from .lint import lint_tools


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="tool_schema_lint", description="Lint LLM tool definitions (JSON).")
    p.add_argument("file", help="JSON file with one tool or a list of tools")
    p.add_argument("--strict", action="store_true", help="treat warnings as errors")
    a = p.parse_args(argv)
    with open(a.file, encoding="utf-8") as f:
        data = json.load(f)
    tools = data if isinstance(data, list) else data.get("tools", [data]) if isinstance(data, dict) else []
    issues = lint_tools(tools)
    for i in issues:
        print(i)
    errors = sum(i.level == "error" for i in issues)
    warnings = len(issues) - errors
    print(f"{len(tools)} tools, {errors} errors, {warnings} warnings")
    return 1 if errors or (a.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
