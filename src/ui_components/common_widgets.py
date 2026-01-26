"""Common reusable widgets for HARA UI components."""
import streamlit as st
from typing import Callable, Any

from .json_utils import import_json_file, normalize_list_data


def show_save_result(success: bool, err: str, success_msg: str = "Saved!"):
    """Display save result and rerun on success."""
    if success:
        st.success(success_msg)
        st.rerun()
    else:
        st.error(f"Failed to save: {err}")


def prerequisite_check(conditions: list[tuple[bool, str]]) -> bool:
    """Check prerequisites and show warnings. Returns True if all pass."""
    for condition, message in conditions:
        if not condition:
            st.warning(message)
            return False
    return True


def feedback_textarea(key: str, placeholder: str = "", label: str = "Feedback for improvement (optional)") -> str:
    """Render feedback textarea with session state."""
    st.session_state.setdefault(key, "")
    return st.text_area(
        label,
        value=st.session_state.get(key, ""),
        height=120,
        placeholder=placeholder,
        key=key,
    )


def import_json_section(
    form_key: str,
    uploader_key: str,
    save_func: Callable,
    list_key: str | None = None,
    help_text: str = "Import from a JSON file",
):
    """Render the import JSON section with form."""
    st.divider()
    st.subheader("Import from JSON")
    with st.form(form_key, clear_on_submit=True):
        uploaded = st.file_uploader(
            "Upload JSON file",
            type=["json"],
            key=uploader_key,
            help=help_text,
        )
        if st.form_submit_button("Import"):
            if uploaded is None:
                st.warning("Please select a file first.")
            else:
                data, err = import_json_file(uploaded)
                if err:
                    st.error(err)
                elif data:
                    if list_key:
                        data = normalize_list_data(data, list_key)
                    result = save_func(data)
                    success = result[0] if isinstance(result, tuple) else result
                    save_err = result[1] if isinstance(result, tuple) and len(result) > 1 else ""
                    show_save_result(success, save_err, "Imported successfully!")
