import src.aisuite_client as _ai
import src.vector_merge as _vm
import json
from jsonschema.exceptions import ValidationError
import queue
import threading
from src.config.prompts import SAFETY_REQUIREMENTS_USER_PROMPT, SAFETY_REQUIREMENTS_SYSTEM_PROMPT, SAFETY_REQUIREMENTS_IMPROVE_PROMPT
from src.config.JSON_schemas import SAFETY_REQUIREMENTS_LIST_SCHEMA, SAFETY_REQUIREMENTS_FINAL_SCHEMA

class SafetyRequirementsGenerator():
    def __init__(self, model:str, system_description, safety_goals, actuator_failures) -> None:
        self.model = model
        self.system_description = system_description
        self.safety_goals_list = json.loads(safety_goals)["safety_goals"]
        self.actuator_failures_list = json.loads(actuator_failures)["failure"]
        self.ai = _ai.AiSuiteClient()
        self.merger = _vm.VectorMerger(model)
        self.output = ""
    
    def generate(self) -> str:
        goal_failure_clusters = self.__match_failures_goals()
        
        data = {"system":self.system_description}
        system_prompt = SAFETY_REQUIREMENTS_SYSTEM_PROMPT.format(**data)

        threads = []
        q = queue.Queue()
        for c in goal_failure_clusters:
            t = threading.Thread(target=self.__generate_requirement, args=(system_prompt, c, q))
            t.start()
            threads.append(t)
        
        for t in threads:
            t.join()
        
        r = []
        while not q.empty():
            r.extend(json.loads(q.get()))
        
        merged = self.__merge_requirements(r)

        self.output = json.dumps({"safety_requirements":merged})
        return self.output

    def improve(self, user_feedback:str) -> str:
        message = [
        {"role":"system","content":SAFETY_REQUIREMENTS_SYSTEM_PROMPT},
        {"role":"user", "content":"[Removed for brevity]"},
        {"role":"assistant","content":self.output},
        {"role":"system","content":SAFETY_REQUIREMENTS_IMPROVE_PROMPT},
        {"role":"user","content":user_feedback}
        ]
        output = json.loads(self.ai.generate_response_json_dict(message, self.model, 1.0, SAFETY_REQUIREMENTS_FINAL_SCHEMA))
        self.output = json.dumps(output)
        return self.output

    def __merge_requirements(self, requirements_json):
        requirement_strings = []
        for r in requirements_json:
            requirement_strings.append(r["description"])
        
        clusters = self.merger.cluster(requirement_strings)

        merged_requirements = []
        for c in clusters:
            req = requirements_json[c[0]]

            safety_goals = []
            allocations = []
            for i in c:
                sg = requirements_json[i]["safety_goal"]
                safety_goals.append(sg)

                al = requirements_json[i]["allocation"]
                allocations.append(al)

            req["safety_goal"] = safety_goals
            req["allocation"] = allocations

            merged_requirements.append(req)

        return merged_requirements
    
    def __generate_requirement(self, system_prompt, cluster, requirement_queue:queue.Queue):
        hazard = cluster[0][0]["hazard"]

        reduced_goals = []
        for g in cluster[0]:
            reduced_goals.append(f'"{[g["goal_description"]]}”')
        goals_str = "[" + ",".join(reduced_goals) + "]"
        
        reduced_failures = []
        for f in cluster[1]:
            reduced_failures.append(f'{{"actuator":"{f["actuator"]}", "failure_description":"{f["failure_description"]}", "failure_mode":"{f["failure_mode"]}"}}')
        failure_str = "[" + ",".join(reduced_failures) + "]"

        data = {"hazard":json.dumps(hazard), "goals":goals_str, "failures":failure_str}
        user_prompt = SAFETY_REQUIREMENTS_USER_PROMPT.format(**data)

        for tries in range(3):
            try:
                ret = self.ai.generate_response_json(user_prompt, self.model, 1.0, system_prompt, SAFETY_REQUIREMENTS_LIST_SCHEMA)
                break
            except ValidationError:
                continue

        requirement_queue.put(ret)


    def __match_failures_goals(self) -> list[tuple[list,list]]:
        hazard_map = {}

        for g in self.safety_goals_list:
            hazard_key = json.dumps(g["hazard"])
            if hazard_key in hazard_map:
                hazard_map[hazard_key][0].append(g)
            else:
                hazard_map[hazard_key] = ([g], [])
        
        for f in self.actuator_failures_list:
            hazard_key = json.dumps(f["hazard"])
            if hazard_key in hazard_map:
                hazard_map[hazard_key][1].append(f)
        
        cluster = []
        
        for k in hazard_map:
            cluster.append(hazard_map[k])
        
        return cluster
        