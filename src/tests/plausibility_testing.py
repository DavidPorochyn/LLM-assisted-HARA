import src.aisuite_client as ai
import src.hazards as hz
from src.config.prompts import HAZARDS_SUPERVISOR_SYSTEM_PROMPT

a = ai.AiSuiteClient()

with open("outputs/step1_system.json","r") as f:
    system = f.read()

with open("outputs/step2_persons.json","r") as f:
    persons = f.read()


data = {
    "hazard_categories": ["mechanical"]
}

with open("outputs/step3_hazards_fake.json", "r") as f:
    fake_output = f.read()

print(fake_output)
system_prompt = HAZARDS_SUPERVISOR_SYSTEM_PROMPT.format(**data)
plausible = a.check_plausibility(system_prompt, "openai:gpt-5-mini", 1.0, fake_output)

print(plausible)