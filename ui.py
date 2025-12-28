import json
import os

import pandas as pd
import streamlit as st

from src.aisuite_client import AiSuiteClient
from src.system_definition import SystemDefinition
from src.hazards import Hazards
from src.physical import PhysicalImpactIdentifier
from src.actuators import FailureModeGenerator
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

st.set_page_config(
    page_title="HARA",
    layout="wide",
)

st.title("HARA")



tabs= st.tabs([
    "1: System & Persons",
    "2: Hazards",
    "3: Physical Impacts",
    "4: Failure Modes",
    "5: Safety Goals",
    "6: Safety Requirements",
    "7: Results"])

client =AiSuiteClient()


for key in ["system_desc", "system_json", "persons_json",
            "hazards_json", "physical_json", "failures_json",
            "system_feedback", "hazards_feedback", "physical_feedback", "failures_feedback",
            "safety_requirements_json", "safety_requirements_feedback"]:
    st.session_state.setdefault(key, "")



with tabs[0]:
    st.header("Step 1+2: System Definition & Persons at Risk")

    st.write("**Describe your system in plain English.** "
             "The model will extract a structured system description and the persons at risk.")

    st.session_state.system_desc = st.text_area(
        "System Description",
        value=st.session_state.system_desc or
        "We develop a cargo drone transporting up to 5 kg with max speed 3 m/s...",
        height=180,
    )

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Run Step 1+2 (Generate System + Persons)"):
            desc = st.session_state.system_desc.strip()
            if not desc:
                st.warning("Please enter a system description first.")
            else:
                with st.spinner("Generating system description..."):
                    sd = SystemDefinition(client)
                    raw = sd.generate(desc, uml=False, model=DEFAULT_MODEL)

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
        if st.button("Save Step 1+2 Output"):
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
    st.header("Step 3: Hazard Identification")
    st.write("Uses System + Persons from Step 1+2")

    col1, col2 =st.columns(2)

    with col1:
        if st.button("Run Step 3 (Generate Hazards)"):
            if not st.session_state.system_json or not st.session_state.persons_json:
                st.warning("Please complete Step 1+2 first.")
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

with tabs[3]:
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

with tabs[6]:
    st.header("Results")


    syst = load_json_fallback("system_json", "outputs/step1_system.json", default="{}")
    haz = load_json_fallback("hazards_json", "outputs/step3_hazards.json", default="[]")
    phys = load_json_fallback("physical_json", "outputs/step4_physical_impacts.json", default="[]")
    actuat = load_json_fallback("failures_json", "outputs/step5_failure_modes.json", default="[]")

    render_system_results(syst)


    render_hazard_table(haz)


