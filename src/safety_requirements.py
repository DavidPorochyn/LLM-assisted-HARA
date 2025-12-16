import aisuite_client as _ai
import vector_merge as _vm
import json

class SafetyRequirementsGenerator():
    def __init__(self, model:str, safety_goals, actuator_failures) -> None:
        self.model = model
        self.safety_goals_list = json.loads(safety_goals)
        self.actuator_failures_list = json.loads(actuator_failures)
    
    def generate(self) -> str:
        fg_map = self.__match_failures_goals()
        return ""

    def improve(self) -> str:
        return ""

    def __match_failures_goals(self) -> list[tuple[list[int],list[int]]]:
        return []