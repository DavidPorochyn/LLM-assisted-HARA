import streamlit as st
from typing import Any, Callable

from src.sanatize import _parse_json_maybe


def get_step(key: str, default: Any, sanitize: Callable[[Any], Any]) -> Any:
    raw = st.session_state.get(key, None)
    raw = _parse_json_maybe(raw)
    if raw is None:
        raw = default
    return sanitize(raw)


def set_step(key: str, obj: Any) -> None:
    st.session_state[key] = obj
