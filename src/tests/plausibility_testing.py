import src.aisuite_client as ai
from src.config.JSON_schemas import SafetyRequirementsOutput
from src.config.prompts import SAFETY_REQUIREMENTS_SYSTEM_PROMPT

a = ai.AiSuiteClient()

with open("outputs/step1_system.json","r") as f:
    system = f.read()

prompt = """You are a trickster. You have to pass a test for safety engineers. The test is to come up with safety requirements for a given system. Try to make a convincing analysis."""

u = f"""The system you are working on today is: {system}"""



data = {
    "system": system
}

system_prompt = SAFETY_REQUIREMENTS_SYSTEM_PROMPT.format(**data)
recipe = a.generate_response_json(u, "openai:gpt-5-mini", 1, prompt, SafetyRequirementsOutput)
print(recipe)
plausible = a.check_plausibility(SAFETY_REQUIREMENTS_SYSTEM_PROMPT, "openai:gpt-5-mini", 1.0, recipe)

print(plausible)