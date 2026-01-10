import json
import os

import pandas as pd
import streamlit as st

from src.aisuite_client import AiSuiteClient
from src.safety_rating import SafetyRatingDetermination
from src.system_definition import SystemDefinition
from src.hazards import Hazards
from src.physical import PhysicalImpactIdentifier
from src.actuators import FailureModeGenerator
from src.safety_goals import SafetyGoals
from src.safety_requirements import SafetyRequirementsGenerator
from src.main import save_output

DEFAULT_MODEL = "openai:gpt-5-mini"


def pretty_json(text: str) -> str:
    try:
        obj = json.loads(text)
        return json.dumps(obj, indent=2)
    except Exception:
        return text

  #helper to test ui faster
def load_json_fallback(session_key: str, file_path: str, default="{}"):

    if st.session_state.get(session_key):
        return json.loads(st.session_state[session_key])
    elif os.path.exists(file_path):
        with open(file_path, "r") as f:
            return json.load(f)
    else:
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


def render_safety_rating_table(rating_raw) -> None:
    """Render safety rating table for any domain standard."""
    data = as_dict(rating_raw, {})

    # Get metadata about the standard used
    standard = data.get("standard", "Unknown")
    standard_code = data.get("standard_code", "")
    domain = data.get("domain", "")
    assessment_key = data.get("assessment_key", "asil_assessment")
    rating_field = data.get("rating_field", "asil")

    items = data.get(assessment_key, [])

    st.subheader(f"Safety Rating: {standard}")
    if domain:
        st.caption(f"Domain: {domain}")

    if not items:
        st.info("No safety rating data available.")
        return

    df = pd.json_normalize(items)

    # Dynamic column configuration based on available columns
    column_config = {
        "hazard_description": st.column_config.TextColumn(
            "Hazard Description",
            width="large"
        ),
        "reasoning": st.column_config.TextColumn(
            "Rationale",
            width="medium"
        ),
    }

    # Add rating field config dynamically
    if rating_field in df.columns:
        column_config[rating_field] = st.column_config.TextColumn(
            standard_code or rating_field.upper(),
            width="small"
        )

    # Show all available columns in a sensible order
    priority_cols = ["hazard_description"]
    # Add parameter columns (between description and rating)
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
        column_config=column_config
    )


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

    st.write("**Describe your system in plain English or provide UML input.** "
             "The model will extract a structured system description and the persons at risk.")

    st.session_state.use_uml = st.toggle(
        "Use UML Input",
        value=st.session_state.use_uml,
        help="Enable this if your input is a UML diagram (XMI/JSON format)"
    )

    st.session_state.system_desc = st.text_area(
        "UML Input" if st.session_state.use_uml else "System Description",
        value=st.session_state.system_desc or
        "We develop a cargo drone transporting up to 5 kg with max speed 3 m/s...",
        height=180,
    )

    col1, col2 = st.columns(2)

    with col1:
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
                    except:
                        st.error("Model returned invalid JSON.")
                        sys_dict = {}
                else:
                    sys_dict = raw

                st.session_state.system_json = json.dumps(sys_dict, indent=2)
                st.session_state.persons_json = json.dumps(
                    {"persons_at_risk": sys_dict.get("people", [])},
                    indent=2
                )
                st.success("System and persons extracted!")

    with col2:
        if st.button("Save Step 1 Output"):
            if st.session_state.system_json:
                save_output("step1_system", st.session_state.system_json)
            if st.session_state.persons_json:
                save_output("step2_persons", st.session_state.persons_json)

    #-------------------------------------

    # Improvement step
    st.subheader("Improve System Definition")

    st.session_state.system_feedback = st.text_area(
        "Feedback for improvement (optional)",
        value=st.session_state.system_feedback,
        height=120,
        placeholder="E.g. Add missing components, clarify environment, expand people list..."
    )

    col_improve_a, col_improve_b = st.columns([1,1])
    with col_improve_a:
        if st.button("Improve System"):
            previous = st.session_state.system_json.strip()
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
                    st.session_state.system_json = json.dumps(improved_dict, indent=2)

                    if isinstance(improved_dict, dict) and "people" in improved_dict:
                        st.session_state.persons_json = json.dumps({"persons_at_risk": improved_dict.get("people", [])}, indent=2)
                    st.success("System improved.")
                    st.rerun()

    st.subheader("System JSON")
    st.session_state.system_json = st.text_area(
        "System JSON",
        value=pretty_json(st.session_state.system_json),
        height=300,
    )

#-------------------------------------


with tabs[1]:
    st.header("Step 2: Hazard Identification")
    st.write("Uses System + Persons from Step 1")

    col1, col2 =st.columns(2)

    with col1:
        if st.button("Run Step 2 (Generate Hazards)"):
            if not st.session_state.system_json or not st.session_state.persons_json:
                st.warning("Please complete Step 1 first.")
            else:
                with st.spinner("Generating hazards..."):
                    hz = Hazards(
                        st.session_state.system_json,
                        st.session_state.persons_json,
                    )
                    out =  hz.generate()
                st.session_state.hazards_json =  out
                st.success("Hazards generated!")

    with col2:
        if st.button("Save Hazards Output"):
            if st.session_state.hazards_json:
                save_output("step3_hazards", st.session_state.hazards_json)

    # Optional improvement step for Hazards
    st.subheader("Improve Hazards")
    st.session_state.hazards_feedback = st.text_area(
        "Feedback for hazards (optional)",
        value=st.session_state.hazards_feedback,
        height=120,
        placeholder="E.g. Add missing hazard category, clarify descriptions, remove duplicates..."
    )

    col_hz_a, col_hz_b = st.columns([1,1])
    with col_hz_a:
        if st.button("Improve Hazards"):
            prev = (st.session_state.hazards_json or "").strip()
            fb = (st.session_state.hazards_feedback or "").strip()
            if not prev:
                st.warning("Generate hazards first before improving.")
            elif not fb:
                st.warning("Enter feedback or leave section unused to skip.")
            else:
                with st.spinner("Improving hazards..."):
                    hz = Hazards(
                        st.session_state.system_json,
                        st.session_state.persons_json,
                    )
                    # Set previous output for improve to work as expected
                    hz.output = prev
                    improved = hz.improve(user_feedback=fb)
                # improved is a JSON string per Hazards.improve
                st.session_state.hazards_json = pretty_json(improved)
                st.success("Hazards improved.")
                st.rerun()

    st.subheader("Hazards Output (editable)")
    st.session_state.hazards_json = st.text_area(
        "Hazards",
        value=pretty_json(st.session_state.hazards_json),
        height=300,)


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

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Run Step 3 (Generate Safety Rating)"):
            if not st.session_state.system_json:
                st.warning("Please complete Step 1 (System) first.")
            elif not st.session_state.hazards_json:
                st.warning("Please complete Step 2 (Hazards) first.")
            else:
                domain = None if st.session_state.safety_domain == "auto" else st.session_state.safety_domain
                with st.spinner("Determining safety ratings..."):
                    sr = SafetyRatingDetermination(
                        system_description=st.session_state.system_json,
                        hazards=st.session_state.hazards_json,
                        model=DEFAULT_MODEL,
                        domain=domain
                    )
                    out = sr.generate()

                    # Show domain detection info
                    domain_info = sr.get_domain_info()
                    if st.session_state.safety_domain == "auto":
                        st.info(f"Detected domain: **{domain_info['domain']}** ({domain_info['standard_name']})\n\n"
                               f"Reasoning: {domain_info['reasoning']}")

                st.session_state.safety_rating_json = pretty_json(out)
                st.success(f"Safety ratings generated using {domain_info['standard_name']}!")

    with col2:
        if st.button("Save Safety Rating Output"):
            if st.session_state.safety_rating_json:
                save_output("step3_safety_rating", st.session_state.safety_rating_json)

    st.subheader("Safety Rating Output (editable)")

    if st.session_state.safety_rating_json:
        try:
            rating_data = json.loads(st.session_state.safety_rating_json)
            if isinstance(rating_data, dict):
                assessment_key = rating_data.get("assessment_key", "asil_assessment")
                items = rating_data.get(assessment_key, [])
                if items:
                    df = pd.json_normalize(items)
                    st.dataframe(
                        df,
                        width="stretch",
                        hide_index=True,
                    )
        except json.JSONDecodeError:
            pass

    st.session_state.safety_rating_json = st.text_area(
        "Safety Rating JSON",
        value=st.session_state.safety_rating_json,
        height=300,
    )
#-----------------------------------------------------------------
with tabs[3]:
    st.header("Step 4: Physical Impacts")
    st.write("Maps each hazard to the physical value causing the harm.")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Run Step 4 (Generate Physical Impacts)"):
            if not st.session_state.hazards_json:
                st.warning("Please generate hazards first.")
            else:
                with st.spinner("Generating physical impacts..."):
                    pm = PhysicalImpactIdentifier(
                        system_description=st.session_state.system_json,
                        persons=st.session_state.persons_json,
                        hazards=st.session_state.hazards_json,
                    )
                    out = pm.generate()
                st.session_state.physical_json = out
                st.success("Physical impacts generated!")

    with col2:
        if st.button("Save Physical Impacts Output"):
            if st.session_state.physical_json:
                save_output("step4_physical_impacts", st.session_state.physical_json)

    # Optional improvement step for Physical Impacts
    st.subheader("Improve Physical Impacts")
    st.session_state.physical_feedback = st.text_area(
        "Feedback for physical impacts (optional)",
        value=st.session_state.physical_feedback,
        height=120,
        placeholder="E.g. Correct physical_value, adjust impact_class, add missing hazards..."
    )

    col_ph_a, col_ph_b = st.columns([1,1])
    with col_ph_a:
        if st.button("Improve Physical Impacts"):
            prev = (st.session_state.physical_json or "").strip()
            fb = (st.session_state.physical_feedback or "").strip()
            if not prev:
                st.warning("Generate physical impacts first before improving.")
            elif not fb:
                st.warning("Enter feedback or leave section unused to skip.")
            else:
                with st.spinner("Improving physical impacts..."):
                    pm = PhysicalImpactIdentifier(
                        system_description=st.session_state.system_json,
                        persons=st.session_state.persons_json,
                        hazards=st.session_state.hazards_json,
                    )
                    pm.output = prev
                    improved = pm.improve(user_feedback=fb)
                st.session_state.physical_json = pretty_json(improved)
                st.success("Physical impacts improved.")
                st.rerun()

    st.subheader("Physical Impacts")
    st.session_state.physical_json = st.text_area(
        "Physical Impacts JSON",
        value=pretty_json(st.session_state.physical_json),
        height=300,
    )

#-----------------------------------------------------------------

with tabs[4]:
    st.header("Step 5: Actuator Failure Modes")
    st.write("Uses System, Persons, Hazards and Physical Impacts.")

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Run Step 5 (Generate Failure Modes)"):
            if not st.session_state.physical_json:
                st.warning("Please complete previous steps first.")
            else:
                with st.spinner("Generating failure modes..."):
                    fm = FailureModeGenerator(
                        model=DEFAULT_MODEL,
                        system_description=st.session_state.system_json,
                        persons=st.session_state.persons_json,
                        hazards=st.session_state.hazards_json,
                        physical_hazards=st.session_state.physical_json,
                    )
                    out = fm.generate(5)   # ALWAYS full batch
                st.session_state.failures_json = out
                st.success("Failure modes generated!")

    with col2:
        if st.button("Save Failure Modes Output"):
            if st.session_state.failures_json:
                save_output("step5_failure_modes", st.session_state.failures_json)

    # Optional improvement step for Failure Modes
    st.subheader("Improve Failure Modes")
    st.session_state.failures_feedback = st.text_area(
        "Feedback for failure modes (optional)",
        value=st.session_state.failures_feedback,
        height=120,
        placeholder="E.g. Remove irrelevant modes, add missing actuators, fix failure_mode labels..."
    )

    col_fm_a, col_fm_b = st.columns([1,1])
    with col_fm_a:
        if st.button("Improve Failure Modes"):
            prev = (st.session_state.failures_json or "").strip()
            fb = (st.session_state.failures_feedback or "").strip()
            if not prev:
                st.warning("Generate failure modes first before improving.")
            elif not fb:
                st.warning("Enter feedback or leave section unused to skip.")
            else:
                with st.spinner("Improving failure modes..."):
                    fm = FailureModeGenerator(
                        model=DEFAULT_MODEL,
                        system_description=st.session_state.system_json,
                        persons=st.session_state.persons_json,
                        hazards=st.session_state.hazards_json,
                        physical_hazards=st.session_state.physical_json,
                    )
                    fm.output = prev
                    improved = fm.improve(user_feedback=fb)
                st.session_state.failures_json = pretty_json(improved)
                st.success("Failure modes improved.")
                st.rerun()

    st.subheader("Failure Modes")
    st.session_state.failures_json = st.text_area(
        "Failure Modes JSON",
        value=pretty_json(st.session_state.failures_json),
        height=350,
    )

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
                        system_description=st.session_state.system_json,
                        hazards_json=st.session_state.hazards_json,
                    )
                    out = fm.generate()   # ALWAYS full batch
                st.session_state.safety_goals_json = out
                st.success("Safety goals generated!")

    with col2:
        if st.button("Save Safety Goals Output"):
            if st.session_state.safety_goals_json:
                save_output("step7_safety_goals", st.session_state.safety_goals_json)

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
        if st.button("Save Safety Requirements Output"):
            if st.session_state.failures_json:
                save_output("step7_safety_requirements", st.session_state.safety_requirements_json)

    # Optional improvement step for Safety Requirements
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
                        system_description=st.session_state.system_json,
                        safety_goals=st.session_state.safety_goals_json,
                        actuator_failures=st.session_state.failures_json,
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

