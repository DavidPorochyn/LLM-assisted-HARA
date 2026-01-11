import src.actuators as ac
import src.aisuite_client as ai
import src.config.JSON_schemas as sc
import json
import os

script_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

with open(f"{script_dir}/outputs/step1_system.json", "r") as f:
  system = f.read()

with open(f"{script_dir}/outputs/step2_persons.json", "r") as f:
  persons = f.read()

with open(f"{script_dir}/outputs/step3_hazards.json", "r") as f:
  hazards = json.loads(f.read())

hazards = hazards["hazard_list"]
hazards = {"hazard_list":hazards}
hazards = json.dumps(hazards)

fail = ac.FailureModeGenerator("openai:gpt-5-mini", system, persons, hazards, hazards, failure_modes=["Provision Commission"])

with open(f"{script_dir}/outputs/step5_actuator_failures.json", "w") as f:
  f.write(fail.generate(1))

critique = input("Please enter your critique\n")

print(fail.improve(critique))