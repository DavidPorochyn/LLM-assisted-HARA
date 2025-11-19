import src.aisuite_client as ai
from src.config.prompts import ACTUATOR_SYSTEM_PROMPT, ACTUATOR_USER_PROMPT, ACTUATOR_IMPROVE_PROMPT
from src.config.JSON_schemas import FAILURE_LIST_SCHEMA

class FailureModeGenerator():
  def __init__(self, model, system_description, persons, hazards, physical_hazards) -> None:
    """Initializes an instance of Module 5 in the HARA analysis

    Args:
        system_description (str): A JSON string describing the system
        persons (str): A JSON string describing the persons at risk
        physical_hazards (str): A JSON string describing the hazards and which physical value leads to the hazard occuring. This is the output from module 4
    """
    self.model_output = None
    self.system = system_description
    self.persons = persons
    data = {"system": self.system, "persons": self.persons, "hazards": hazards}
    self.prompt = ACTUATOR_USER_PROMPT.format(**data)
    self.ai = ai.AiSuiteClient()
    self.model = model

  def generate(self) -> str:
    self.output = self.ai.generate_response(self.prompt, "openai:gpt-5-mini", 1, ACTUATOR_SYSTEM_PROMPT)
    return self.output

  def improve(self, user_feedback:str) -> str:
    message = [
      {"role":"system","content":ACTUATOR_SYSTEM_PROMPT},
      {"role":"user", "content":self.prompt},
      {"role":"assistant","content":self.output},
      {"role":"system","content":ACTUATOR_IMPROVE_PROMPT},
      {"role":"user","content":user_feedback}
    ]
    self.output = self.ai.generate_response_json_dict(message, self.model, 1.0, FAILURE_LIST_SCHEMA)
    return self.output