"""
HARA Tool - Hazard Analysis and Risk Assessment

Streamlit-based UI with database-only persistence.
"""

import json
from typing import Any

import pandas as pd
import streamlit as st

from src.sanatize import (
    sanatize_system,
    sanatize_hazards,
    sanatize_safety_rating,
    sanatize_physical_impacts,
    sanatize_failures,
    sanatize_safety_goals,
    sanatize_safety_requirements,
)
from src.editors import edit_string_list, debug_json, edit_records_table
from typing import Any
from src.state import get_step, set_step
from src.sanatize import sanatize_system, sanatize_hazards, sanatize_safety_rating, sanatize_physical_impacts, sanatize_failures

from src.aisuite_client import AiSuiteClient
from src.safety_rating import SafetyRatingDetermination, SafetyRatingFactory
from src.system_definition import SystemDefinition
from src.hazards import Hazards
from src.physical import PhysicalImpactIdentifier
from src.actuators import FailureModeGenerator
from src.safety_goals import SafetyGoals
from src.safety_requirements import SafetyRequirementsGenerator
from src.ui_data_service import get_data_service, UIDataService



 #Logging
from src.logging import log_event, compute_row_changes


DEFAULT_MODEL = "openai:gpt-5-mini"

def edit_string_list(label: str, values: list[str], key: str) -> list[str]:
    df = pd.DataFrame({label: values})
    edited = st.data_editor(
        df,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key=key,
    )

    out: list[str] = []
    for v in edited[label].tolist():
        s = str(v).strip()
        if s:
            out.append(s)

    return list(dict.fromkeys(out))  # dedup, keep order


def debug_json(obj: Any, label: str = "Raw JSON (debug)") -> None:
    with st.expander(label, expanded=False):
        st.json(obj)


# =============================================================================
# Helper Functions
# =============================================================================

def pretty_json(text: str) -> str:
    """Format JSON string with indentation."""
    try:
        obj = json.loads(text) if isinstance(text, str) else text
        return json.dumps(obj, indent=2)
    except Exception:
        return str(text) if text else ""


def as_dict(x, default=None) -> dict:
    """Convert value to dict, parsing JSON if needed."""
    if isinstance(x, dict):
        return x
    if isinstance(x, str) and x.strip():
        try:
            obj = json.loads(x)
            return obj if isinstance(obj, dict) else default
        except json.JSONDecodeError:
            return default
    return default or {}


def to_json(x) -> str:
    """Convert dict/list to JSON string, pass through if already string."""
    if isinstance(x, (dict, list)):
        return json.dumps(x)
    return x


def import_json_file(uploaded_file) -> tuple[Any, str]:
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


# =============================================================================
# Database Integration
# =============================================================================

@st.cache_resource
def get_db_service() -> UIDataService:
    """Get cached database service instance."""
    return get_data_service()


def show_db_status(db: UIDataService):
    """Display database connection status in sidebar."""
    with st.sidebar:
        st.subheader("Database")

        if db.is_connected():
            st.success("Connected", icon="✅")
        else:
            st.error("Disconnected", icon="❌")
            if st.button("Reconnect"):
                if db.reconnect():
                    st.success("Reconnected!")
                    st.rerun()
                else:
                    st.error("Failed to reconnect")

        st.divider()

        # Database actions
        col1, col2 = st.columns(2)
        with col1:
            if st.button("Export All", help="Export all data to JSON files"):
                success, err = db.export_all_to_files()
                if success:
                    st.success("Exported to outputs/")
                else:
                    st.error(f"Export failed: {err}")

        with col2:
            if st.button("Clear DB", help="Clear all data from database"):
                success, err = db.clear_all_data()
                if success:
                    st.warning("Database cleared")
                    st.rerun()
                else:
                    st.error(f"Clear failed: {err}")


# =============================================================================
# Render Functions
# =============================================================================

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
            st.dataframe(df, width="stretch", hide_index=True)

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
    st.dataframe(df[cols] if cols else df, width="stretch")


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
        width="stretch",
        hide_index=True,
        column_config=column_config,
    )


# =============================================================================
# Page Configuration
# =============================================================================

st.set_page_config(page_title="HARA", layout="wide")
st.title("HARA")

# Initialize database
db = get_db_service()
show_db_status(db)

# Check database connection
if not db.is_connected():
    st.error("Database not connected. Please start Redis and click Reconnect.")
    st.stop()

# Initialize session state for UI inputs only (not data storage)
for key in [
    "system_desc",
    "system_feedback", "hazards_feedback", "physical_feedback", "failures_feedback",
    "safety_goals_feedback", "safety_requirements_feedback",
]:
    st.session_state.setdefault(key, "")

st.session_state.setdefault("safety_domain", "auto")
st.session_state.setdefault("use_uml", False)

# Create tabs
tabs = st.tabs([
    "1: System & Persons",
    "2: Hazards",
    "3: Safety Rating",
    "4: Physical Impacts",
    "5: Failure Modes",
    "6: Safety Goals",
    "7: Safety Requirements",
    "8: Results",
])

client = AiSuiteClient()


# =============================================================================
# Tab 1: System & Persons
# =============================================================================

with tabs[0]:
    st.header("Step 1: System Definition & Persons at Risk")

    st.write(
        "**Describe your system in plain English or provide UML input.** "
        "The model will extract a structured system description and the persons at risk."
    )

    st.session_state.use_uml = st.toggle(
        "Use UML Input",
        value=st.session_state.use_uml,
        help="Enable this if your input is a UML diagram (XMI/JSON format)",
    )

    st.session_state.system_desc = st.text_area(
        "UML Input" if st.session_state.use_uml else "System Description",
        value=st.session_state.system_desc
        or "We develop a cargo drone transporting up to 5 kg with max speed 3 m/s...",
        height=180,
    )

    if st.button("Run Step 1 (Generate System + Persons)"):
        desc = st.session_state.system_desc.strip()
        if not desc:
            st.warning("Please enter a system description first.")
        else:
            with st.spinner("Generating system description..."):
                sd = SystemDefinition(client)
                raw = sd.generate(desc, uml=st.session_state.use_uml, model=DEFAULT_MODEL)

            if isinstance(raw, str):
                try:
                    sys_dict = json.loads(raw)
                except Exception:
                    st.error("Model returned invalid JSON.")
                    sys_dict = {}
            else:
                sys_dict = raw

            system = sanatize_system(sys_dict)
            success, err = db.save_system(system)
            if success:
                st.success("System and persons extracted and saved!")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    # Improvement step
    st.subheader("Improve System Definition")
    st.session_state.system_feedback = st.text_area(
        "Feedback for improvement (optional)",
        value=st.session_state.system_feedback,
        height=120,
        placeholder="E.g. Add missing components, clarify environment, expand people list...",
    )

    if st.button("Improve System"):
        system = sanatize_system(db.get_system_or_default())
        previous = json.dumps(system) if system.get("name") else ""
        feedback = st.session_state.system_feedback.strip()
        if not previous:
            st.warning("Generate the system first before improving.")
        elif not feedback:
            st.warning("Enter feedback or leave section unused to skip.")
        else:
            with st.spinner("Improving system description..."):
                sd = SystemDefinition(client)
                improved_raw = sd.improve(previous_output=previous, feedback=feedback, model=DEFAULT_MODEL)

            if isinstance(improved_raw, str):
                try:
                    improved_dict = json.loads(improved_raw)
                except Exception:
                    st.error("Improvement step returned invalid JSON; keeping previous version.")
                    improved_dict = None
            else:
                improved_dict = improved_raw

            if improved_dict:
                system = sanatize_system(improved_dict)
                success, err = db.save_system(system)
                if success:
                    st.success("System improved and saved!")
                    st.rerun()
                else:
                    st.error(f"Failed to save: {err}")

    st.subheader("Intermediate Result")
    system = sanatize_system(db.get_system_or_default())

    with st.form("system_edit_form", border=True):
        c1, c2 = st.columns(2)
        with c1:
            system["components"] = edit_string_list("Components", system.get("components", []), key="sys_components")
            system["actuators"] = edit_string_list("Actuators", system.get("actuators", []), key="sys_actuators")
        with c2:
            system["environment"] = edit_string_list("Environment", system.get("environment", []), key="sys_environment")
            system["people"] = edit_string_list("People at Risk", system.get("people", []), key="sys_people")

        submitted = st.form_submit_button("Save edits")
        if submitted:
            system = sanatize_system(system)
            success, err = db.save_system(system)
            if success:
                st.success("Saved.")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    debug_json(system)

    # Import from JSON file
    st.divider()
    st.subheader("Import from JSON")
    with st.form("import_system_form", clear_on_submit=True):
        uploaded_system = st.file_uploader(
            "Upload System JSON file",
            type=["json"],
            key="import_system",
            help="Import a system definition from a JSON file",
        )
        if st.form_submit_button("Import System"):
            if uploaded_system is None:
                st.warning("Please select a file first.")
            else:
                data, err = import_json_file(uploaded_system)
                if err:
                    st.error(err)
                elif data:
                    system = sanatize_system(data)
                    success, save_err = db.save_system(system)
                    if success:
                        st.success("System imported successfully!")
                        st.rerun()
                    else:
                        st.error(f"Failed to save: {save_err}")


# =============================================================================
# Tab 2: Hazards
# =============================================================================
if "session_id" not in st.session_state:
    st.session_state["session_id"] = "tempSessionId"
project_id = "0"
TOOL_VERSION ="Alpha "

with tabs[1]:
    st.header("Step 2: Hazard Identification")
    st.write("Uses System + Persons from Step 1")

    if st.button("Run Step 2 (Generate Hazards)"):
        system_data = sanatize_system(db.get_system_or_default())
        system_obj  = get_step("system_json", default={}, sanitize=sanatize_system)
        persons_obj = get_step("persons_json", default={}, sanitize=lambda x: x if isinstance(x, dict) else {})
        hazards_obj = get_step("hazards_json", default=[], sanitize=sanatize_hazards)

        if not system_data or not system_data.get("name"):
            st.warning("Please complete Step 1 first.")
        else:
            persons_data = {"persons_at_risk": system_data.get("people", [])}
            with st.spinner("Generating hazards..."):
                hz = Hazards(to_json(system_data), to_json(persons_data))
                out = hz.generate()

            hazards = sanatize_hazards(out)
            log_event(
                event_type="run_step",
                project_id=project_id,
                session_id=st.session_state.session_id,
                step="hazards",
                tool_version=TOOL_VERSION,
                payload={
                    "system": system_obj,
                    "persons": persons_obj,
                    "hazards_out": hazards,
                    "source": "generate",
                },
            )
            success, err, _ = db.save_hazards(hazards)
            if success:
                st.success("Hazards generated and saved!")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    # Improvement step
    st.subheader("Improve Hazards")
    st.session_state.hazards_feedback = st.text_area(
        "Feedback for hazards (optional)",
        value=st.session_state.get("hazards_feedback", ""),
        height=120,
        placeholder="E.g. Add missing hazard category, clarify descriptions, remove duplicates...",
    )

    if st.button("Improve Hazards"):
        prev = sanatize_hazards(db.get_hazards_or_default())
        fb = (st.session_state.get("hazards_feedback") or "").strip()
        if not prev:
            st.warning("Generate hazards first before improving.")
        elif not fb:
            st.warning("Enter feedback or leave section unused to skip.")
        else:
            system_data = sanatize_system(db.get_system_or_default())
            persons_data = {"persons_at_risk": system_data.get("people", [])}

            with st.spinner("Improving hazards..."):
                hz = Hazards(to_json(system_data), to_json(persons_data))
                hz.output = json.dumps({"hazard_list": prev})
                improved = hz.improve(user_feedback=fb)

            hazards = sanatize_hazards(improved)
            success, err, _ = db.save_hazards(hazards)
            log_event(
                event_type="improve",
                project_id=project_id,
                session_id=st.session_state.session_id,
                step="hazards",
                tool_version=TOOL_VERSION,
                payload={
                    "system": system_obj,
                    "persons": persons_obj,
                    "hazards_before": prev,
                    "user_feedback": fb,
                    "hazards_after": hazards,
                    "source": "improve",
                },
            )
            if success:
                st.success("Hazards improved and saved!")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    # ---------- INTERMEDIATE RESULTS ----------
    st.subheader("Intermediate Results")

    hazards_obj = sanatize_hazards(db.get_hazards_or_default())

    if not hazards_obj:
        st.info("No hazards yet.")
    else:
        # create view table
        view = []
        for r in hazards_obj:
            view.append({
                "hazard_id": r.get("hazard_id", ""),
                "description": r.get("description", ""),
                "hazard_category": r.get("hazard_category", ""),
                "person_affected": r.get("person_affected", ""),
            })

        updated = st.data_editor(
            view,
            use_container_width=True,
            hide_index=True,
            num_rows="fixed",
            column_config={
                "hazard_id": st.column_config.TextColumn("ID", width="small", disabled=True),
                "description": st.column_config.TextColumn("Description", width="large"),
                "hazard_category": st.column_config.TextColumn("Category", width="medium"),
                "person_affected": st.column_config.TextColumn("Person affected", width="medium"),
            },
            key="hazards_editor_v2",  # new key prevents stale layout
        )
        view_before = view
        if st.button("Save edits", key="hazards_save_v2"):
            # write back editable fields by index (hazards list is stable)
            for i in range(len(hazards_obj)):
                hazards_obj[i]["description"] = (updated[i].get("description") or "").strip()
                hazards_obj[i]["hazard_category"] = (updated[i].get("hazard_category") or "").strip()
                hazards_obj[i]["person_affected"] = (updated[i].get("person_affected") or "").strip()

    with st.form("hazards_edit_form", border=True):
        updated = edit_records_table(
            "Hazards",
            hazards_obj,
            columns=["hazard_id", "description", "hazard_category", "person_affected"],
            key="hazards_editor",
            column_config=col_config,
        )
        changes = compute_row_changes(view_before, updated, id_field="hazard_id")
        if changes:
            log_event(
                event_type="edit_table",
                project_id=project_id,
                session_id=st.session_state.session_id,
                step="hazards",
                tool_version=TOOL_VERSION,
                payload={
                    "changes": changes,
                    "hazards_after": get_step("hazards_json", default=[], sanitize=sanatize_hazards),
                },
            )
        submitted = st.form_submit_button("Save edits")
        if submitted:
            hazards = sanatize_hazards(updated)
            success, err, _ = db.save_hazards(hazards)
            if success:
                st.success("Saved.")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    debug_json(hazards_obj, label="Raw Hazards JSON (debug)")

    # Import from JSON file
    st.divider()
    st.subheader("Import from JSON")
    with st.form("import_hazards_form", clear_on_submit=True):
        uploaded_hazards = st.file_uploader(
            "Upload Hazards JSON file",
            type=["json"],
            key="import_hazards",
            help="Import hazards from a JSON file (expects 'hazard_list' array or direct array)",
        )
        if st.form_submit_button("Import Hazards"):
            if uploaded_hazards is None:
                st.warning("Please select a file first.")
            else:
                data, err = import_json_file(uploaded_hazards)
                if err:
                    st.error(err)
                elif data:
                    hazards = sanatize_hazards(data)
                    success, save_err, _ = db.save_hazards(hazards)
                    if success:
                        st.success(f"Imported {len(hazards)} hazards!")
                        st.rerun()
                    else:
                        st.error(f"Failed to save: {save_err}")


# =============================================================================
# Tab 3: Safety Rating
# =============================================================================

with tabs[2]:
    st.header("Step 3: Safety Rating Determination")
    st.write("Determines safety ratings based on the appropriate industry standard for your system.")

    domain_options = {
        "auto": "Auto-detect (recommended)",
        "automotive": "Automotive (ISO 26262 - ASIL)",
        "industrial": "Industrial (IEC 61508 - SIL)",
        "aerospace": "Aerospace (DO-178C - DAL)",
        "machinery": "Machinery (ISO 13849 - PL)",
        "medical": "Medical Devices (IEC 62304)",
        "military": "Military/Defense (MIL-STD-882E)",
    }

    st.session_state.safety_domain = st.selectbox(
        "Select Domain",
        options=list(domain_options.keys()),
        format_func=lambda x: domain_options[x],
        index=list(domain_options.keys()).index(st.session_state.safety_domain),
        help="Choose the industry domain for safety rating, or let the system auto-detect based on your system description.",
    )

    system_obj = sanatize_system(db.get_system_or_default())
    hazards_obj = sanatize_hazards(db.get_hazards_or_default())

    if st.button("Run Step 3 (Generate Safety Rating)"):
        if not system_obj or not system_obj.get("name"):
            st.warning("Please complete Step 1 (System) first.")
        elif not hazards_obj:
            st.warning("Please complete Step 2 (Hazards) first.")
        else:
            domain = None if st.session_state.safety_domain == "auto" else st.session_state.safety_domain
            with st.spinner("Determining safety ratings..."):
                sr = SafetyRatingDetermination(
                    system_description=to_json(system_obj),
                    hazards=to_json({"hazard_list": hazards_obj}),
                    model=DEFAULT_MODEL,
                    domain=domain,
                )
                out = sr.generate()

                domain_info = sr.get_domain_info()
                if st.session_state.safety_domain == "auto":
                    st.info(
                        f"Detected domain: **{domain_info['domain']}** ({domain_info['standard_name']})\n\n"
                        f"Reasoning: {domain_info['reasoning']}"
                    )

            rating_data = sanatize_safety_rating(out)
            success, err, _ = db.save_assessments(rating_data)
            if success:
                st.success(f"Safety ratings generated using {domain_info['standard_name']}!")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    # Intermediate Results
    st.subheader("Intermediate Results")

    assessments = db.load_assessments()[0] or []
    rating_meta = db.load_safety_rating_meta()

    if not assessments:
        st.info("No safety rating data yet. Run Step 3 to generate.")
    else:
        standard_code = rating_meta.get("standard_code", "SIL")
        rating_field = rating_meta.get("rating_field", "sil")

        def get_severity_key(item):
            rating = item.get("rating", "")
            try:
                domain = SafetyRatingFactory._STANDARD_CODE_TO_DOMAIN.get(standard_code.upper())
                if domain:
                    strategy = SafetyRatingFactory.get_strategy(domain)
                    return -strategy.get_level_index(rating)
            except Exception:
                pass
            return 0

        assessments_sorted = sorted(assessments, key=get_severity_key)

        col_config = {
            "hazard_description": st.column_config.TextColumn("Hazard", width="large"),
            "rating": st.column_config.TextColumn(standard_code, width="small"),
            "reasoning": st.column_config.TextColumn("Reasoning", width="medium"),
        }

        base_cols = ["hazard_description"]
        if assessments_sorted:
            param_cols = [
                k for k in assessments_sorted[0].keys()
                if k not in ["hazard_description", "hazard_id", "rating", "reasoning"]
            ]
            base_cols.extend(param_cols)
        base_cols.extend(["rating", "reasoning"])

        with st.form("safety_rating_edit_form", border=True):
            updated = edit_records_table(
                f"Safety Rating ({standard_code})",
                assessments_sorted,
                columns=base_cols,
                key="safety_rating_editor",
                column_config=col_config,
            )
            submitted = st.form_submit_button("Save edits")
            if submitted:
                rating_data = {
                    **rating_meta,
                    "assessments": updated,
                }
                success, err, _ = db.save_assessments(rating_data)
                if success:
                    st.success("Saved.")
                    st.rerun()
                else:
                    st.error(f"Failed to save: {err}")

    debug_json({"meta": rating_meta, "assessments": assessments}, label="Raw Safety Rating JSON (debug)")

    # Import from JSON file
    st.divider()
    st.subheader("Import from JSON")
    with st.form("import_rating_form", clear_on_submit=True):
        uploaded_rating = st.file_uploader(
            "Upload Safety Rating JSON file",
            type=["json"],
            key="import_rating",
            help="Import safety ratings from a JSON file",
        )
        if st.form_submit_button("Import Safety Rating"):
            if uploaded_rating is None:
                st.warning("Please select a file first.")
            else:
                data, err = import_json_file(uploaded_rating)
                if err:
                    st.error(err)
                elif data:
                    rating_data = sanatize_safety_rating(data)
                    success, save_err, _ = db.save_assessments(rating_data)
                    if success:
                        st.success(f"Imported {len(rating_data.get('assessments', []))} safety ratings!")
                        st.rerun()
                    else:
                        st.error(f"Failed to save: {save_err}")


# =============================================================================
# Tab 4: Physical Impacts
# =============================================================================

with tabs[3]:
    st.header("Step 4: Physical Impacts")
    st.write("Maps each hazard to the physical value causing the harm.")

    system_obj = sanatize_system(db.get_system_or_default())
    hazards_obj = sanatize_hazards(db.get_hazards_or_default())

    if st.button("Run Step 4 (Generate Physical Impacts)"):
        if not system_obj or not system_obj.get("name"):
            st.warning("Please complete Step 1 (System) first.")
        elif not hazards_obj:
            st.warning("Please complete Step 2 (Hazards) first.")
        else:
            persons_obj = {"persons_at_risk": system_obj.get("people", [])}
            with st.spinner("Generating physical impacts..."):
                pm = PhysicalImpactIdentifier(
                    system_description=to_json(system_obj),
                    persons=to_json(persons_obj),
                    hazards=to_json({"hazard_list": hazards_obj}),
                )
                out = pm.generate()

            phys = sanatize_physical_impacts(out)
            success, err, _ = db.save_physical_impacts(phys)
            if success:
                st.success("Physical impacts generated and saved!")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    # Improve Step
    st.subheader("Improve Physical Impacts")
    st.session_state.physical_feedback = st.text_area(
        "Feedback for physical impacts (optional)",
        value=st.session_state.get("physical_feedback", ""),
        height=120,
        placeholder="E.g. Correct physical_value, adjust impact_class, add missing hazards...",
    )

    if st.button("Improve Physical Impacts"):
        prev = sanatize_physical_impacts(db.get_physical_or_default())
        fb = (st.session_state.get("physical_feedback") or "").strip()

        if not prev:
            st.warning("Generate physical impacts first before improving.")
        elif not fb:
            st.warning("Enter feedback or leave section unused to skip.")
        else:
            system_obj = sanatize_system(db.get_system_or_default())
            hazards_obj = sanatize_hazards(db.get_hazards_or_default())
            persons_obj = {"persons_at_risk": system_obj.get("people", [])}

            with st.spinner("Improving physical impacts..."):
                pm = PhysicalImpactIdentifier(
                    system_description=to_json(system_obj),
                    persons=to_json(persons_obj),
                    hazards=to_json({"hazard_list": hazards_obj}),
                )
                pm.output = json.dumps({"physical_hazards": prev}, indent=2)
                improved = pm.improve(user_feedback=fb)

            phys = sanatize_physical_impacts(improved)
            success, err, _ = db.save_physical_impacts(phys)
            if success:
                st.success("Physical impacts improved and saved!")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    # Intermediate Results
    st.subheader("Intermediate Results")

    physical_obj = sanatize_physical_impacts(db.get_physical_or_default())

    if not physical_obj:
        st.info("No physical impacts yet. Run Step 4 to generate.")
    else:
        view = []
        for i, r in enumerate(physical_obj):
            row_id = (r.get("hazard_id") or "").strip() or f"row_{i}"

            hazard = (r.get("hazard") or "").strip()

            view.append({
                "_row_id": row_id,
                "hazard": hazard[:80] + ("..." if len(hazard) > 80 else ""),
                "harm_description": harm[:80] + ("..." if len(harm) > 80 else ""),
                "physical_value": (r.get("physical_value") or "").strip(),
                "impact_class": (r.get("impact_class") or "").strip(),
            })

        updated = st.data_editor(
            view,
            width="stretch",
            hide_index=True,
            num_rows="fixed",
            # HIDE the internal id column from the UI
            column_order=["hazard", "physical_value", "impact_class"],
            column_config={
                "hazard": st.column_config.TextColumn("Hazard", width="large", disabled=True),
                "physical_value": st.column_config.TextColumn("Physical value", width="large"),
                "impact_class": st.column_config.TextColumn("Impact class", width="small"),
            },
            key="physical_editor_v3",
        )

        if st.button("Save edits", key="physical_save_v3"):
            upd_by_id = {row["_row_id"]: row for row in updated}

            for i, r in enumerate(physical_obj):
                row_id = (r.get("hazard_id") or "").strip() or f"row_{i}"
                u = upd_by_id.get(row_id)
                if not u:
                    continue
                r["physical_value"] = (u.get("physical_value") or "").strip()
                r["impact_class"] = (u.get("impact_class") or "").strip()

            phys = sanatize_physical_impacts(physical_obj)
            success, err, _ = db.save_physical_impacts(phys)
            if success:
                st.success("Saved.")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

        with st.expander("Show full text (read-only)"):
            for i, r in enumerate(physical_obj):
                st.markdown(f"**{i} - Hazard**")
                st.write(r.get("hazard", ""))
                st.markdown("**Harm**")
                st.write(r.get("harm_description", ""))
                st.markdown("---")

        debug_json(physical_obj, label="Raw Physical Impacts JSON (debug)")

    # Import from JSON file
    st.divider()
    st.subheader("Import from JSON")
    with st.form("import_physical_form", clear_on_submit=True):
        uploaded_physical = st.file_uploader(
            "Upload Physical Impacts JSON file",
            type=["json"],
            key="import_physical",
            help="Import physical impacts from a JSON file (expects 'physical_hazards' array or direct array)",
        )
        if st.form_submit_button("Import Physical Impacts"):
            if uploaded_physical is None:
                st.warning("Please select a file first.")
            else:
                data, err = import_json_file(uploaded_physical)
                if err:
                    st.error(err)
                elif data:
                    phys = sanatize_physical_impacts(data)
                    success, save_err, _ = db.save_physical_impacts(phys)
                    if success:
                        st.success(f"Imported {len(phys)} physical impacts!")
                        st.rerun()
                    else:
                        st.error(f"Failed to save: {save_err}")


# =============================================================================
# Tab 5: Failure Modes
# =============================================================================

with tabs[4]:
    st.header("Step 5: Actuator Failure Modes")
    st.write("Uses System, Persons, Hazards and Physical Impacts.")

    system_obj = sanatize_system(db.get_system_or_default())
    hazards_obj = sanatize_hazards(db.get_hazards_or_default())
    physical_obj = sanatize_physical_impacts(db.get_physical_or_default())

    if st.button("Run Step 5 (Generate Failure Modes)"):
        if not system_obj or not system_obj.get("name"):
            st.warning("Please complete Step 1 (System) first.")
        elif not hazards_obj:
            st.warning("Please complete Step 2 (Hazards) first.")
        elif not physical_obj:
            st.warning("Please complete Step 4 (Physical Impacts) first.")
        else:
            persons_obj = {"persons_at_risk": system_obj.get("people", [])}
            with st.spinner("Generating failure modes..."):
                fm = FailureModeGenerator(
                    model=DEFAULT_MODEL,
                    system_description=to_json(system_obj),
                    persons=to_json(persons_obj),
                    hazards=to_json({"hazard_list": hazards_obj}),
                    physical_hazards=to_json({"physical_hazards": physical_obj}),
                )
                out = fm.generate(5)

            failures = sanatize_failures(out)
            success, err, _ = db.save_failures(failures)
            if success:
                st.success("Failure modes generated and saved!")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    # Improve Step
    st.subheader("Improve Failure Modes")
    st.session_state.failures_feedback = st.text_area(
        "Feedback for failure modes (optional)",
        value=st.session_state.get("failures_feedback", ""),
        height=120,
        placeholder="E.g. Remove irrelevant modes, add missing actuators, fix failure_mode labels...",
    )

    if st.button("Improve Failure Modes"):
        prev = sanatize_failures(db.get_failures_or_default())
        fb = (st.session_state.get("failures_feedback") or "").strip()

        if not prev:
            st.warning("Generate failure modes first before improving.")
        elif not fb:
            st.warning("Enter feedback or leave section unused to skip.")
        else:
            system_obj = sanatize_system(db.get_system_or_default())
            hazards_obj = sanatize_hazards(db.get_hazards_or_default())
            physical_obj = sanatize_physical_impacts(db.get_physical_or_default())
            persons_obj = {"persons_at_risk": system_obj.get("people", [])}

            with st.spinner("Improving failure modes..."):
                fm = FailureModeGenerator(
                    model=DEFAULT_MODEL,
                    system_description=to_json(system_obj),
                    persons=to_json(persons_obj),
                    hazards=to_json({"hazard_list": hazards_obj}),
                    physical_hazards=to_json({"physical_hazards": physical_obj}),
                )
                fm.output = json.dumps({"failure": prev}, indent=2)
                improved = fm.improve(user_feedback=fb)

            failures = sanatize_failures(improved)
            success, err, _ = db.save_failures(failures)
            if success:
                st.success("Failure modes improved and saved!")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    # Intermediate Results
    st.subheader("Intermediate Results")
    failures_obj = sanatize_failures(db.get_failures_or_default())

    if not failures_obj:
        st.info("No failure modes yet.")
    else:
        view = []
        for r in failures_obj:
            hz = (r.get("hazard_description") or "").strip()
            view.append({
                "actuator": r.get("actuator", ""),
                "failure_mode": r.get("failure_mode", ""),
                "failure_description": r.get("failure_description", ""),
                "hazard_description": hz[:120] + ("..." if len(hz) > 120 else ""),
                "hazard_category": r.get("hazard_category", ""),
                "person_affected": r.get("person_affected", ""),
            })

        updated = st.data_editor(
            view,
            width="stretch",
            hide_index=True,
            num_rows="fixed",
            column_config={
                "actuator": st.column_config.TextColumn("Actuator", width="medium"),
                "failure_mode": st.column_config.TextColumn("Failure mode", width="small"),
                "failure_description": st.column_config.TextColumn("Failure description", width="large"),
                "hazard_description": st.column_config.TextColumn("Hazard", width="large", disabled=True),
                "hazard_category": st.column_config.TextColumn("Category", width="small", disabled=True),
                "person_affected": st.column_config.TextColumn("Person", width="small", disabled=True),
            },
            key="failures_editor",
        )

        if st.button("Save edits", key="failures_save"):
            for i in range(len(failures_obj)):
                failures_obj[i]["actuator"] = (updated[i].get("actuator") or "").strip()
                failures_obj[i]["failure_mode"] = (updated[i].get("failure_mode") or "").strip()
                failures_obj[i]["failure_description"] = (updated[i].get("failure_description") or "").strip()

            failures = sanatize_failures(failures_obj)
            success, err, _ = db.save_failures(failures)
            if success:
                st.success("Saved.")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

        with st.expander("Show full hazard text (read-only)"):
            for i, r in enumerate(failures_obj):
                st.markdown(f"**{i} - Hazard**")
                st.write(r.get("hazard_description", ""))
                st.markdown("---")

    debug_json(failures_obj, label="Raw Failure Modes JSON (debug)")

    # Import from JSON file
    st.divider()
    st.subheader("Import from JSON")
    with st.form("import_failures_form", clear_on_submit=True):
        uploaded_failures = st.file_uploader(
            "Upload Failure Modes JSON file",
            type=["json"],
            key="import_failures",
            help="Import failure modes from a JSON file (expects 'failures' array or direct array)",
        )
        if st.form_submit_button("Import Failure Modes"):
            if uploaded_failures is None:
                st.warning("Please select a file first.")
            else:
                data, err = import_json_file(uploaded_failures)
                if err:
                    st.error(err)
                elif data:
                    failures = sanatize_failures(data)
                    success, save_err, _ = db.save_failures(failures)
                    if success:
                        st.success(f"Imported {len(failures)} failure modes!")
                        st.rerun()
                    else:
                        st.error(f"Failed to save: {save_err}")


# =============================================================================
# Tab 6: Safety Goals
# =============================================================================

with tabs[5]:
    st.header("Step 6: Safety Goals")
    st.write("Determines safety goals using hazards.")

    if st.button("Run Step 6 (Generate Safety Goals)"):
        hazards_data = sanatize_hazards(db.get_hazards_or_default())
        system_data = sanatize_system(db.get_system_or_default())

        if not hazards_data:
            st.warning("Please complete previous steps first.")
        else:
            with st.spinner("Generating safety goals..."):
                fm = SafetyGoals(
                    system_description=to_json(system_data),
                    hazards_json=to_json({"hazard_list": hazards_data}),
                )
                out = fm.generate()

            # Parse the output
            if isinstance(out, str):
                try:
                    goals_data = json.loads(out)
                except json.JSONDecodeError:
                    goals_data = {"safety_goals": [], "raw": out}
            else:
                goals_data = out

            success, err, _ = db.save_goals(goals_data)
            if success:
                st.success("Safety goals generated and saved!")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    # Improvement step
    st.subheader("Improve Safety Goals")
    st.session_state.safety_goals_feedback = st.text_area(
        "Feedback for safety goals (optional)",
        value=st.session_state.safety_goals_feedback,
        height=120,
        placeholder="E.g. Remove irrelevant goals, add missing goals...",
    )

    if st.button("Improve Safety Goals"):
        prev_data = db.get_goals_or_default()
        prev = json.dumps(prev_data) if prev_data else ""
        fb = (st.session_state.safety_goals_feedback or "").strip()
        if not prev or prev == "{}":
            st.warning("Generate safety goals first before improving.")
        elif not fb:
            st.warning("Enter feedback or leave section unused to skip.")
        else:
            system_data = sanatize_system(db.get_system_or_default())
            hazards_data = sanatize_hazards(db.get_hazards_or_default())

            with st.spinner("Improving safety goals..."):
                fm = SafetyGoals(
                    system_description=to_json(system_data),
                    hazards_json=to_json({"hazard_list": hazards_data}),
                )
                fm.output = prev
                improved = fm.improve(user_feedback=fb)

            if isinstance(improved, str):
                try:
                    goals_data = json.loads(improved)
                except json.JSONDecodeError:
                    goals_data = {"safety_goals": [], "raw": improved}
            else:
                goals_data = improved

            success, err, _ = db.save_goals(goals_data)
            if success:
                st.success("Safety goals improved and saved!")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    st.subheader("Intermediate Results")

    goals_data = db.get_goals_or_default()
    goals_obj = sanatize_safety_goals(goals_data)

    if not goals_obj:
        st.info("No safety goals yet. Run Step 6 to generate.")
    else:
        col_config = {
            "goal_id": st.column_config.TextColumn("ID", width="small", disabled=True),
            "goal_description": st.column_config.TextColumn("Goal Description", width="large"),
            "hazard_description": st.column_config.TextColumn("Hazard", width="medium"),
            "hazard_category": st.column_config.TextColumn("Category", width="small"),
            "person_affected": st.column_config.TextColumn("Person Affected", width="small"),
        }

        with st.form("safety_goals_edit_form", border=True):
            updated = edit_records_table(
                "Safety Goals",
                goals_obj,
                columns=["goal_id", "goal_description", "hazard_description", "hazard_category", "person_affected"],
                key="safety_goals_editor",
                column_config=col_config,
            )
            submitted = st.form_submit_button("Save edits")
            if submitted:
                # Convert back to the original format for storage
                goals_list = []
                for row in updated:
                    goals_list.append({
                        "hazard": {
                            "description": row.get("hazard_description", ""),
                            "hazard_category": row.get("hazard_category", ""),
                            "person_affected": [p.strip() for p in row.get("person_affected", "").split(",") if p.strip()],
                            "importance_score": 0.0,
                        },
                        "goal_description": row.get("goal_description", ""),
                    })
                goals_to_save = {"safety_goals": goals_list}
                success, err, _ = db.save_goals(goals_to_save)
                if success:
                    st.success("Saved.")
                    st.rerun()
                else:
                    st.error(f"Failed to save: {err}")

        debug_json(goals_obj, label="Raw Safety Goals JSON (debug)")

    # Import from JSON file
    st.divider()
    st.subheader("Import from JSON")
    with st.form("import_goals_form", clear_on_submit=True):
        uploaded_goals = st.file_uploader(
            "Upload Safety Goals JSON file",
            type=["json"],
            key="import_goals",
            help="Import safety goals from a JSON file",
        )
        if st.form_submit_button("Import Safety Goals"):
            if uploaded_goals is None:
                st.warning("Please select a file first.")
            else:
                data, err = import_json_file(uploaded_goals)
                if err:
                    st.error(err)
                elif data:
                    success, save_err, _ = db.save_goals(data)
                    if success:
                        st.success("Safety goals imported successfully!")
                        st.rerun()
                    else:
                        st.error(f"Failed to save: {save_err}")


# =============================================================================
# Tab 7: Safety Requirements
# =============================================================================

with tabs[6]:
    st.header("Step 7: Safety Requirements")
    st.write("Uses System, actuator failure modes and safety goals.")

    if st.button("Run Step 7 (Generate safety requirements)"):
        system_data = sanatize_system(db.get_system_or_default())
        goals_data = db.get_goals_or_default()
        failures_data = sanatize_failures(db.get_failures_or_default())

        if not failures_data:
            st.warning("Please complete previous steps first.")
        else:
            with st.spinner("Generating safety requirements..."):
                fm = SafetyRequirementsGenerator(
                    model=DEFAULT_MODEL,
                    system_description=to_json(system_data),
                    safety_goals=to_json(goals_data),
                    actuator_failures=to_json({"failures": failures_data}),
                )
                out = fm.generate()

            if isinstance(out, str):
                try:
                    reqs_data = json.loads(out)
                except json.JSONDecodeError:
                    reqs_data = {"safety_requirements": [], "raw": out}
            else:
                reqs_data = out

            success, err, _ = db.save_requirements(reqs_data)
            if success:
                st.success("Safety requirements generated and saved!")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    # Improvement step
    st.subheader("Improve Safety Requirements")
    st.session_state.safety_requirements_feedback = st.text_area(
        "Feedback for safety requirements (optional)",
        value=st.session_state.safety_requirements_feedback,
        height=120,
        placeholder="E.g. Remove irrelevant requirements, change requirements...",
    )

    if st.button("Improve Safety Requirements"):
        prev_data = db.get_requirements_or_default()
        prev = json.dumps(prev_data) if prev_data else ""
        fb = (st.session_state.safety_requirements_feedback or "").strip()
        if not prev or prev == "{}":
            st.warning("Generate safety requirements first before improving.")
        elif not fb:
            st.warning("Enter feedback or leave section unused to skip.")
        else:
            system_data = sanatize_system(db.get_system_or_default())
            goals_data = db.get_goals_or_default()
            failures_data = sanatize_failures(db.get_failures_or_default())

            with st.spinner("Improving safety requirements..."):
                fm = SafetyRequirementsGenerator(
                    model=DEFAULT_MODEL,
                    system_description=to_json(system_data),
                    safety_goals=to_json(goals_data),
                    actuator_failures=to_json({"failures": failures_data}),
                )
                fm.output = prev
                improved = fm.improve(user_feedback=fb)

            if isinstance(improved, str):
                try:
                    reqs_data = json.loads(improved)
                except json.JSONDecodeError:
                    reqs_data = {"safety_requirements": [], "raw": improved}
            else:
                reqs_data = improved

            success, err, _ = db.save_requirements(reqs_data)
            if success:
                st.success("Safety requirements improved and saved!")
                st.rerun()
            else:
                st.error(f"Failed to save: {err}")

    st.subheader("Intermediate Results")

    reqs_data = db.get_requirements_or_default()
    reqs_obj = sanatize_safety_requirements(reqs_data)

    if not reqs_obj:
        st.info("No safety requirements yet. Run Step 7 to generate.")
    else:
        col_config = {
            "requirement_id": st.column_config.TextColumn("ID", width="small", disabled=True),
            "description": st.column_config.TextColumn("Description", width="large"),
            "safety_goal": st.column_config.TextColumn("Safety Goals", width="medium"),
            "allocation": st.column_config.TextColumn("Allocation", width="medium"),
        }

        with st.form("safety_requirements_edit_form", border=True):
            updated = edit_records_table(
                "Safety Requirements",
                reqs_obj,
                columns=["requirement_id", "description", "safety_goal", "allocation"],
                key="safety_requirements_editor",
                column_config=col_config,
            )
            submitted = st.form_submit_button("Save edits")
            if submitted:
                # Convert back to the original format for storage
                reqs_list = []
                for row in updated:
                    # Parse safety_goal back to list (separated by semicolon)
                    sg_str = row.get("safety_goal", "")
                    safety_goals = [g.strip() for g in sg_str.split(";") if g.strip()]

                    # Parse allocation back to list (separated by comma)
                    alloc_str = row.get("allocation", "")
                    allocations = [a.strip() for a in alloc_str.split(",") if a.strip()]

                    reqs_list.append({
                        "description": row.get("description", ""),
                        "safety_goal": safety_goals,
                        "allocation": allocations,
                    })
                reqs_to_save = {"safety_requirements": reqs_list}
                success, err, _ = db.save_requirements(reqs_to_save)
                if success:
                    st.success("Saved.")
                    st.rerun()
                else:
                    st.error(f"Failed to save: {err}")

        debug_json(reqs_obj, label="Raw Safety Requirements JSON (debug)")

    # Import from JSON file
    st.divider()
    st.subheader("Import from JSON")
    with st.form("import_reqs_form", clear_on_submit=True):
        uploaded_reqs = st.file_uploader(
            "Upload Safety Requirements JSON file",
            type=["json"],
            key="import_reqs",
            help="Import safety requirements from a JSON file",
        )
        if st.form_submit_button("Import Safety Requirements"):
            if uploaded_reqs is None:
                st.warning("Please select a file first.")
            else:
                data, err = import_json_file(uploaded_reqs)
                if err:
                    st.error(err)
                elif data:
                    success, save_err, _ = db.save_requirements(data)
                    if success:
                        st.success("Safety requirements imported successfully!")
                        st.rerun()
                    else:
                        st.error(f"Failed to save: {save_err}")


# =============================================================================
# Tab 8: Results
# =============================================================================

with tabs[7]:
    st.header("Results")

    # Load all data from database
    syst = sanatize_system(db.get_system_or_default())
    haz = sanatize_hazards(db.get_hazards_or_default())
    phys = sanatize_physical_impacts(db.get_physical_or_default())
    failures = sanatize_failures(db.get_failures_or_default())
    goals = sanatize_safety_goals(db.get_goals_or_default())
    reqs = sanatize_safety_requirements(db.get_requirements_or_default())

    # Safety rating with metadata (load from database)
    assessments = db.load_assessments()[0] or []
    rating_meta = db.load_safety_rating_meta()
    rating = {**rating_meta, "assessments": assessments}

    render_system_results(syst)
    render_hazard_table(haz)
    render_safety_rating_table(rating)

    # Physical Impacts table
    st.subheader("Physical Impacts")
    if phys:
        df_phys = pd.json_normalize(phys)
        st.dataframe(df_phys, width="stretch", hide_index=True)
    else:
        st.info("No physical impacts available.")

    # Failure Modes table
    st.subheader("Failure Modes")
    if failures:
        df_fail = pd.json_normalize(failures)
        st.dataframe(df_fail, width="stretch", hide_index=True)
    else:
        st.info("No failure modes available.")

    # Safety Goals table
    st.subheader("Safety Goals")
    if goals:
        df_goals = pd.DataFrame(goals)
        st.dataframe(df_goals, width="stretch", hide_index=True)
    else:
        st.info("No safety goals available.")

    # Safety Requirements table
    st.subheader("Safety Requirements")
    if reqs:
        df_reqs = pd.DataFrame(reqs)
        st.dataframe(df_reqs, width="stretch", hide_index=True)
    else:
        st.info("No safety requirements available.")
