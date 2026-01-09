import pandas as pd
import streamlit as st
from typing import Any

def edit_string_list(label: str, values: list[str], key: str) -> list[str]:
    df = pd.DataFrame({label: values})
    edited = st.data_editor(
        df,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key=key,
    )
    # clean
    out = []
    for v in edited[label].tolist():
        s = str(v).strip()
        if s:
            out.append(s)
    # optional: de-dup while keeping order
    dedup = list(dict.fromkeys(out))
    return dedup

def edit_records_table(
    title: str,
    records: list[dict],
    columns: list[str],
    key: str,
    column_config: dict | None = None,
) -> list[dict]:
    df = pd.DataFrame(records)
    for c in columns:
        if c not in df.columns:
            df[c] = ""
    df = df[columns]  # keep table focused
    edited = st.data_editor(
        df,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key=key,
        column_config=column_config or {},
    )


    edited = edited.fillna("")
    keep = []
    for _, r in edited.iterrows():
        row = {c: (str(r[c]).strip() if r[c] is not None else "") for c in columns}
        if any(v for v in row.values()):
            keep.append(row)
    return keep

def debug_json(obj: Any, label="Raw JSON (debug)") -> None:
    with st.expander(label, expanded=False):
        st.json(obj)
