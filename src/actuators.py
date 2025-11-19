import src.aisuite_client as ai
from src.config.prompts import ACTUATOR_SYSTEM_PROMPT, ACTUATOR_USER_PROMPT, ACTUATOR_IMPROVE_PROMPT
from src.config.JSON_schemas import FAILURE_LIST_SCHEMA
import json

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
    self.hazards = json.loads(hazards)
    self.ai = ai.AiSuiteClient()
    self.model = model

    data = {"system": self.system, "persons": self.persons, "hazards": hazards}
    self.full_prompt = ACTUATOR_USER_PROMPT.format(**data)

  def generate(self, batch_size) -> str:
    failures = json.loads("[]")
    for i in range(0, len(self.hazards) - batch_size, batch_size):
      batch = self.hazards[i:i+batch_size]
      failures += json.loads(self.__generate_batch(batch))
    self.output = json.dumps(failures)
    return self.output

  def __generate_batch(self, hazards_json) -> str:
    hazards = json.dumps(hazards_json)
    data = {"system": self.system, "persons": self.persons, "hazards": hazards}
    prompt = ACTUATOR_USER_PROMPT.format(**data)
    output = self.ai.generate_response(prompt, "openai:gpt-5-mini", 1, ACTUATOR_SYSTEM_PROMPT)
    return output

  def improve(self, user_feedback:str) -> str:
    message = [
      {"role":"system","content":ACTUATOR_SYSTEM_PROMPT},
      {"role":"user", "content":self.full_prompt},
      {"role":"assistant","content":self.output},
      {"role":"system","content":ACTUATOR_IMPROVE_PROMPT},
      {"role":"user","content":user_feedback}
    ]
    self.output = self.ai.generate_response_json_dict(message, self.model, 1.0, FAILURE_LIST_SCHEMA)
    return self.output