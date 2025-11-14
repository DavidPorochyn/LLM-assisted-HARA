import src.aisuite_client as ai
from src.config.prompts import ACTUATOR_SYSTEM_PROMT, ACTUATOR_USER_PROMPT

class FailureModeGenerator():
  def __init__(self, system_description, persons, physical_hazards) -> None:
    """Initializes an instance of Module 5 in the HARA analysis

    Args:
        system_description (str): A JSON string describing the system
        persons (str): A JSON string describing the persons at risk
        physical_hazards (str): A JSON string describing the hazards and which physical value leads to the hazard occuring. This is the output from module 4
    """
    self.model_output = None
    self.system = system_description
    self.persons = persons
    self.input = input
    self.ai = ai.AiSuiteClient()

  def generate(self) -> str:
    data = {"system": self.system, "persons": self.persons, "hazards": self.input}
    user_prompt = ACTUATOR_USER_PROMPT.format(**data)
    self.output = self.ai.generate_response(user_prompt, "openai:gpt-5", 1, ACTUATOR_SYSTEM_PROMT)
    return self.output

  def improve(self, user_feedback:str) -> str:
    return ""