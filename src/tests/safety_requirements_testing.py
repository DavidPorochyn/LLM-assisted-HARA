from src.safety_requirements import SafetyRequirementsGenerator

with open("outputs/step1_system.json", "r") as f:
    system = f.read()

with open("outputs/step5_failure_modes.json") as f:
    actuator_failures = f.read()
  
with open("outputs/step7_safety_goals.json") as f:
    safety_goals = f.read()

safety_requirements_tester = SafetyRequirementsGenerator("openai:gpt-5-mini", system, safety_goals, actuator_failures)

generate_output = safety_requirements_tester.generate()
print("ORIGINAL\n--------\n", generate_output, "\n")