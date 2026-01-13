import src.aisuite_client as ai
from src.config.prompts import ACTUATOR_SYSTEM_PROMPT, ACTUATOR_USER_PROMPT, ACTUATOR_IMPROVE_PROMPT
from src.config.JSON_schemas import FailureListOutput
import json
import threading
import queue as q

FAILURE_MODES = ["Provision Commission", "Provision Omission", "Timing Early", "Timing Late", "Value High", "Value Low", "Value Incorrect"]

class FailureModeGenerator():
  def __init__(self, model, system_description, persons, hazards, physical_hazards, failure_modes = FAILURE_MODES) -> None:
    """Initializes an instance of Module 5 in the HARA analysis

    Args:
        system_description (str): A JSON string describing the system
        persons (str): A JSON string describing the persons at risk
        physical_hazards (str): A JSON string describing the hazards and which physical value leads to the hazard occuring. This is the output from module 4
    """
    self.model_output = None
    self.system = json.loads(system_description)
    self.persons = persons
    self.hazards = json.loads(hazards)
    self.ai = ai.AiSuiteClient()
    self.model = model
    self.failure_modes = failure_modes

    data = {"system": self.system, "persons": self.persons, "hazards": hazards}
    self.full_prompt = f"[Shortened for brevity] System Description: {system_description}"

    """Generates failure modes from the hazards

      Args:
          max_batch_size (int): Specifies how many hazards will maximally be processed per thread
    """
  def generate(self, max_batch_size) -> str:
    threads = []
    failures = q.Queue()

    n_hazards = len(self.hazards["hazard_list"])
    if max_batch_size < 1:
      max_batch_size = n_hazards

    for i in range(0, n_hazards, max_batch_size):
      batch = self.hazards["hazard_list"][i:i+max_batch_size]
      t = threading.Thread(target=self.__generate_batch, args=(batch,failures))
      t.start()
      threads.append(t)
    
    for t in threads:
      t.join()

    f = json.loads(failures.get())
    while not failures.empty():
      f["failures"].extend(json.loads(failures.get())["failures"])

    self.output = json.dumps(f)

    return self.output

  def __generate_batch(self, hazards_json, result_queue) -> None:
    guide_phrases = []
    for h in hazards_json:
      for a in self.system["actuators"]:
        for fm in self.failure_modes:
          guide = f"To which failure would a {fm} of actuator {a} lead causing {json.dumps(h)}?"
          guide_phrases.append(guide)

    guide_phrases = "\n".join(guide_phrases)

    data = {"system": self.system, "guide_phrases": guide_phrases}
    prompt = ACTUATOR_USER_PROMPT.format(**data)
    output = self.ai.generate_response_json(prompt, self.model, 1, ACTUATOR_SYSTEM_PROMPT, FailureListOutput)
    result_queue.put(output)

  def improve(self, user_feedback:str) -> str:
    message = [
      {"role":"user", "content":self.full_prompt},
      {"role":"assistant","content":self.output},
      {"role":"system","content":ACTUATOR_IMPROVE_PROMPT},
      {"role":"user","content":user_feedback}
    ]
    f = json.loads(self.ai.generate_response_json_dict(ACTUATOR_SYSTEM_PROMPT, message, self.model, 1.0, FailureListOutput))
    self.output = json.dumps(f)
    return self.output