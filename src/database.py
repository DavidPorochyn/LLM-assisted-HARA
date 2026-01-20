import redis
import uuid
import json
from pydantic import ValidationError
from src.config.JSON_schemas import SystemDescription, SingleHazard, HazardListOutput, AsilAssessmentItem, AsilDeterminationOutput, SilAssessmentItem, SilDeterminationOutput, DalAssessmentItem, DalDeterminationOutput, PlAssessmentItem, PlDeterminationOutput, MedicalAssessmentItem, MedicalDeterminationOutput, MilAssessmentItem, MilDeterminationOutput, PhysicalHazardItem, PhysicalHazardsOutput, FailureItem, FailureListOutput, SingleSafetyGoal, SafetyGoalsListOutput, SingleSafetyRequirement, SafetyRequirementsOutput

class SafetyDataManager:
    def __init__(self, redis_client):
        self.r = redis_client

    def _get_deterministic_id(self, content: str) -> str:
        # Use a project-specific namespace (salt)
        namespace = uuid.UUID('6ba7b810-9dad-11d1-80b4-00c04fd430c8') 
        return str(uuid.uuid5(namespace, content))
    
    def _get_type(self, prefix, uuid=None):
        if uuid:
            res = self.r.json().get(f"{prefix}:{uuid}")
        else:
            res = self.r.json().get(f"{prefix}")
        if not res:
            raise KeyError(f"Unknown uuid: {uuid}")
        return res
    
    def model_save_system(self, system_json:str):
        data = SystemDescription.model_validate_json(system_json)
        data = data.model_dump(mode="json")
        self.r.json().set("system", "$", data)
    
    def model_save_hazard(self, hazard_json:str):
        data = SingleHazard.model_validate_json(hazard_json)
        id = self._get_deterministic_id(data.description)
        data = data.model_dump(mode="json")
        data["id"] = id
        self.r.json().set(f"hazard:{id}", "$", data)
        self.r.sadd("index:hazards", id)
        return id
    
    def model_save_assessment(self, assessment_json:str):
        def match_model(json):
            for model in [AsilAssessmentItem, SilAssessmentItem, DalAssessmentItem, PlAssessmentItem, MedicalAssessmentItem, MilAssessmentItem]:
                try:
                     return model.model_validate_json(json)
                except ValidationError:
                    pass
            raise ValueError("Unknown Assessment!")

        data = match_model(assessment_json)
        hazard_id = self._get_deterministic_id(data.hazard_description)
        data = data.model_dump(mode="json")
        # Keep hazard_description for display purposes (don't delete it)
        data["hazard_id"] = hazard_id
        self.r.json().set(f"assessment:{hazard_id}", "$", data)
        self.r.sadd("index:assessments", hazard_id)
        return hazard_id
    
    def model_save_physical(self, physical_json:str):
        data = PhysicalHazardItem.model_validate_json(physical_json)
        id = self._get_deterministic_id(data.hazard)
        data = data.model_dump(mode="json")
        del data["hazard"]
        data["hazard_id"] = id
        self.r.json().set(f"physical:{id}", "$", data)
        self.r.sadd("index:physicals", id)
        return id
    
    def model_save_failure(self, failure_json: str):
        data_obj = FailureItem.model_validate_json(failure_json)
        
        hazard_ref_id = self._get_deterministic_id(data_obj.hazard.description)
        
        unique_string = f"{data_obj.actuator}:{data_obj.failure_mode}:{hazard_ref_id}"
        f_id = self._get_deterministic_id(unique_string)
        
        data_dict = data_obj.model_dump(mode="json")
        del data_dict["hazard"]
        data_dict["hazard_id"] = hazard_ref_id
        data_dict["id"] = f_id
        
        self.r.json().set(f"failure:{f_id}", "$", data_dict)
        self.r.sadd("index:failures", f_id)
        return f_id

    def model_save_goal(self, goal_json: str):
        data_obj = SingleSafetyGoal.model_validate_json(goal_json)
        
        hazard_ref_id = self._get_deterministic_id(data_obj.hazard.description)
        
        unique_string = f"{data_obj.goal_description}"
        g_id = self._get_deterministic_id(unique_string)
        
        data_dict = data_obj.model_dump(mode="json")
        del data_dict["hazard"]
        data_dict["hazard_id"] = hazard_ref_id
        data_dict["id"] = g_id
        
        self.r.json().set(f"goal:{g_id}", "$", data_dict)
        self.r.sadd("index:goals", g_id)
        return g_id

    def model_save_requirement(self, req_json: str):
        data_obj = SingleSafetyRequirement.model_validate_json(req_json)
        r_id = self._get_deterministic_id(data_obj.description)
        
        goal_ids = [
            self._get_deterministic_id(goal_desc)
            for goal_desc in data_obj.safety_goal
        ]

        data_dict = data_obj.model_dump(mode="json")
        data_dict["id"] = r_id
        data_dict["safety_goal"] = goal_ids 
        
        self.r.json().set(f"requirement:{r_id}", "$", data_dict)
        self.r.sadd("index:requirements", r_id)
        return r_id
    
    def model_save_hazards(self, hazards_json:str):
        data_obj = HazardListOutput.model_validate_json(hazards_json)
        ids = []
        for hazard in data_obj.hazard_list:
            id = self.model_save_hazard(hazard.model_dump_json())
            ids.append(id)
        return ids

    def model_save_assessments(self, assessment_json:str):
        def match_model(json):
            for model in [AsilDeterminationOutput, SilDeterminationOutput, DalDeterminationOutput, PlDeterminationOutput, MedicalDeterminationOutput, MilDeterminationOutput]:
                try:
                     return model.model_validate_json(json)
                except ValidationError:
                    pass
            raise ValueError("Unknown Assessment!")
        
        FIELD_MAP = {
            AsilDeterminationOutput:"asil_assessment",
            SilDeterminationOutput:"sil_assessment",
            DalDeterminationOutput:"dal_assessment",
            PlDeterminationOutput:"pl_assessment",
            MedicalDeterminationOutput:"medical_assessment",
            MilDeterminationOutput:"mil_assessment"
        }

        data_obj = match_model(assessment_json)
        ids = []
        for assessment in getattr(data_obj, FIELD_MAP[type(data_obj)]):
            id = self.model_save_assessment(assessment.model_dump_json())
            ids.append(id)
        return ids

    def model_save_physicals(self, physicals_json:str):
        data_obj = PhysicalHazardsOutput.model_validate_json(physicals_json)
        ids = []
        for physical in data_obj.physical_hazards:
            id = self.model_save_physical(physical.model_dump_json())
            ids.append(id)
        return ids

    def model_save_failures(self, failures_json: str):
        data_obj = FailureListOutput.model_validate_json(failures_json)
        ids = []
        for failure in data_obj.failures:
            id = self.model_save_failure(failure.model_dump_json())
            ids.append(id)
        return ids

    def model_save_goals(self, goals_json: str):
        data_obj = SafetyGoalsListOutput.model_validate_json(goals_json)
        ids = []
        for goal in data_obj.safety_goals:
            id = self.model_save_goal(goal.model_dump_json())
            ids.append(id)
        return ids

    def model_save_requirements(self, reqs_json: str):
        data_obj = SafetyRequirementsOutput.model_validate_json(reqs_json)
        ids = []
        for req in data_obj.safety_requirements:
            id = self.model_save_requirement(req.model_dump_json())
            ids.append(id)
        return ids
    
    def model_load_system(self) -> str:
        system = self.get_system()
        return json.dumps(system)
    
    def model_load_hazard(self, hazard_uuid):
        hazard = self.get_hazard(hazard_uuid)
        del hazard["id"]
        return json.dumps(hazard)
    
    def model_load_assessment(self, hazard_uuid):
        assessment = self.get_assessment(hazard_uuid)
        # hazard_description is now stored directly in the assessment
        # Remove hazard_id from output (it's internal)
        if "hazard_id" in assessment:
            del assessment["hazard_id"]
        return json.dumps(assessment)
    
    def model_load_physical(self, hazard_uuid):
        physical = self.get_physical(hazard_uuid)
        hazard = json.loads(self.model_load_hazard(hazard_uuid))

        del physical["hazard_id"]
        physical["hazard"] = hazard["description"]
        return json.dumps(physical)

    def model_load_failure(self, failure_uuid):
        failure = self.get_failure(failure_uuid)
        h_id = failure["hazard_id"]
        hazard = json.loads(self.model_load_hazard(h_id))

        del failure["hazard_id"]
        del failure["id"]
        failure["hazard"] = hazard

        return json.dumps(failure)
    
    def model_load_goal(self, goal_uuid):
        goal = self.get_goal(goal_uuid)
        h_id = goal["hazard_id"]
        hazard = json.loads(self.model_load_hazard(h_id))

        del goal["id"]
        del goal["hazard_id"]
        goal["hazard"] = hazard

        return json.dumps(goal)

    def model_load_requirement(self, requirement_uuid):
        requirement = self.get_requirement(requirement_uuid)

        del requirement["id"]
        
        goals = []
        for g_id in requirement["safety_goal"]:
            goal = json.loads(self.model_load_goal(g_id))
            goals.append(goal["goal_description"])
        
        requirement["safety_goal"] = goals
        return json.dumps(requirement)

    def model_load_hazards(self):
        h_list = self.get_hazards()

        hazards = {"hazard_list" : []}

        for h_id in h_list:
            hazards["hazard_list"].append(json.loads(self.model_load_hazard(h_id)))
        
        return json.dumps(hazards)
    
    def model_load_failures(self):
        f_list = self.get_failures()
        failures = {"failures": []}
        for f_id in f_list:
            failures["failures"].append(json.loads(self.model_load_failure(f_id)))
        return json.dumps(failures)

    def model_load_goals(self):
        g_list = self.get_goals()
        goals = {"safety_goals": []}
        for g_id in g_list:
            goals["safety_goals"].append(json.loads(self.model_load_goal(g_id)))
        return json.dumps(goals)

    def model_load_requirements(self):
        r_list = self.get_requirements()
        requirements = {"safety_requirements": []}
        for r_id in r_list:
            requirements["safety_requirements"].append(json.loads(self.model_load_requirement(r_id)))
        return json.dumps(requirements)

    def model_load_physicals(self):
        p_list = self.get_physicals()
        physicals = {"physical_hazards": []}
        for p_id in p_list:
            physicals["physical_hazards"].append(json.loads(self.model_load_physical(p_id)))
        return json.dumps(physicals)

    def view_save_system(self, system_json: str):
        pass

    def view_save_hazard(self, hazard_json: str):
        pass

    def view_save_assessment(self, assessment_json: str):
        pass

    def view_save_physical(self, physical_json: str):
        pass

    def view_save_failure(self, failure_json: str):
        pass

    def view_save_goal(self, goal_json: str):
        pass

    def view_save_requirement(self, req_json: str):
        pass

    def view_load_system(self):
        pass

    def view_load_hazard(self, hazard_uuid):
        pass

    def view_load_assessment(self, hazard_uuid):
        pass

    def view_load_physical(self, hazard_uuid):
        pass

    def view_load_failure(self, failure_uuid):
        pass

    def view_load_goal(self, hazard_uuid):
        pass

    def view_load_requirement(self, requirement_uuid):
        pass

    def get_system(self):
        return self._get_type("system")

    def get_hazard(self, hazard_uuid):
        return self._get_type("hazard", hazard_uuid)

    def get_failure(self, failure_uuid):
        return self._get_type("failure", failure_uuid)

    def get_goal(self, goal_uuid):
        return self._get_type("goal", goal_uuid)

    def get_requirement(self, requirement_uuid):
        return self._get_type("requirement", requirement_uuid)

    def get_assessment(self, hazard_uuid):
        return self._get_type("assessment", hazard_uuid)

    def get_physical(self, hazard_uuid):
        return self._get_type("physical", hazard_uuid)
    
    def get_hazards(self):
        return self.r.smembers("index:hazards")

    def get_failures(self):
        return self.r.smembers("index:failures")

    def get_goals(self):
        return self.r.smembers("index:goals")

    def get_requirements(self):
        return self.r.smembers("index:requirements")

    def get_assessments(self):
        return self.r.smembers("index:assessments")

    def get_physicals(self):
        return self.r.smembers("index:physicals")
    
    def _delete_type(self, prefix: str, uuid_str: str, index_name: None | str = None):
        """Helper to delete the object and remove its ID from the index set."""
        # 1. Delete the JSON object
        self.r.delete(f"{prefix}:{uuid_str}")
        
        # 2. Remove the ID from the global set (Index)
        if index_name:
            self.r.srem(index_name, uuid_str)
    
    def delete_hazard(self, hazard_uuid):
        self._delete_type("hazard", hazard_uuid, "index:hazards")

    def delete_failure(self, failure_uuid):
        self._delete_type("failure", failure_uuid, "index:failures")

    def delete_goal(self, goal_uuid):
        self._delete_type("goal", goal_uuid, "index:goals")

    def delete_requirement(self, requirement_uuid):
        self._delete_type("requirement", requirement_uuid, "index:requirements")

    def delete_physical(self, physical_uuid):
        self._delete_type("physical", physical_uuid, "index:physicals")

    def delete_assessment(self, hazard_uuid):
        self._delete_type("assessment", hazard_uuid, "index:assessments")