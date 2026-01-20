import json
import os

import pandas as pd
import streamlit as st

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
from src.main import save_output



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


def pretty_json(text: str) -> str:
    try:
        obj = json.loads(text)
        return json.dumps(obj, indent=2)
    except Exception:
        return text

  #helper to test ui faster
def load_json_fallback(session_key: str, file_path: str, default="{}"):
    v = st.session_state.get(session_key)

    if isinstance(v, (dict, list)):
        return v

    if isinstance(v, str) and v.strip():
        try:
            return json.loads(v)
        except json.JSONDecodeError:
            pass

    if os.path.exists(file_path):
        try:
            with open(file_path, "r") as f:
                return json.load(f)
        except json.JSONDecodeError:
            pass

    return json.loads(default)



#helper method to encure that things dont break as soon there is a broken json (makes json to dict)
def make_dict(data: object) -> dict:
    if isinstance(data, str):
        try:
            return json.loads(data)
        except json.JSONDecodeError:
            return {}
    if isinstance(data, dict):
        return data
    return {}



def as_dict(x, default = None) -> dict:
    if isinstance(x, dict):
        return x
    if (isinstance( x, str)) and x.strip():
        try:
            obj = json.loads(x)
            return obj if isinstance(obj, dict) else default
        except json.JSONDecodeError:
            return default
    return  default

def as_list(x, keys=("items", "hazards", "hazard_list"), default=None) -> list:

    if default is None:
        default = []
    if isinstance(x, str) and x.strip():
        try:
            x = json.loads(x)
        except json.JSONDecodeError:
            return default
    if isinstance(x, list):
        return x
    if isinstance(x, dict):
        for k in keys:
            v = x.get(k)
            if isinstance(v, list):
                return v
        return default
    return default


def render_system_results(syst_raw) -> None:
    syst = as_dict(syst_raw)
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

def render_hazard_table(haz_raw) -> None:
    hazards = as_list(haz_raw, keys=("hazards", "hazard_list", "items"))

    st.subheader("Hazards")

    if not hazards:
        st.info("No hazards available.")
        return

    df = pd.json_normalize(hazards)

    # reduzierte Spalten, falls vorhanden
    preferred = ["hazard_id", "id", "description", "hazard_category", "person_at_risk"]
    cols = [c for c in preferred if c in df.columns]
    st.dataframe(df[cols] if cols else df, width="stretch")



st.set_page_config(
    page_title="HARA",
    layout="wide",
)

st.title("HARA")



tabs= st.tabs([
    "1: System & Persons",
    "2: Hazards",
    "3: Safety Rating",
    "4: Physical Impacts",
    "5: Failure Modes",
    "6: Safety Goals",
    "7: Safety Requirements",
    "8: Results"])

client =AiSuiteClient()


for key in ["system_desc", "system_json", "persons_json",
            "hazards_json", "safety_rating_json", "physical_json", "failures_json",
            "system_feedback", "hazards_feedback", "physical_feedback", "failures_feedback",
            "safety_goals_json", "safety_goals_feedback",
            "safety_requirements_json", "safety_requirements_feedback"]:
    st.session_state.setdefault(key, "")

st.session_state.setdefault("safety_domain", "auto")
st.session_state.setdefault("use_uml", False)



with tabs[0]:
    st.header("Step 1: System Definition & Persons at Risk")

    st.write(
        "**Describe your system in plain English or provide UML input.** "
        "The model will extract a structured system description and the persons at risk."
    )

    st.session_state.use_uml = st.toggle(
        "Use UML Input",
        value=st.session_state.use_uml,
        help="Enable this if your input is a UML diagram (XMI/JSON format)"
    )

    st.session_state.system_desc = st.text_area(
        "UML Input" if st.session_state.use_uml else "System Description",
        value=st.session_state.system_desc
        or "We develop a cargo drone transporting up to 5 kg with max speed 3 m/s...",
        height=180,
    )

    col1, col2 = st.columns(2)

    # ---------- RUN ----------
    with col1:
        if st.button("Run Step 1 (Generate System + Persons)"):
            desc = (st.session_state.system_desc or "").strip()
            if not desc:
                st.warning("Please enter a system description first.")
            else:
                with st.spinner("Generating system description..."):
                    sd = SystemDefinition(client)
                    raw = sd.generate(desc, uml=st.session_state.use_uml, model=DEFAULT_MODEL)

                # raw -> dict
                if isinstance(raw, str):
                    try:
                        sys_dict = json.loads(raw)
                    except Exception:
                        st.error("Model returned invalid JSON.")
                        sys_dict = {}
                elif isinstance(raw, dict):
                    sys_dict = raw
                else:
                    sys_dict = {}

                system = sanatize_system(sys_dict)
                set_step("system_json", system)
                set_step("persons_json", {"persons_at_risk": system.get("people", [])})

                st.success("System and persons extracted!")
                st.rerun()

    # ---------- SAVE / LOAD ----------
    with col2:
        c_save, c_load = st.columns(2)

        with c_save:
            if st.button("Save Step 1 Output"):
                system_obj = get_step("system_json", default={}, sanitize=sanatize_system)
                persons_obj = get_step("persons_json", default={}, sanitize=lambda x: x if isinstance(x, dict) else {})

                if system_obj and any(system_obj.values()):
                    save_output("step1_system", json.dumps(system_obj, indent=2, ensure_ascii=False))
                else:
                    st.warning("Nothing to save for system yet.")

                if persons_obj and persons_obj.get("persons_at_risk") is not None:
                    save_output("step2_persons", json.dumps(persons_obj, indent=2, ensure_ascii=False))

                st.success("Saved.")

        with c_load:
            if st.button("Load from saved", key="load_step1"):
                try:
                    if os.path.exists("outputs/step1_system.json"):
                        with open("outputs/step1_system.json", "r", encoding="utf-8") as f:
                            data = json.load(f)
                            set_step("system_json", sanatize_system(data))

                    if os.path.exists("outputs/step2_persons.json"):
                        with open("outputs/step2_persons.json", "r", encoding="utf-8") as f:
                            data = json.load(f)
                            set_step("persons_json", data if isinstance(data, dict) else {})
                    st.success("Loaded from saved files.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Could not load saved files: {e}")

    # ---------- IMPROVE ----------
    st.subheader("Improve System Definition")
    st.session_state.system_feedback = st.text_area(
        "Feedback for improvement (optional)",
        value=st.session_state.system_feedback,
        height=120,
        placeholder="E.g. Add missing components, clarify environment, expand people list..."
    )

    col_improve_a, col_improve_b = st.columns([1, 1])

    with col_improve_a:
        if st.button("Improve System"):
            previous_obj = get_step("system_json", default={}, sanitize=sanatize_system)
            feedback = (st.session_state.system_feedback or "").strip()

            if not previous_obj or not previous_obj.get("name"):
                st.warning("Generate the system first before improving.")
            elif not feedback:
                st.warning("Enter feedback or leave section unused to skip.")
            else:
                with st.spinner("Improving system description..."):
                    sd = SystemDefinition(client)
                    improved_raw = sd.improve(
                        previous_output=json.dumps(previous_obj, ensure_ascii=False),
                        feedback=feedback,
                        model=DEFAULT_MODEL
                    )

                # improved_raw -> dict
                if isinstance(improved_raw, str):
                    try:
                        improved_dict = json.loads(improved_raw)
                    except Exception:
                        st.error("Improvement returned invalid JSON; keeping previous version.")
                        improved_dict = None
                elif isinstance(improved_raw, dict):
                    improved_dict = improved_raw
                else:
                    improved_dict = None

                if improved_dict:
                    system = sanatize_system(improved_dict)
                    set_step("system_json", system)
                    set_step("persons_json", {"persons_at_risk": system.get("people", [])})
                    st.success("System improved.")
                    st.rerun()

    # ---------- INTERMEDIATE RESULT (EDITABLE) ----------
    st.subheader("Intermediate Result")

    system = get_step("system_json", default={}, sanitize=sanatize_system)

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
            set_step("system_json", system)
            set_step("persons_json", {"persons_at_risk": system.get("people", [])})
            st.success("Saved.")
            st.rerun()

#-------------------------------------

if "session_id" not in st.session_state:
    st.session_state["session_id"] = "tempSessionId"
project_id = "0"
TOOL_VERSION ="Alpha "

with tabs[1]:
    st.header("Step 2: Hazard Identification")
    st.write("Uses System + Persons from Step 1")

    system_obj  = get_step("system_json", default={}, sanitize=sanatize_system)
    persons_obj = get_step("persons_json", default={}, sanitize=lambda x: x if isinstance(x, dict) else {})
    hazards_obj = get_step("hazards_json", default=[], sanitize=sanatize_hazards)

    col1, col2 = st.columns(2)

    # ---------- RUN ----------
    with col1:
        if st.button("Run Step 2 (Generate Hazards)"):
            if not system_obj or not system_obj.get("name"):
                st.warning("Please complete Step 1 first.")
            else:
                with st.spinner("Generating hazards..."):
                    hz = Hazards(
                        json.dumps(system_obj, ensure_ascii=False),
                        json.dumps(persons_obj, ensure_ascii=False),
                    )
                    out = hz.generate()

                hazards = sanatize_hazards(out)
                set_step("hazards_json", hazards)
                #Logging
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


                st.success("Hazards generated!")
                st.rerun()

    # ---------- SAVE / LOAD ----------
    with col2:
        c_save, c_load = st.columns(2)

        with c_save:
            if st.button("Save Hazards Output"):
                hazards_obj = get_step("hazards_json", default=[], sanitize=sanatize_hazards)
                if hazards_obj:
                    save_output("step3_hazards", json.dumps({"hazard_list": hazards_obj}, indent=2, ensure_ascii=False))
                    st.success("Saved.")
                else:
                    st.warning("Nothing to save yet.")

        with c_load:
            if st.button("Load from saved", key="load_hazards"):
                if os.path.exists("outputs/step3_hazards.json"):
                    with open("outputs/step3_hazards.json", "r", encoding="utf-8") as f:
                        data = json.load(f)
                        hazards = sanatize_hazards(data)
                        set_step("hazards_json", hazards)
                    st.success("Loaded from saved file.")
                    st.rerun()
                else:
                    st.warning("No saved hazards file found.")

    # ---------- IMPROVE ----------
    st.subheader("Improve Hazards")
    st.session_state.hazards_feedback = st.text_area(
        "Feedback for hazards (optional)",
        value=st.session_state.get("hazards_feedback", ""),
        height=120,
        placeholder="E.g. Add missing hazard category, clarify descriptions, remove duplicates..."
    )

    if st.button("Improve Hazards"):
        prev = get_step("hazards_json", default=[], sanitize=sanatize_hazards)
        fb = (st.session_state.get("hazards_feedback") or "").strip()

        if not prev:
            st.warning("Generate hazards first before improving.")
        elif not fb:
            st.warning("Enter feedback or leave section unused to skip.")
        else:
            with st.spinner("Improving hazards..."):
                hz = Hazards(
                    json.dumps(system_obj, ensure_ascii=False),
                    json.dumps(persons_obj, ensure_ascii=False),
                )
                # give previous output to the module in a stable format
                hz.output = json.dumps({"hazard_list": prev}, indent=2, ensure_ascii=False)
                improved = hz.improve(user_feedback=fb)

            hazards = sanatize_hazards(improved)
            set_step("hazards_json", hazards)

            # logging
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

            st.success("Hazards improved.")
            st.rerun()

    # ---------- INTERMEDIATE RESULTS ----------
    st.subheader("Intermediate Results")

    hazards_obj = get_step("hazards_json", default=[], sanitize=sanatize_hazards)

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

            set_step("hazards_json", sanatize_hazards(hazards_obj))

            #logging changes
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

            st.success("Saved.")
            st.rerun()

    debug_json(hazards_obj, label="Raw Hazards JSON (debug)")

#-----------------------------------------------------------------

with tabs[2]:
    st.header("Step 3: Safety Rating Determination")
    st.write("Determines safety ratings based on the appropriate industry standard for your system.")

    # Domain selection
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
        help="Choose the industry domain for safety rating, or let the system auto-detect based on your system description."
    )

    system_obj = get_step("system_json", default={}, sanitize=sanatize_system)
    hazards_obj = get_step("hazards_json", default=[], sanitize=sanatize_hazards)

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Run Step 3 (Generate Safety Rating)"):
            if not system_obj or not system_obj.get("name"):
                st.warning("Please complete Step 1 (System) first.")
            elif not hazards_obj:
                st.warning("Please complete Step 2 (Hazards) first.")
            else:
                domain = None if st.session_state.safety_domain == "auto" else st.session_state.safety_domain
                with st.spinner("Determining safety ratings..."):
                    sr = SafetyRatingDetermination(
                        system_description=json.dumps(system_obj),
                        hazards=json.dumps({"hazard_list": hazards_obj}),
                        model=DEFAULT_MODEL,
                        domain=domain
                    )
                    out = sr.generate()

                    # Show domain detection info
                    domain_info = sr.get_domain_info()
                    if st.session_state.safety_domain == "auto":
                        st.info(f"Detected domain: **{domain_info['domain']}** ({domain_info['standard_name']})\n\n"
                               f"Reasoning: {domain_info['reasoning']}")

                rating_data = sanatize_safety_rating(out)
                set_step("safety_rating_json", rating_data)
                st.success(f"Safety ratings generated using {domain_info['standard_name']}!")
                st.rerun()

    with col2:
        c_save, c_load = st.columns(2)
        with c_save:
            if st.button("Save Safety Rating Output"):
                rating_obj = get_step("safety_rating_json", default={}, sanitize=sanatize_safety_rating)
                if rating_obj and rating_obj.get("assessments"):
                    save_output("step3_safety_rating", json.dumps(rating_obj, indent=2))
                    st.success("Saved.")
                else:
                    st.warning("Nothing to save yet.")
        with c_load:
            if st.button("Load from saved", key="load_safety_rating"):
                if os.path.exists("outputs/step3_safety_rating.json"):
                    with open("outputs/step3_safety_rating.json", "r") as f:
                        data = json.load(f)
                        rating = sanatize_safety_rating(data)
                        set_step("safety_rating_json", rating)
                    st.success("Loaded from saved file.")
                    st.rerun()

    # ---------- Intermediate Results (UI) ----------
    st.subheader("Intermediate Results")

    rating_obj = get_step("safety_rating_json", default={}, sanitize=sanatize_safety_rating)
    assessments = rating_obj.get("assessments", [])

    if not assessments:
        st.info("No safety rating data yet. Run Step 3 to generate.")
    else:
        standard_code = rating_obj.get("standard_code", "SIL")

        # simple view (editable rating + reasoning, rest read-only-ish by convention)
        view = []
        for a in assessments:
            view.append({
                "hazard_id": a.get("hazard_id", ""),
                "hazard_description": a.get("hazard_description", ""),
                "failure_condition": a.get("failure_condition", ""),
                "rating": a.get("rating", ""),
                "reasoning": a.get("reasoning", ""),
            })

        edited = st.data_editor(
            view,
            use_container_width=True,
            hide_index=True,
            num_rows="fixed",
            column_config={
                "hazard_id": st.column_config.TextColumn("Hazard ID", width="small"),
                "hazard_description": st.column_config.TextColumn("Hazard", width="large"),
                "failure_condition": st.column_config.TextColumn("Failure condition", width="small"),
                "rating": st.column_config.TextColumn(standard_code, width="small"),
                "reasoning": st.column_config.TextColumn("Reasoning", width="large"),
            },
            key="safety_rating_editor_v2",
        )

        if st.button("Save edits", key="safety_rating_save_v2"):
            for i in range(len(assessments)):
                assessments[i]["rating"] = (edited[i].get("rating") or "").strip()
                assessments[i]["reasoning"] = (edited[i].get("reasoning") or "").strip()

            rating_obj["assessments"] = assessments
            set_step("safety_rating_json", rating_obj)
            st.success("Saved.")
            st.rerun()

    debug_json(rating_obj, label="Raw Safety Rating JSON (debug)")


#-----------------------------------------------------------------

def render_safety_rating_table(rating_raw) -> None:
    data = as_dict(rating_raw, {})

    standard = data.get("standard", "Unknown")
    standard_code = data.get("standard_code", "")
    domain = data.get("domain", "")
    assessment_key = data.get("assessment_key", "sil_assessment")
    rating_field = data.get("rating_field", "sil")

    # prefer sanitized "assessments", else fall back
    items = data.get("assessments") or data.get(assessment_key, [])

    # --- NORMALIZE items to a list[dict] ---
    if isinstance(items, dict):
        # case: {"0": {...}, "1": {...}} OR {0: {...}, 1: {...}}
        # sort by key if possible
        try:
            items = [items[k] for k in sorted(items, key=lambda x: int(x))]
        except Exception:
            items = list(items.values())

    if not isinstance(items, list):
        items = []

    st.subheader(f"Safety Rating: {standard}")
    if domain:
        st.caption(f"Domain: {domain}")

    if not items:
        st.info("No safety rating data available.")
        return

    df = pd.json_normalize(items)

    # rating can be stored as "rating" (sanitized) or under rating_field (raw)
    rating_col = "rating" if "rating" in df.columns else rating_field

    column_config = {
        "hazard_description": st.column_config.TextColumn("Hazard Description", width="large"),
        "reasoning": st.column_config.TextColumn("Rationale", width="medium"),
    }
    if rating_col in df.columns:
        column_config[rating_col] = st.column_config.TextColumn(
            standard_code or rating_col.upper(),
            width="small"
        )

    # sensible column order
    priority_cols = ["hazard_id", "hazard_description", "failure_condition", rating_col, "reasoning"]
    cols = [c for c in priority_cols if c in df.columns]
    if not cols:
        cols = list(df.columns)

    st.dataframe(
        df[cols],
        use_container_width=True,
        hide_index=True,
        column_config=column_config
    )


#-----------------------------------------------------------------
with tabs[3]:
    st.header("Step 4: Physical Impacts")
    st.write("Maps each hazard to the physical value causing the harm.")

    system_obj  = get_step("system_json",  default={}, sanitize=sanatize_system)
    persons_obj = get_step("persons_json", default={}, sanitize=lambda x: x if isinstance(x, dict) else {})
    hazards_obj = get_step("hazards_json", default=[], sanitize=sanatize_hazards)

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Run Step 4 (Generate Physical Impacts)"):
            if not system_obj or not system_obj.get("name"):
                st.warning("Please complete Step 1 (System) first.")
            elif not hazards_obj:
                st.warning("Please complete Step 2 (Hazards) first.")
            else:
                with st.spinner("Generating physical impacts..."):
                    pm = PhysicalImpactIdentifier(
                        system_description=json.dumps(system_obj),
                        persons=json.dumps(persons_obj),
                        hazards=json.dumps({"hazard_list": hazards_obj}),
                    )
                    out = pm.generate()

                phys = sanatize_physical_impacts(out)

                set_step("physical_json", phys)
                st.success("Physical impacts generated!")
                st.rerun()

    with col2:
        c_save, c_load = st.columns(2)
        with c_save:
            if st.button("Save Physical Impacts Output"):
                phys_obj = get_step("physical_json", default=[], sanitize=sanatize_physical_impacts)
                if phys_obj:
                    save_output("step4_physical_impacts", json.dumps(phys_obj, indent=2))
                    st.success("Saved.")
                else:
                    st.warning("Nothing to save yet.")
        with c_load:
            if st.button("Load from saved", key="load_physical"):
                if os.path.exists("outputs/step4_physical_impacts.json"):
                    with open("outputs/step4_physical_impacts.json", "r") as f:
                        data = json.load(f)
                        phys = sanatize_physical_impacts(data)
                        set_step("physical_json", phys)
                    st.success("Loaded from saved file.")
                    st.rerun()

    # -------- Improve Step --------
    st.subheader("Improve Physical Impacts")
    st.session_state.physical_feedback = st.text_area(
        "Feedback for physical impacts (optional)",
        value=st.session_state.get("physical_feedback", ""),
        height=120,
        placeholder="E.g. Correct physical_value, adjust impact_class, add missing hazards..."
    )

    if st.button("Improve Physical Impacts"):
        prev = get_step("physical_json", default=[], sanitize=sanatize_physical_impacts)
        fb = (st.session_state.get("physical_feedback") or "").strip()

        if not prev:
            st.warning("Generate physical impacts first before improving.")
        elif not fb:
            st.warning("Enter feedback or leave section unused to skip.")
        else:
            with st.spinner("Improving physical impacts..."):
                pm = PhysicalImpactIdentifier(
                    system_description=json.dumps(system_obj),
                    persons=json.dumps(persons_obj),
                    hazards=json.dumps({"hazard_list": hazards_obj}),
                )
                pm.output = json.dumps({"physical_hazards": prev}, indent=2)
                improved = pm.improve(user_feedback=fb)

            phys = sanatize_physical_impacts(improved)

            set_step("physical_json", phys)
            st.success("Physical impacts improved.")
            st.rerun()

    # -------- Intermediate Results --------
    st.subheader("Intermediate Results")

    physical_obj = get_step("physical_json", default=[], sanitize=sanatize_physical_impacts)

    if not physical_obj:
        st.subheader("")
    else:
        view = []
        for i, r in enumerate(physical_obj):
            row_id = (r.get("hazard_id") or "").strip() or f"row_{i}"

            hazard = (r.get("hazard") or "").strip()

            view.append({
                "__id": row_id,  # internal id (hidden later)
                "hazard": hazard[:120] + ("…" if len(hazard) > 120 else ""),
                "physical_value": (r.get("physical_value") or "").strip(),
                "impact_class": (r.get("impact_class") or "").strip(),
            })

        updated = st.data_editor(
            view,
            use_container_width=True,
            hide_index=True,
            num_rows="fixed",
            # HIDE the internal id column from the UI
            column_order=["hazard", "physical_value", "impact_class"],
            column_config={
                "hazard": st.column_config.TextColumn("Hazard", width="large", disabled=True),
                "physical_value": st.column_config.TextColumn("Physical value", width="large"),
                "impact_class": st.column_config.TextColumn("Impact class", width="small"),
            },
            key="physical_editor_v4",  # new key because columns changed
        )

        if st.button("Save edits", key="physical_save_v4"):
            upd_by_id = {row["__id"]: row for row in updated}

            for i, r in enumerate(physical_obj):
                row_id = (r.get("hazard_id") or "").strip() or f"row_{i}"
                u = upd_by_id.get(row_id)
                if not u:
                    continue
                r["physical_value"] = (u.get("physical_value") or "").strip()
                r["impact_class"] = (u.get("impact_class") or "").strip()

            set_step("physical_json", sanatize_physical_impacts(physical_obj))
            st.success("Saved.")
            st.rerun()

    debug_json(physical_obj, label="Raw Physical Impacts JSON (debug)")

#-----------------------------------------------------------------

with tabs[4]:
    st.header("Step 5: Actuator Failure Modes")
    st.write("Uses System, Persons, Hazards and Physical Impacts.")

    system_obj  = get_step("system_json", default={}, sanitize=sanatize_system)
    persons_obj = get_step("persons_json", default={}, sanitize=lambda x: x if isinstance(x, dict) else {})
    hazards_obj = get_step("hazards_json", default=[], sanitize=sanatize_hazards)
    physical_obj = get_step("physical_json", default=[], sanitize=sanatize_physical_impacts)

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Run Step 5 (Generate Failure Modes)"):
            if not system_obj or not system_obj.get("name"):
                st.warning("Please complete Step 1 (System) first.")
            elif not hazards_obj:
                st.warning("Please complete Step 2 (Hazards) first.")
            elif not physical_obj:
                st.warning("Please complete Step 4 (Physical Impacts) first.")
            else:
                with st.spinner("Generating failure modes..."):
                    fm = FailureModeGenerator(
                        model=DEFAULT_MODEL,
                        system_description=json.dumps(system_obj),
                        persons=json.dumps(persons_obj),
                        hazards=json.dumps({"hazard_list": hazards_obj}),
                        physical_hazards=json.dumps({"physical_hazards": physical_obj}),
                    )
                    out = fm.generate(5)

                failures = sanatize_failures(out)
                set_step("failures_json", failures)
                st.success("Failure modes generated!")
                st.rerun()

    with col2:
        c_save, c_load = st.columns(2)
        with c_save:
            if st.button("Save Failure Modes Output"):
                failures = get_step("failures_json", default=[], sanitize=sanatize_failures)
                if failures:
                    save_output("step5_failure_modes", json.dumps(failures, indent=2))
                    st.success("Saved.")
                else:
                    st.warning("Nothing to save yet.")
        with c_load:
            if st.button("Load from saved", key="load_failures"):
                if os.path.exists("outputs/step5_failure_modes.json"):
                    with open("outputs/step5_failure_modes.json", "r") as f:
                        data = json.load(f)
                        failures = sanatize_failures(data)
                        set_step("failures_json", failures)
                    st.success("Loaded from saved file.")
                    st.rerun()

    # -------- Improve Step --------
    st.subheader("Improve Failure Modes")
    st.session_state.failures_feedback = st.text_area(
        "Feedback for failure modes (optional)",
        value=st.session_state.get("failures_feedback", ""),
        height=120,
        placeholder="E.g. Remove irrelevant modes, add missing actuators, fix failure_mode labels..."
    )

    if st.button("Improve Failure Modes"):
        prev = get_step("failures_json", default=[], sanitize=sanatize_failures)
        fb = (st.session_state.get("failures_feedback") or "").strip()

        if not prev:
            st.warning("Generate failure modes first before improving.")
        elif not fb:
            st.warning("Enter feedback or leave section unused to skip.")
        else:
            with st.spinner("Improving failure modes..."):
                fm = FailureModeGenerator(
                    model=DEFAULT_MODEL,
                    system_description=json.dumps(system_obj),
                    persons=json.dumps(persons_obj),
                    hazards=json.dumps({"hazard_list": hazards_obj}),
                    physical_hazards=json.dumps({"physical_hazards": physical_obj}),
                )
                fm.output = json.dumps({"failure": prev}, indent=2)
                improved = fm.improve(user_feedback=fb)

            failures = sanatize_failures(improved)
            set_step("failures_json", failures)
            st.success("Failure modes improved.")
            st.rerun()

    # -------- Intermediate Results --------
    st.subheader("Intermediate Results")
    failures_obj = get_step("failures_json", default=[], sanitize=sanatize_failures)

    if not failures_obj:
        st.info("No failure modes yet.")
    else:
        # shorten long hazard text for table readability
        view = []
        for r in failures_obj:
            hz = (r.get("hazard_description") or "").strip()
            view.append({
                "actuator": r.get("actuator", ""),
                "failure_mode": r.get("failure_mode", ""),
                "failure_description": r.get("failure_description", ""),
                "hazard_description": hz[:120] + ("…" if len(hz) > 120 else ""),
                "hazard_category": r.get("hazard_category", ""),
                "person_affected": r.get("person_affected", ""),
            })

        updated = st.data_editor(
            view,
            use_container_width=True,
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
            # write back only editable fields
            for i in range(len(failures_obj)):
                failures_obj[i]["actuator"] = (updated[i].get("actuator") or "").strip()
                failures_obj[i]["failure_mode"] = (updated[i].get("failure_mode") or "").strip()
                failures_obj[i]["failure_description"] = (updated[i].get("failure_description") or "").strip()

            set_step("failures_json", sanatize_failures(failures_obj))
            st.success("Saved.")
            st.rerun()



    debug_json(failures_obj, label="Raw Failure Modes JSON (debug)")

#-----------------------------------------------------------------

with tabs[5]:
    st.header("Step 6: Safety Goals")
    st.write("Determines safety goals using hazards.")

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Run Step 6 (Generate Safety Goals)"):
            if not st.session_state.hazards_json:
                st.warning("Please complete previous steps first.")
            else:
                with st.spinner("Generating safety goals..."):
                    fm = SafetyGoals(
                        system_description=json.dumps(st.session_state.system_json),
                        hazards_json=json.dumps({
                            "hazard_list": st.session_state.hazards_json
                        }),
                    )
                    out = fm.generate()   # ALWAYS full batch
                st.session_state.safety_goals_json = out
                st.success("Safety goals generated!")

    with col2:
        c_save, c_load = st.columns(2)
        with c_save:
            if st.button("Save Safety Goals Output"):
                goals_data = st.session_state.safety_goals_json
                if goals_data:
                    save_output("step7_safety_goals", json.dumps(goals_data, indent=2) if isinstance(goals_data, (dict, list)) else goals_data)
                    st.success("Saved.")
        with c_load:
            if st.button("Load from saved", key="load_safety_goals"):
                if os.path.exists("outputs/step7_safety_goals.json"):
                    with open("outputs/step7_safety_goals.json", "r") as f:
                        st.session_state.safety_goals_json = json.load(f)
                    st.success("Loaded from saved file.")
                    st.rerun()

    # Optional improvement step for Safety Goals
    st.subheader("Improve Safety Goals")
    st.session_state.safety_goals_feedback = st.text_area(
        "Feedback for safety goals (optional)",
        value=st.session_state.safety_goals_feedback,
        height=120,
        placeholder="E.g. Remove irrelevant goals, add missing goals..."
    )

    col_fm_a, col_fm_b = st.columns([1,1])
    with col_fm_a:
        if st.button("Improve Safety Goals"):
            prev = (st.session_state.safety_goals_json or "").strip()
            fb = (st.session_state.safety_goals_feedback or "").strip()
            if not prev:
                st.warning("Generate safety goals first before improving.")
            elif not fb:
                st.warning("Enter feedback or leave section unused to skip.")
            else:
                with st.spinner("Improving safety goals..."):
                    fm = SafetyGoals(
                        system_description=st.session_state.system_json,
                        hazards_json=st.session_state.hazards_json,
                    )
                    fm.output = prev
                    improved = fm.improve(user_feedback=fb)
                st.session_state.safety_goals_json = pretty_json(improved)
                st.success("Safety goals improved.")
                st.rerun()

    st.subheader("Safety Goals")
    st.session_state.safety_goals_json = st.text_area(
        "Safety Goals JSON",
        value=pretty_json(st.session_state.safety_goals_json),
        height=350,
    )

#-----------------------------------------------------------------

with tabs[6]:
    st.header("Step 7: Safety Requirements")
    st.write("Uses System, actuator failure modes and safety goals.")

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Run Step 7 (Generate safety requirements)"):
            if not st.session_state.physical_json:
                st.warning("Please complete previous steps first.")
            else:
                with st.spinner("Generating safety requirements..."):
                    fm = SafetyRequirementsGenerator(
                        model=DEFAULT_MODEL,
                        system_description=st.session_state.system_json,
                        safety_goals=st.session_state.safety_goals_json,
                        actuator_failures=st.session_state.failures_json,
                    )
                    out = fm.generate()   # ALWAYS full batch
                st.session_state.safety_requirements_json = out
                st.success("Safety requirements generated!")

    with col2:
        c_save, c_load = st.columns(2)
        with c_save:
            if st.button("Save Safety Requirements Output"):
                req_data = st.session_state.safety_requirements_json
                if req_data:
                    save_output("step7_safety_requirements", json.dumps(req_data, indent=2) if isinstance(req_data, (dict, list)) else req_data)
                    st.success("Saved.")
        with c_load:
            if st.button("Load from saved", key="load_safety_requirements"):
                if os.path.exists("outputs/step7_safety_requirements.json"):
                    with open("outputs/step7_safety_requirements.json", "r") as f:
                        st.session_state.safety_requirements_json = json.load(f)
                    st.success("Loaded from saved file.")
                    st.rerun()


    st.subheader("Improve Safety Requirements")
    st.session_state.safety_requirements_feedback = st.text_area(
        "Feedback for safety requirements (optional)",
        value=st.session_state.safety_requirements_feedback,
        height=120,
        placeholder="E.g. Remove irrelevant requirements, change requirements..."
    )

    col_fm_a, col_fm_b = st.columns([1,1])
    with col_fm_a:
        if st.button("Improve Safety Requirements"):
            prev = (st.session_state.safety_requirements_json or "").strip()
            fb = (st.session_state.safety_requirements_json or "").strip()
            if not prev:
                st.warning("Generate safety requirements first before improving.")
            elif not fb:
                st.warning("Enter feedback or leave section unused to skip.")
            else:
                with st.spinner("Improving safety requirements..."):
                    fm = SafetyRequirementsGenerator(
                        model=DEFAULT_MODEL,
                        system_description=json.dumps(st.session_state.system_json),
                        safety_goals=json.dumps(st.session_state.safety_goals_json),
                        actuator_failures=json.dumps({"failures": st.session_state.failures_json}),
                    )

                    fm.output = prev
                    improved = fm.improve(user_feedback=fb)
                st.session_state.safety_requirements_json = pretty_json(improved)
                st.success("Safety Requirements improved.")
                st.rerun()

    st.subheader("Safety Requirements")
    st.session_state.safety_requirements_json = st.text_area(
        "Safety Requirements JSON",
        value=pretty_json(st.session_state.safety_requirements_json),
        height=350,
    )

with tabs[7]:
    st.header("Results")

    syst = load_json_fallback("system_json", "outputs/step1_system.json", default="{}")
    haz = load_json_fallback("hazards_json", "outputs/step3_hazards.json", default="[]")
    safety_rating_res = load_json_fallback("safety_rating_json", "outputs/step3_safety_rating.json", default="{}")
    phys = load_json_fallback("physical_json", "outputs/step4_physical_impacts.json", default="[]")
    actuat = load_json_fallback("failures_json", "outputs/step5_failure_modes.json", default="[]")

    render_system_results(syst)
    render_hazard_table(haz)
    render_safety_rating_table(safety_rating_res)
