"""Rules for LLM tool / function definitions.

A tool looks like this (Anthropic style; OpenAI's "parameters" key is accepted too):

    {"name": "get_weather",
     "description": "Get the current weather for a city.",
     "input_schema": {"type": "object",
                      "properties": {"city": {"type": "string", "description": "City name"}},
                      "required": ["city"]}}
"""
from __future__ import annotations

import re
from dataclasses import dataclass

NAME_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
JSON_TYPES = {"string", "number", "integer", "boolean", "array", "object", "null"}
MIN_DESC = 20  # shorter tool descriptions give the model too little to choose with


@dataclass(frozen=True)
class Issue:
    tool: str
    path: str
    level: str  # "error" or "warning"
    message: str

    def __str__(self) -> str:
        return f"{self.level.upper():7} {self.tool}{self.path}: {self.message}"


def _schema_of(tool: dict):
    if "input_schema" in tool:
        return tool["input_schema"], "input_schema"
    if "parameters" in tool:
        return tool["parameters"], "parameters"
    return None, None


def _check_schema(tool: str, schema, path: str, out: list[Issue]) -> None:
    if not isinstance(schema, dict):
        out.append(Issue(tool, path, "error", "schema must be an object"))
        return
    typ = schema.get("type")
    types = typ if isinstance(typ, list) else [typ] if typ is not None else []
    for t in types:
        if t not in JSON_TYPES:
            out.append(Issue(tool, path, "error", f"unknown type {t!r}"))
    if typ is None and not any(k in schema for k in ("enum", "anyOf", "oneOf", "allOf", "$ref", "const")):
        out.append(Issue(tool, path, "warning", "no 'type' given"))
    if "enum" in schema:
        enum = schema["enum"]
        if not isinstance(enum, list) or not enum:
            out.append(Issue(tool, path, "error", "'enum' must be a non-empty list"))
        elif len({repr(v) for v in enum}) != len(enum):
            out.append(Issue(tool, path, "warning", "'enum' has duplicate values"))
    if "object" in types or "properties" in schema:
        props = schema.get("properties", {})
        if not isinstance(props, dict):
            out.append(Issue(tool, path, "error", "'properties' must be an object"))
            props = {}
        required = schema.get("required", [])
        if not isinstance(required, list):
            out.append(Issue(tool, path, "error", "'required' must be a list"))
            required = []
        for r in required:
            if r not in props:
                out.append(Issue(tool, path, "error", f"required field {r!r} is not in properties"))
        for name, sub in props.items():
            sub_path = f"{path}.{name}"
            if isinstance(sub, dict) and not sub.get("description") and "$ref" not in sub:
                out.append(Issue(tool, sub_path, "warning", "parameter has no description"))
            _check_schema(tool, sub, sub_path, out)
    if "array" in types:
        if "items" not in schema:
            out.append(Issue(tool, path, "warning", "array has no 'items' schema"))
        else:
            _check_schema(tool, schema["items"], path + "[]", out)


def lint_tool(tool: dict) -> list[Issue]:
    """Return every problem found in one tool definition."""
    out: list[Issue] = []
    name = tool.get("name") if isinstance(tool, dict) else None
    label = name if isinstance(name, str) and name else "<unnamed>"
    if not isinstance(tool, dict):
        return [Issue(label, "", "error", "tool must be an object")]
    if not isinstance(name, str) or not NAME_RE.match(name):
        out.append(Issue(label, ".name", "error", "name must match ^[a-zA-Z0-9_-]{1,64}$"))
    desc = tool.get("description")
    if not isinstance(desc, str) or not desc.strip():
        out.append(Issue(label, ".description", "error", "description is missing"))
    elif len(desc.strip()) < MIN_DESC:
        out.append(Issue(label, ".description", "warning", f"description is shorter than {MIN_DESC} characters"))
    schema, key = _schema_of(tool)
    if schema is None:
        out.append(Issue(label, "", "error", "no 'input_schema' (or 'parameters')"))
        return out
    if not isinstance(schema, dict) or schema.get("type") != "object":
        out.append(Issue(label, f".{key}", "error", "top-level schema must have type 'object'"))
    _check_schema(label, schema, f".{key}", out)
    return out


def lint_tools(tools: list[dict]) -> list[Issue]:
    """Lint a list of tools and also flag duplicate names."""
    out: list[Issue] = []
    seen: dict[str, int] = {}
    for tool in tools:
        out.extend(lint_tool(tool))
        name = tool.get("name") if isinstance(tool, dict) else None
        if isinstance(name, str):
            seen[name] = seen.get(name, 0) + 1
    for name, n in seen.items():
        if n > 1:
            out.append(Issue(name, "", "error", f"tool name used {n} times"))
    return out
