"""Results tab component for HARA UI."""
import pandas as pd
import streamlit as st

from src.sanatize import (
    sanatize_system,
    sanatize_hazards,
    sanatize_physical_impacts,
    sanatize_failures,
    sanatize_safety_goals,
    sanatize_safety_requirements,
)


def render_system_results(syst: dict) -> None:
    """Render system definition results."""
    st.subheader("System")
    with st.expander("System Description", expanded=True):
        st.markdown(f"**System Name:** {syst.get('name', 'N/A')}")
        st.write(syst.get("description", "No description available."))

    def show_list(title: str, items: list[str]):
        with st.expander(title):
            if not items:
                st.write("Nothing here.")
                return
            df = pd.DataFrame({title: items})
            st.dataframe(df, use_container_width=True, hide_index=True)

    show_list("Components", syst.get("components", []))
    show_list("Actuators", syst.get("actuators", []))
    show_list("Environment", syst.get("environment", []))
    show_list("People at Risk", syst.get("people", []))


def render_hazard_table(hazards: list) -> None:
    """Render hazards table."""
    st.subheader("Hazards")

    if not hazards:
        st.info("No hazards available.")
        return

    df = pd.json_normalize(hazards)
    preferred = ["hazard_id", "description", "hazard_category", "person_affected"]
    cols = [c for c in preferred if c in df.columns]
    st.dataframe(df[cols] if cols else df, use_container_width=True)


def render_safety_rating_table(rating_data: dict) -> None:
    """Render safety rating table for any domain standard."""
    standard = rating_data.get("standard", "Unknown")
    standard_code = rating_data.get("standard_code", "")
    domain = rating_data.get("domain", "")
    rating_field = rating_data.get("rating_field", "sil")
    items = rating_data.get("assessments", [])

    st.subheader(f"Safety Rating: {standard}")
    if domain:
        st.caption(f"Domain: {domain}")

    if not items:
        st.info("No safety rating data available.")
        return

    df = pd.json_normalize(items)

    column_config = {
        "hazard_description": st.column_config.TextColumn("Hazard Description", width="large"),
        "reasoning": st.column_config.TextColumn("Rationale", width="medium"),
    }

    if rating_field in df.columns:
        column_config[rating_field] = st.column_config.TextColumn(
            standard_code or rating_field.upper(), width="small"
        )

    priority_cols = ["hazard_description"]
    param_cols = [c for c in df.columns if c not in ["hazard_description", rating_field, "reasoning"]]
    priority_cols.extend(param_cols)
    if rating_field in df.columns:
        priority_cols.append(rating_field)
    if "reasoning" in df.columns:
        priority_cols.append("reasoning")

    cols = [c for c in priority_cols if c in df.columns]

    st.dataframe(
        df[cols] if cols else df,
        use_container_width=True,
        hide_index=True,
        column_config=column_config,
    )


def render_results_tab(db):
    """Render the complete results tab."""
    st.header("Results")

    # Load all data from database
    syst = sanatize_system(db.view_get_system_or_default())
    haz = sanatize_hazards(db.view_get_hazards_or_default())
    phys = sanatize_physical_impacts(db.view_get_physical_or_default())
    failures = sanatize_failures(db.view_get_failures_or_default())
    goals = sanatize_safety_goals(db.view_get_goals_or_default())
    reqs = sanatize_safety_requirements(db.view_get_requirements_or_default())

    # Safety rating with metadata (load from database)
    assessments = db.view_load_assessments()[0] or []
    rating_meta = db.view_load_safety_rating_meta()
    rating = {**rating_meta, "assessments": assessments}

    render_system_results(syst)
    render_hazard_table(haz)
    render_safety_rating_table(rating)

    # Physical Impacts table
    st.subheader("Physical Impacts")
    if phys:
        df_phys = pd.json_normalize(phys)
        st.dataframe(df_phys, use_container_width=True, hide_index=True)
    else:
        st.info("No physical impacts available.")

    # Failure Modes table
    st.subheader("Failure Modes")
    if failures:
        df_fail = pd.json_normalize(failures)
        st.dataframe(df_fail, use_container_width=True, hide_index=True)
    else:
        st.info("No failure modes available.")

    # Safety Goals table
    st.subheader("Safety Goals")
    if goals:
        df_goals = pd.DataFrame(goals)
        st.dataframe(df_goals, use_container_width=True, hide_index=True)
    else:
        st.info("No safety goals available.")

    # Safety Requirements table
    st.subheader("Safety Requirements")
    if reqs:
        df_reqs = pd.DataFrame(reqs)
        st.dataframe(df_reqs, use_container_width=True, hide_index=True)
    else:
        st.info("No safety requirements available.")
