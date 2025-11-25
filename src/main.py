import json
import os

from src.aisuite_client import AiSuiteClient
from src.system_definition import SystemDefinition
from src.hazards import Hazards
from src.physical import PhysicalImpactIdentifier
from src.actuators import FailureModeGenerator


DEFAULT_MODEL = "openai:gpt-5-mini"

# Saves Json output
def save_output(name: str, content: str):
    output_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "outputs")
    os.makedirs(output_dir, exist_ok=True)

    path = os.path.join(output_dir, f"{name}.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"[saved] {path}")


def run_hara_pipeline(system_description: str):

    client = AiSuiteClient()

    # --- Step 1+2: System + Persons at Risk -----------------------------
    system_def = SystemDefinition(client)
    system_dict = json.loads(system_def.generate(description=system_description, uml=False))

    system_json_str = json.dumps(system_dict)
    persons_json_str = json.dumps({"persons_at_risk": system_dict.get("people", [])})

    print("=== Step 1+2: System + Persons at Risk ===")
    print(system_json_str)
    print()

    save_output("step1_system", system_json_str)
    save_output("step2_persons", persons_json_str)

    # --- Step 3: Hazards ------------------------------------------------
    hazards_module = Hazards(system_json_str, persons_json_str)
    hazards_output = hazards_module.generate()

    print("=== Step 3: Hazards ===")
    print(hazards_output)
    print()

    save_output("step3_hazards", hazards_output)

    # --- Step 4: Physical Values / Impacts -----------------------------
    physical_module = PhysicalImpactIdentifier(
        system_description=system_json_str,
        persons=persons_json_str,
        hazards=hazards_output
    )
    physical_output = physical_module.generate()

    print("=== Step 4: Physical Impacts (Hazard -> Physical Value) ===")
    print(physical_output)
    print()

    save_output("step4_physical_impacts", physical_output)

    # --- Step 5: Actuator Failures ------------------------------------
    failure_gen = FailureModeGenerator(
        DEFAULT_MODEL,
        system_description=system_json_str,
        persons=persons_json_str,
        hazards=hazards_output,
        physical_hazards=physical_output
    )
    failure_output = failure_gen.generate(-1) # specify batch size, -1 means everything is processed at once

    print("=== Step 5: Actuator Failure Modes ===")
    print(failure_output)
    print()

    save_output("step5_actuator_failures", failure_output)

    return {
        "system": system_json_str,
        "persons": persons_json_str,
        "hazards": hazards_output,
        "physical_impacts": physical_output,
        "failures": failure_output,
    }


if __name__ == "__main__":
    demo_description = """
    We develop a cargo drone that transports parcels up to 5 kg with a maximum
    speed of 3 m/s in a mixed environment with humans. The drone takes off and
    lands in a loading area and follows predefined routes in a warehouse.
    """

    RESULT = run_hara_pipeline(demo_description)
