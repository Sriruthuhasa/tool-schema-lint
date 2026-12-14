# tool-schema-lint

Catch broken LLM tool definitions **before** an agent sees them.

When a tool schema is wrong (a `required` field that does not exist, a type like `"str"`,
an array with no `items`, a vague one-word description), the model guesses, calls the tool
badly, and the agent loop wastes turns. `tool-schema-lint` checks tool / function
definitions (Anthropic `input_schema` or OpenAI `parameters` style) and prints clear errors
and warnings. No dependencies, Python 3.9+.

## What it checks

| Level | Rule |
|---|---|
| error | tool name must match `^[a-zA-Z0-9_-]{1,64}$` |
| error | description missing |
| error | no `input_schema` / `parameters`, or top-level type is not `object` |
| error | `required` lists a field that is not in `properties` |
| error | unknown JSON Schema type (e.g. `"str"`, `"int"`) |
| error | empty `enum`; tool name used more than once |
| warning | description shorter than 20 characters |
| warning | parameter has no description |
| warning | array without `items`; duplicate `enum` values; no `type` |

Nested objects and array `items` are checked too.

## Use it

```bash
python -m tool_schema_lint examples/tools.json          # exit 1 if any error
python -m tool_schema_lint examples/tools.json --strict # warnings fail too (good for CI)
```

```
ERROR   get weather.name: name must match ^[a-zA-Z0-9_-]{1,64}$
WARNING get weather.description: description is shorter than 20 characters
ERROR   get weather.input_schema: required field 'country' is not in properties
ERROR   get weather.input_schema.city: unknown type 'str'
WARNING get weather.input_schema.days: array has no 'items' schema
2 tools, 3 errors, 4 warnings
```

From Python:

```python
from tool_schema_lint import lint_tools

for issue in lint_tools(my_tools):
    print(issue)
```

## Tests

```bash
pip install pytest
python -m pytest -q
```

## License

MIT
