"""JSON utilities for HARA UI components."""
import json
from typing import Any, Tuple


def parse_json_output(output: Any, default_key: str = "items") -> dict:
    """Parse LLM output to dict, handling string or dict input."""
    if isinstance(output, str):
        try:
            return json.loads(output)
        except json.JSONDecodeError:
            return {default_key: []}
    return output if output else {default_key: []}


def import_json_file(uploaded_file) -> Tuple[Any, str]:
    """Parse uploaded JSON file and return (data, error_message)."""
    if uploaded_file is None:
        return None, ""
    try:
        content = uploaded_file.read().decode("utf-8")
        data = json.loads(content)
        return data, ""
    except json.JSONDecodeError as e:
        return None, f"Invalid JSON: {e}"
    except Exception as e:
        return None, f"Error reading file: {e}"


def normalize_list_data(data: Any, list_key: str) -> dict:
    """Normalize data to {list_key: [...]} format."""
    if isinstance(data, list):
        return {list_key: data}
    return data


def to_json(x) -> str:
    """Convert dict/list to JSON string, pass through if already string."""
    if isinstance(x, (dict, list)):
        return json.dumps(x)
    return x
