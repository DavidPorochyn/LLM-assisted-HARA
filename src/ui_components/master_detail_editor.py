"""Master-detail editor component for HARA UI.

Provides a UI pattern with:
- A summary table (master view) with selectable rows
- A detail form (detail view) for editing selected rows
- Add/Delete/Save buttons for row management
"""
import json
import pandas as pd
import streamlit as st
from dataclasses import dataclass
from typing import Callable


@dataclass
class EditField:
    """Configuration for an editable field in the detail view."""
    key: str
    label: str = ""
    field_type: str = "input"  # "input", "area", or "readonly"
    height: int | None = None

    def __post_init__(self):
        if not self.label:
            self.label = self.key.replace("_", " ").title()


def render_master_detail_editor(
    title: str,
    state_key: str,
    data_list: list[dict],
    id_field: str,
    display_columns: list[str],
    edit_fields: list[EditField],
    on_save: Callable[[list[dict]], None] | None = None,
) -> list[dict]:
    """
    Render a master-detail editor with a summary table and detail form.

    Args:
        title: Section title
        state_key: Key for tracking selection state
        data_list: List of data records to edit
        id_field: Field used as identifier in display
        display_columns: Columns to show in summary table
        edit_fields: List of EditField configurations for detail view
        on_save: Callback function when data is saved

    Returns:
        Updated data list
    """
    st.subheader(title)

    # Ensure data_list is a list
    if not isinstance(data_list, list):
        if isinstance(data_list, dict):
            for v in data_list.values():
                if isinstance(v, list):
                    data_list = v
                    break
        if not isinstance(data_list, list):
            data_list = []

    # Header with Add button
    col_header, col_add = st.columns([4, 1])
    with col_header:
        if not data_list:
            st.info("No data found. Generate data first or add a new row.")
        else:
            st.write("Select a row to edit details below:")

    with col_add:
        if st.button("Add New Row", key=f"add_btn_{state_key}"):
            new_item = {field.key: "" for field in edit_fields}
            if id_field in new_item:
                new_item[id_field] = "New Item"
            data_list.append(new_item)
            if on_save:
                on_save(data_list)
            st.rerun()

    if not data_list:
        return data_list

    # MASTER VIEW: Summary Table
    df = pd.DataFrame(data_list)
    display_df = df.copy()

    # Convert all display columns to string for safe display
    for col in display_columns:
        if col in display_df.columns:
            display_df[col] = display_df[col].apply(
                lambda x: str(x) if x is not None else ""
            )

    safe_cols = [c for c in display_columns if c in display_df.columns]

    selection = st.dataframe(
        display_df[safe_cols] if safe_cols else display_df,
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key=f"table_{state_key}",
    )

    # DETAIL VIEW: Edit Form
    selected_indices = selection.selection.rows if selection.selection else []

    if selected_indices:
        index = selected_indices[0]
        selected_item = data_list[index]

        st.divider()
        st.markdown("### Editing:")

        with st.form(key=f"edit_form_{state_key}"):
            updated_item = selected_item.copy()

            for field in edit_fields:
                key = field.key
                label = field.label
                ftype = field.field_type
                height = field.height

                # Handle nested objects (dicts/lists) by converting to JSON string
                raw_val = updated_item.get(key, "")
                if isinstance(raw_val, (dict, list)):
                    curr_val = json.dumps(raw_val, indent=2)
                else:
                    curr_val = str(raw_val) if raw_val is not None else ""

                if ftype == "readonly":
                    if height:
                        st.text_area(label, value=curr_val, height=height, disabled=True)
                    else:
                        st.text_input(label, value=curr_val, disabled=True)

                elif ftype == "area":
                    new_val = st.text_area(
                        label,
                        value=curr_val,
                        height=height or 100,
                        key=f"field_{state_key}_{key}",
                    )
                    # Try to parse back to JSON if it was an object
                    if isinstance(raw_val, (dict, list)):
                        try:
                            updated_item[key] = json.loads(new_val)
                        except json.JSONDecodeError:
                            updated_item[key] = new_val
                    else:
                        updated_item[key] = new_val

                else:  # input
                    updated_item[key] = st.text_input(
                        label,
                        value=curr_val,
                        key=f"field_{state_key}_{key}",
                    )

            col_save, col_del = st.columns([1, 1])
            with col_save:
                if st.form_submit_button("Save Changes", type="primary"):
                    data_list[index] = updated_item
                    if on_save:
                        on_save(data_list)
                    st.success("Saved!")
                    st.rerun()
            with col_del:
                if st.form_submit_button("Delete Row", type="secondary"):
                    data_list.pop(index)
                    if on_save:
                        on_save(data_list)
                    st.warning("Row deleted.")
                    st.rerun()

    return data_list
