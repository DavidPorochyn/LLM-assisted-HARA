import json
import streamlit as st
from typing import Any, Callable

def _parse_json_maybe(x: Any) -> Any:
    if isinstance(x, str) and x.strip():
        try:
            return json.loads(x)
        except json.JSONDecodeError:
            return None
    return x

def get_step(key: str, default: Any, sanitize: Callable[[Any], Any]) -> Any:
    raw = st.session_state.get(key, None)
    raw = _parse_json_maybe(raw)
    if raw is None:
        raw = default
    return sanitize(raw)

def set_step(key: str, obj: Any) -> None:
    st.session_state[key] = obj
