import json
import streamlit as st

from src.aisuite_client import AiSuiteClient
from src.system_definition import SystemDefinition
from src.hazards import Hazards
from src.physical import PhysicalImpactIdentifier
from src.actuators import FailureModeGenerator
from src.main import save_output

DEFAULT_MODEL = "openai:gpt-5-mini"


def pretty_json(text: str) -> str:
    """Try to pretty-print a JSON string. If invalid, return as-is."""
    try:
        obj = json.loads(text)
        return json.dumps(obj, indent=2)
    except Exception:
        return text



st.set_page_config(
    page_title="HARA",
    layout="wide",
)

st.title("HARA")



tabs= st.tabs([
    "1: System & Persons",
    "2: Hazards",
    "3: Physical Impacts",
    "4: Failure Modes",])

client =AiSuiteClient()


for key in ["system_desc", "system_json", "persons_json",
            "hazards_json", "physical_json", "failures_json"]:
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

    st.subheader("System JSON")
    st.session_state.system_json = st.text_area(
        "System JSON",
        value=pretty_json(st.session_state.system_json),
        height=300,
    )

    st.subheader("Persons-at-Risk JSON")
    st.session_state.persons_json = st.text_area(
        "Persons JSON",
        value=pretty_json(st.session_state.persons_json),
        height=200,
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
        if st.button("Run Step 4"):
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

    st.subheader("Physical Impacts")
    st.session_state.physical_json = st.text_area(
        "Physical Impacts JSON",
        value=pretty_json(st.session_state.physical_json),
        height=300,
    )

#----------------------------------------------------------





with tabs[3]:
    st.header("Step 5: Actuator Failure Modes")
    st.write("Uses System, Persons, Hazards and Physical Impacts.")

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Run Step 5"):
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
                    out = fm.generate(-1)   # ALWAYS full batch
                st.session_state.failures_json = out
                st.success("Failure modes generated!")

    with col2:
        if st.button("Save Failure Modes Output"):
            if st.session_state.failures_json:
                save_output("step5_failure_modes", st.session_state.failures_json)

    st.subheader("Failure Modes")
    st.session_state.failures_json = st.text_area(
        "Failure Modes JSON",
        value=pretty_json(st.session_state.failures_json),
        height=350,
    )

    st.info("All outputs are also saved under `outputs/`.")
