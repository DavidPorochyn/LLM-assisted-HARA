import redis
import uuid
import json
import os
import logging
from typing import Any, Optional
from pydantic import ValidationError
from src.config.JSON_schemas import SystemDescription, SingleHazard, HazardListOutput, AsilAssessmentItem, AsilDeterminationOutput, SilAssessmentItem, SilDeterminationOutput, DalAssessmentItem, DalDeterminationOutput, PlAssessmentItem, PlDeterminationOutput, MedicalAssessmentItem, MedicalDeterminationOutput, MilAssessmentItem, MilDeterminationOutput, PhysicalHazardItem, PhysicalHazardsOutput, FailureItem, FailureListOutput, SingleSafetyGoal, SafetyGoalsListOutput, SingleSafetyRequirement, SafetyRequirementsOutput

# Configure logging for database operations
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Add file handler if not already configured
if not logger.handlers:
    os.makedirs("logs", exist_ok=True)
    file_handler = logging.FileHandler("logs/database.log")
    file_handler.setLevel(logging.DEBUG)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    # Also add console handler for immediate feedback
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

class SafetyDataManager:
    def __init__(self, redis_client):
        self.r = redis_client
    
    def _strip_wrapping(self, s: str) -> str:
        PAIRS = {
            '"': '"',
            "'": "'",
            "(": ")",
            "[": "]",
            "{": "}",
        }

        if len(s) < 2:
            return s

        start = s[0]
        end = s[-1]

        if start in PAIRS and PAIRS[start] == end:
            return self._strip_wrapping(s[1:-1])

        return s


    def _get_deterministic_id(self, content: str) -> str:
        # Use a project-specific namespace (salt)
        sanitized = self._strip_wrapping(content)
        content = sanitized.lower()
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
    
    def _get_json_view(self, json_obj, *fields):
        return {f: json_obj.get(f) for f in fields}
        
    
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
        del data["hazard_description"]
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

        # removes unknown goals
        sanitzsed_g_ids = [
            gid for gid in goal_ids if gid in self.get_goals()
        ]

        for i, gid in enumerate(goal_ids):
            if gid not in sanitzsed_g_ids:
                logger.warning(f"Safety requirement \n:'''{data_obj.description}'''\n referenced unknown safety goal: \n'''{data_obj.safety_goal[i]}'''")

        goal_ids = sanitzsed_g_ids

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
        hazard = json.loads(self.model_load_hazard(hazard_uuid))

        del assessment["hazard_id"]
        assessment["hazard_description"] = hazard["description"]
        return json.dumps(assessment)
    
    def model_load_physical(self, hazard_uuid):
        physical = self.get_physical(hazard_uuid)

        try:
            hazard = json.loads(self.model_load_hazard(hazard_uuid))
            hazard_desc = hazard["description"]
        except KeyError:
            # Hazard was deleted/regenerated - use placeholder
            hazard_desc = "[Hazard no longer exists]"

        del physical["hazard_id"]
        physical["hazard"] = hazard_desc
        return json.dumps(physical)

    def model_load_failure(self, failure_uuid):
        failure = self.get_failure(failure_uuid)
        h_id = failure["hazard_id"]

        try:
            hazard = json.loads(self.model_load_hazard(h_id))
        except KeyError:
            # Hazard was deleted/regenerated - use placeholder
            hazard = {
                "description": "[Hazard no longer exists]",
                "hazard_category": "",
                "person_affected": []
            }

        del failure["hazard_id"]
        del failure["id"]
        failure["hazard"] = hazard

        return json.dumps(failure)
    
    def model_load_goal(self, goal_uuid):
        goal = self.get_goal(goal_uuid)
        h_id = goal["hazard_id"]

        try:
            hazard = json.loads(self.model_load_hazard(h_id))
        except KeyError:
            # Hazard was deleted/regenerated - use placeholder
            hazard = {
                "description": "[Hazard no longer exists]",
                "hazard_category": "",
                "person_affected": []
            }

        del goal["id"]
        del goal["hazard_id"]
        goal["hazard"] = hazard

        return json.dumps(goal)

    def model_load_requirement(self, requirement_uuid):
        requirement = self.get_requirement(requirement_uuid)

        del requirement["id"]

        goals = []
        for g_id in requirement["safety_goal"]:
            try:
                goal = json.loads(self.model_load_goal(g_id))
                goals.append(goal["goal_description"])
            except KeyError:
                # Skip missing goals, use the ID as placeholder
                goals.append(f"[Missing goal: {g_id[:8]}...]")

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
            try:
                failures["failures"].append(json.loads(self.model_load_failure(f_id)))
            except KeyError as e:
                # Failure record itself is missing or corrupted
                logger.debug(f"Skipping failure {f_id}: {e}")
                continue
        return json.dumps(failures)

    def model_load_goals(self):
        g_list = self.get_goals()
        goals = {"safety_goals": []}
        for g_id in g_list:
            try:
                goals["safety_goals"].append(json.loads(self.model_load_goal(g_id)))
            except KeyError as e:
                # Goal record itself is missing or corrupted
                logger.debug(f"Skipping goal {g_id}: {e}")
                continue
        return json.dumps(goals)

    def model_load_requirements(self):
        r_list = self.get_requirements()
        requirements = {"safety_requirements": []}
        for r_id in r_list:
            try:
                requirements["safety_requirements"].append(json.loads(self.model_load_requirement(r_id)))
            except KeyError as e:
                # Requirement record itself is missing or corrupted
                logger.debug(f"Skipping requirement {r_id}: {e}")
                continue
        return json.dumps(requirements)

    def model_load_physicals(self):
        p_list = self.get_physicals()
        physicals = {"physical_hazards": []}
        for p_id in p_list:
            try:
                physicals["physical_hazards"].append(json.loads(self.model_load_physical(p_id)))
            except KeyError as e:
                # Physical record itself is missing or corrupted
                logger.debug(f"Skipping physical {p_id}: {e}")
                continue
        return json.dumps(physicals)

    # =========================================================================
    # View Functions - For UI format conversion
    # =========================================================================

    def view_save_system(self, system_data: Any) -> tuple[bool, str]:
        """Save system definition (accepts dict or JSON string)."""
        try:
            if isinstance(system_data, str):
                system_json = system_data
            else:
                system_json = json.dumps(system_data)
            self.model_save_system(system_json)
            return True, ""
        except Exception as e:
            return False, f"Save failed: {e}"

    def view_load_system(self) -> tuple[Optional[dict], str]:
        """Load system definition as dict."""
        try:
            system_json = self.model_load_system()
            return json.loads(system_json), ""
        except KeyError:
            return None, "No system found in database"
        except Exception as e:
            return None, f"Load failed: {e}"

    def view_get_system_or_default(self, default: dict = None) -> dict:
        """Get system from database, returning default if not found."""
        data, _ = self.view_load_system()
        return data if data else (default or {})
    
    def view_load_hazard(self, hazard_id) -> dict:
        h = self.get_hazard(hazard_id)
        hazard = {
            "id" : h.get("id"),
            "description" : h.get("description"),
            "person_affected": h.get("person_affected"),
            "hazard_category": h.get("hazard_category")
        }
        return hazard

    def _clear_hazards_index(self):
        """Clear all hazards from index (for replace operations)."""
        for hazard_id in list(self.get_hazards()):
            self.delete_hazard(hazard_id)

    def _clear_failures_index(self):
        """Clear all failures from index (for replace operations)."""
        for failure_id in list(self.get_failures()):
            self.delete_failure(failure_id)

    def _clear_goals_index(self):
        """Clear all goals from index (for replace operations)."""
        for goal_id in list(self.get_goals()):
            self.delete_goal(goal_id)

    def _clear_requirements_index(self):
        """Clear all requirements from index (for replace operations)."""
        for req_id in list(self.get_requirements()):
            self.delete_requirement(req_id)

    def _clear_physicals_index(self):
        """Clear all physical impacts from index (for replace operations)."""
        for phys_id in list(self.get_physicals()):
            self.delete_physical(phys_id)

    def view_save_hazards(self, hazards_list: list[dict]) -> tuple[bool, str, list[str]]:
        """Save hazards (converts UI format with comma-separated person_affected to list).

        Clears existing hazards first to handle deletions properly.
        """
        try:
            # Clear existing hazards first to handle deletions
            self._clear_hazards_index()

            db_hazards = []
            for h in hazards_list:
                person_affected = h.get("person_affected", "")
                if isinstance(person_affected, str):
                    if person_affected.strip():
                        person_affected = [p.strip() for p in person_affected.split(",") if p.strip()]
                    else:
                        person_affected = ["Unknown"]
                elif not person_affected:
                    person_affected = ["Unknown"]

                db_hazards.append({
                    "description": h.get("description", ""),
                    "hazard_category": h.get("hazard_category", ""),
                    "person_affected": person_affected,
                    "importance_score": h.get("importance_score", 0.5),
                })
            hazards_json = json.dumps({"hazard_list": db_hazards})
            ids = self.model_save_hazards(hazards_json)
            return True, "", ids
        except Exception as e:
            return False, f"Save failed: {e}", []

    def view_save_hazards_raw(self, hazards_data: Any) -> tuple[bool, str, list[str]]:
        """Save hazards directly (no conversion, expects DB format)."""
        try:
            if isinstance(hazards_data, str):
                hazards_json = hazards_data
            else:
                hazards_json = json.dumps(hazards_data)
            ids = self.model_save_hazards(hazards_json)
            return True, "", ids
        except Exception as e:
            return False, f"Save failed: {e}", []

    def view_load_hazards(self) -> tuple[Optional[list[dict]], str]:
        """Load hazards in UI format (person_affected as comma-separated string)."""
        try:
            hazards_json = self.model_load_hazards()
            data = json.loads(hazards_json)
            hazards = data.get("hazard_list", [])

            ui_hazards = []
            for h in hazards:
                person_affected = h.get("person_affected", [])
                if isinstance(person_affected, list):
                    person_affected = ", ".join(person_affected)

                # Get the hazard_id from the stored data
                hazard_id = self._get_deterministic_id(h.get("description", ""))

                ui_hazards.append({
                    "hazard_id": hazard_id,
                    "description": h.get("description", ""),
                    "hazard_category": h.get("hazard_category", ""),
                    "person_affected": person_affected,
                })

            return ui_hazards, ""
        except Exception as e:
            return None, f"Load failed: {e}"

    def view_get_hazards_or_default(self, default: list = None) -> list:
        """Get hazards in UI format, returning default if not found."""
        data, _ = self.view_load_hazards()
        return data if data else (default or [])

    def view_get_hazards_raw(self) -> dict:
        """Get hazards in DB format (no conversion)."""
        try:
            hazards_json = self.model_load_hazards()
            return json.loads(hazards_json)
        except Exception:
            return {"hazard_list": []}
        
    def view_load_assessment(self, hazard_id) -> dict:
        ratings = self.r.json().get("safety_rating_data")
        if not ratings:
            raise KeyError("No ratings present!")
        assessments = ratings.get("assessments", [])
        for ass in assessments:
            hazard_desc = ass.get("hazard_description", "")
            if not hazard_desc:
                continue
            hz_id = self._get_deterministic_id(hazard_desc)
            if hz_id == hazard_id:
                # Make a copy to avoid modifying stored data
                result = dict(ass)
                result.pop("hazard_id", None)
                result.pop("hazard_description", None)
                result.pop("reasoning", None)
                return result
        raise KeyError(f"Unknown uuid:{hazard_id}")

    def view_save_assessments_raw(self, rating_data: Any) -> tuple[bool, str, list[str]]:
        """Save safety rating data directly."""
        logger.debug(f"view_save_assessments_raw called with type: {type(rating_data)}")
        try:
            if isinstance(rating_data, str):
                rating_data = json.loads(rating_data)
            logger.debug(f"Saving rating_data with keys: {rating_data.keys() if isinstance(rating_data, dict) else 'N/A'}")

            # Normalize: if domain-specific key exists (e.g., asil_assessment), copy to 'assessments'
            if isinstance(rating_data, dict):
                assessment_key = rating_data.get("assessment_key", "")
                if assessment_key and assessment_key in rating_data:
                    # Copy domain-specific assessments to normalized 'assessments' key
                    rating_data["assessments"] = rating_data[assessment_key]
                    logger.debug(f"Normalized {assessment_key} to 'assessments'")

            assessments_count = len(rating_data.get('assessments', [])) if isinstance(rating_data, dict) else 'N/A'
            logger.debug(f"Assessments count: {assessments_count}")
            self.r.json().set("safety_rating_data", "$", rating_data)
            logger.info("Safety rating data saved successfully")
            return True, "", []
        except Exception as e:
            logger.error(f"view_save_assessments_raw failed: {e}", exc_info=True)
            return False, f"Save failed: {e}", []

    def view_save_assessments(self, rating_data: dict) -> tuple[bool, str, list[str]]:
        """Save safety rating data."""
        logger.debug(f"view_save_assessments called")
        return self.view_save_assessments_raw(rating_data)

    def view_load_safety_rating_meta(self) -> dict:
        """Load safety rating metadata."""
        logger.debug("view_load_safety_rating_meta called")
        try:
            data = self.r.json().get("safety_rating_data")
            logger.debug(f"Raw safety_rating_data: {data is not None}")
            if not data:
                logger.debug("No safety_rating_data found, returning empty dict")
                return {}
            result = {
                "standard": data.get("standard", ""),
                "standard_code": data.get("standard_code", ""),
                "domain": data.get("domain", ""),
                "assessment_key": data.get("assessment_key", ""),
                "rating_field": data.get("rating_field", ""),
            }
            logger.debug(f"Returning meta: {result}")
            return result
        except Exception as e:
            logger.error(f"view_load_safety_rating_meta failed: {e}", exc_info=True)
            return {}

    def view_load_assessments(self) -> tuple[Optional[list[dict]], str]:
        """Load all assessments."""
        logger.debug("view_load_assessments called")
        try:
            data = self.r.json().get("safety_rating_data")
            logger.debug(f"Raw safety_rating_data exists: {data is not None}")
            if not data:
                logger.debug("No data found, returning empty list")
                return [], ""

            # Check for assessments in multiple possible keys:
            # 1. "assessments" (normalized format)
            # 2. domain-specific key from "assessment_key" (e.g., "asil_assessment", "sil_assessment")
            assessments = data.get("assessments", [])
            if not assessments:
                # Try domain-specific key
                assessment_key = data.get("assessment_key", "")
                if assessment_key:
                    assessments = data.get(assessment_key, [])
                    logger.debug(f"Found assessments under key '{assessment_key}'")

            logger.debug(f"Returning {len(assessments)} assessments")
            return assessments, ""
        except Exception as e:
            logger.error(f"view_load_assessments failed: {e}", exc_info=True)
            return None, f"Load failed: {e}"
    
    def view_load_physical(self, hazard_id) -> dict:
        p = self.get_physical(hazard_id)
        physical = {
            "physical_value": p.get("physical_value"),
            "impact_class": p.get("impact_class"),
            "harm_description": p.get("harm_description"),
        }
        return physical

    def view_save_physical_impacts_raw(self, physical_data: Any) -> tuple[bool, str, list[str]]:
        """Save physical impacts directly (no conversion)."""
        logger.debug(f"view_save_physical_impacts_raw called with type: {type(physical_data)}")
        try:
            if isinstance(physical_data, str):
                physical_json = physical_data
            else:
                physical_json = json.dumps(physical_data)
            logger.debug(f"Saving physical_json: {physical_json[:200] if len(physical_json) > 200 else physical_json}...")
            ids = self.model_save_physicals(physical_json)
            logger.info(f"Physical impacts saved successfully, ids: {ids}")
            return True, "", ids
        except Exception as e:
            logger.error(f"view_save_physical_impacts_raw failed: {e}", exc_info=True)
            return False, f"Save failed: {e}", []

    def view_save_physical_impacts(self, physical_list: list[dict]) -> tuple[bool, str, list[str]]:
        """Save physical impacts (converts UI format to DB format).

        Clears existing physical impacts first to handle deletions properly.
        """
        logger.debug(f"view_save_physical_impacts called with {len(physical_list)} items")
        try:
            # Clear existing physical impacts first to handle deletions
            self._clear_physicals_index()

            db_physicals = []
            for r in physical_list:
                db_physicals.append({
                    "hazard": r.get("hazard", ""),
                    "harm_description": r.get("harm_description", ""),
                    "physical_value": r.get("physical_value", ""),
                    "impact_class": r.get("impact_class", ""),
                })
            physical_json = json.dumps({"physical_hazards": db_physicals})
            logger.debug(f"Converted to DB format: {len(db_physicals)} items")
            ids = self.model_save_physicals(physical_json)
            logger.info(f"Physical impacts saved successfully, ids: {ids}")
            return True, "", ids
        except Exception as e:
            logger.error(f"view_save_physical_impacts failed: {e}", exc_info=True)
            return False, f"Save failed: {e}", []

    def view_load_physical_impacts(self) -> tuple[Optional[list[dict]], str]:
        """Load physical impacts."""
        logger.debug("view_load_physical_impacts called")
        try:
            physicals_json = self.model_load_physicals()
            logger.debug(f"Loaded physicals_json: {physicals_json[:200] if len(physicals_json) > 200 else physicals_json}")
            data = json.loads(physicals_json)
            result = data.get("physical_hazards", [])
            logger.debug(f"Returning {len(result)} physical impacts")
            return result, ""
        except Exception as e:
            logger.error(f"view_load_physical_impacts failed: {e}", exc_info=True)
            return None, f"Load failed: {e}"

    def view_get_physical_or_default(self, default: list = None) -> list:
        """Get physical impacts, returning default if not found."""
        logger.debug("view_get_physical_or_default called")
        data, err = self.view_load_physical_impacts()
        logger.debug(f"view_load_physical_impacts returned: data={data is not None}, err={err}")
        return data if data else (default or [])

    def view_get_physical_raw(self) -> dict:
        """Get physical impacts in DB format."""
        logger.debug("view_get_physical_raw called")
        try:
            physicals_json = self.model_load_physicals()
            result = json.loads(physicals_json)
            logger.debug(f"Returning raw physical data with {len(result.get('physical_hazards', []))} items")
            return result
        except Exception as e:
            logger.debug(f"view_get_physical_raw returning empty (exception: {e})")
            return {"physical_hazards": []}

    def view_save_failures_raw(self, failures_data: Any) -> tuple[bool, str, list[str]]:
        """Save failures directly (no conversion)."""
        logger.debug(f"view_save_failures_raw called with type: {type(failures_data)}")
        try:
            if isinstance(failures_data, str):
                failures_json = failures_data
            else:
                failures_json = json.dumps(failures_data)
            logger.debug(f"Saving failures_json: {failures_json[:200] if len(failures_json) > 200 else failures_json}...")
            ids = self.model_save_failures(failures_json)
            logger.info(f"Failures saved successfully, ids: {ids}")
            return True, "", ids
        except Exception as e:
            logger.error(f"view_save_failures_raw failed: {e}", exc_info=True)
            return False, f"Save failed: {e}", []

    def view_save_failures(self, failures_list: list[dict]) -> tuple[bool, str, list[str]]:
        """Save failures (converts UI format to DB format).

        Clears existing failures first to handle deletions properly.
        """
        logger.debug(f"view_save_failures called with {len(failures_list)} items")
        try:
            # Clear existing failures first to handle deletions
            self._clear_failures_index()

            db_failures = []
            for r in failures_list:
                person_aff_str = r.get("person_affected", "")
                person_aff_list = [p.strip() for p in person_aff_str.split(",") if p.strip()] if person_aff_str else []

                db_failures.append({
                    "actuator": r.get("actuator", ""),
                    "failure_mode": r.get("failure_mode", ""),
                    "failure_description": r.get("failure_description", ""),
                    "hazard": {
                        "description": r.get("hazard_description", ""),
                        "hazard_category": r.get("hazard_category", ""),
                        "person_affected": person_aff_list,
                        "importance_score": 0.0,
                    },
                })
            failures_json = json.dumps({"failures": db_failures})
            logger.debug(f"Converted to DB format: {len(db_failures)} items")
            ids = self.model_save_failures(failures_json)
            logger.info(f"Failures saved successfully, ids: {ids}")
            return True, "", ids
        except Exception as e:
            logger.error(f"view_save_failures failed: {e}", exc_info=True)
            return False, f"Save failed: {e}", []

    def view_load_failures(self) -> tuple[Optional[list[dict]], str]:
        """Load failures."""
        logger.debug("view_load_failures called")
        try:
            failures_json = self.model_load_failures()
            logger.debug(f"Loaded failures_json: {failures_json[:200] if len(failures_json) > 200 else failures_json}")
            data = json.loads(failures_json)
            result = data.get("failures", [])
            logger.debug(f"Returning {len(result)} failures")
            return result, ""
        except Exception as e:
            logger.error(f"view_load_failures failed: {e}", exc_info=True)
            return None, f"Load failed: {e}"

    def view_get_failures_or_default(self, default: list = None) -> list:
        """Get failures, returning default if not found."""
        logger.debug("view_get_failures_or_default called")
        data, err = self.view_load_failures()
        logger.debug(f"view_load_failures returned: data={data is not None}, err={err}")
        return data if data else (default or [])

    def view_get_failures_raw(self) -> dict:
        """Get failures in DB format."""
        logger.debug("view_get_failures_raw called")
        try:
            failures_json = self.model_load_failures()
            result = json.loads(failures_json)
            logger.debug(f"Returning raw failures with {len(result.get('failures', []))} items")
            return result
        except Exception as e:
            logger.debug(f"view_get_failures_raw returning empty (exception: {e})")
            return {"failures": []}
        
    
    def view_load_hazard_failure_modes(self, hazard_id) -> list[dict]:
        failure_ids = self.get_failures()

        failures = []
        for fid in failure_ids:
            f = self.get_failure(fid)
            if f["hazard_id"] == hazard_id:
                failure = self._get_json_view(f, "id", "actuator", "failure_description", "failure_mode")
                failures.append(failure)
        return failures

    def view_save_goals(self, goals_data: Any) -> tuple[bool, str, list[str]]:
        """Save safety goals.

        Clears existing goals first to handle deletions properly.
        """
        logger.debug(f"view_save_goals called with type: {type(goals_data)}")
        try:
            # Clear existing goals first to handle deletions
            self._clear_goals_index()

            if isinstance(goals_data, str):
                goals_data = json.loads(goals_data)
            logger.debug(f"Goals data keys: {goals_data.keys() if isinstance(goals_data, dict) else 'N/A'}")
            logger.debug(f"Goals count: {len(goals_data.get('safety_goals', [])) if isinstance(goals_data, dict) else 'N/A'}")
            goals_json = json.dumps(goals_data)
            ids = self.model_save_goals(goals_json)
            logger.info(f"Goals saved successfully, ids: {ids}")
            return True, "", ids
        except Exception as e:
            logger.error(f"view_save_goals failed: {e}", exc_info=True)
            return False, f"Save failed: {e}", []

    def view_load_goals(self) -> tuple[Optional[dict], str]:
        """Load safety goals."""
        logger.debug("view_load_goals called")
        try:
            goals_json = self.model_load_goals()
            logger.debug(f"Loaded goals_json: {goals_json[:200] if len(goals_json) > 200 else goals_json}")
            result = json.loads(goals_json)
            logger.debug(f"Returning goals with {len(result.get('safety_goals', []))} items")
            return result, ""
        except Exception as e:
            logger.error(f"view_load_goals failed: {e}", exc_info=True)
            return None, f"Load failed: {e}"

    def view_get_goals_or_default(self, default: dict = None) -> dict:
        """Get safety goals, returning default if not found."""
        logger.debug("view_get_goals_or_default called")
        data, err = self.view_load_goals()
        logger.debug(f"view_load_goals returned: data={data is not None}, err={err}")
        return data if data else (default or {})

    def view_get_goals_raw(self) -> dict:
        """Get safety goals in DB format."""
        logger.debug("view_get_goals_raw called")
        try:
            goals_json = self.model_load_goals()
            result = json.loads(goals_json)
            logger.debug(f"Returning raw goals with {len(result.get('safety_goals', []))} items")
            return result
        except Exception as e:
            logger.debug(f"view_get_goals_raw returning empty (exception: {e})")
            return {"safety_goals": []}
        
    def view_load_safety_goals(self, hazard_id) -> list[dict]:
        goal_ids = self.get_goals()

        goals = []
        for gid in goal_ids:
            g = self.get_goal(gid)
            if g["hazard_id"] == hazard_id:
                goal = self._get_json_view(g, "id", "goal_description")
                goals.append(goal)
        return goals

    def view_save_requirements(self, requirements_data: Any) -> tuple[bool, str, list[str]]:
        """Save safety requirements.

        Clears existing requirements first to handle deletions properly.
        """
        logger.debug(f"view_save_requirements called with type: {type(requirements_data)}")
        try:
            # Clear existing requirements first to handle deletions
            self._clear_requirements_index()

            if isinstance(requirements_data, str):
                requirements_data = json.loads(requirements_data)
            logger.debug(f"Requirements data keys: {requirements_data.keys() if isinstance(requirements_data, dict) else 'N/A'}")
            logger.debug(f"Requirements count: {len(requirements_data.get('safety_requirements', [])) if isinstance(requirements_data, dict) else 'N/A'}")
            reqs_json = json.dumps(requirements_data)
            ids = self.model_save_requirements(reqs_json)
            logger.info(f"Requirements saved successfully, ids: {ids}")
            return True, "", ids
        except Exception as e:
            logger.error(f"view_save_requirements failed: {e}", exc_info=True)
            return False, f"Save failed: {e}", []

    def view_load_requirements(self) -> tuple[Optional[dict], str]:
        """Load safety requirements."""
        logger.debug("view_load_requirements called")
        try:
            reqs_json = self.model_load_requirements()
            logger.debug(f"Loaded reqs_json: {reqs_json[:200] if len(reqs_json) > 200 else reqs_json}")
            result = json.loads(reqs_json)
            logger.debug(f"Returning requirements with {len(result.get('safety_requirements', []))} items")
            return result, ""
        except Exception as e:
            logger.error(f"view_load_requirements failed: {e}", exc_info=True)
            return None, f"Load failed: {e}"

    def view_get_requirements_or_default(self, default: dict = None) -> dict:
        """Get safety requirements, returning default if not found."""
        logger.debug("view_get_requirements_or_default called")
        data, err = self.view_load_requirements()
        logger.debug(f"view_load_requirements returned: data={data is not None}, err={err}")
        return data if data else (default or {})

    def view_get_requirements_raw(self) -> dict:
        """Get safety requirements in DB format."""
        logger.debug("view_get_requirements_raw called")
        try:
            reqs_json = self.model_load_requirements()
            result = json.loads(reqs_json)
            logger.debug(f"Returning raw requirements with {len(result.get('safety_requirements', []))} items")
            return result
        except Exception as e:
            logger.debug(f"view_get_requirements_raw returning empty (exception: {e})")
            return {"safety_requirements": []}
        
    
    def view_load_safety_requirements(self, safety_goal_id) -> list[dict]:
        requirements_ids = self.get_requirements()

        requirements = []
        for rid in requirements_ids:
            r = self.get_requirement(rid)
            if safety_goal_id in r["safety_goal"]:
                req = self._get_json_view(r, "id", "description", "allocation")
                requirements.append(req)
        return requirements


    def view_clear_all_data(self) -> tuple[bool, str]:
        """Clear all data from the database."""
        try:
            for hazard_id in self.get_hazards():
                self.delete_hazard(hazard_id)

            for assessment_id in self.get_assessments():
                self.delete_assessment(assessment_id)

            for physical_id in self.get_physicals():
                self.delete_physical(physical_id)

            for failure_id in self.get_failures():
                self.delete_failure(failure_id)

            for goal_id in self.get_goals():
                self.delete_goal(goal_id)

            for req_id in self.get_requirements():
                self.delete_requirement(req_id)

            self.r.delete("system")
            self.r.delete("safety_rating_data")

            return True, ""
        except Exception as e:
            return False, f"Clear failed: {e}"

    def view_export_all_to_files(self, output_dir: str = "outputs") -> tuple[bool, str]:
        """Export all database data to JSON files."""
        try:
            os.makedirs(output_dir, exist_ok=True)

            # Export system
            system, _ = self.view_load_system()
            if system:
                with open(os.path.join(output_dir, "step1_system.json"), "w") as f:
                    json.dump(system, f, indent=2)

            # Export hazards
            hazards_raw = self.view_get_hazards_raw()
            if hazards_raw.get("hazard_list"):
                with open(os.path.join(output_dir, "step2_hazards.json"), "w") as f:
                    json.dump(hazards_raw, f, indent=2)

            # Export safety rating
            assessments, _ = self.view_load_assessments()
            if assessments:
                rating_meta = self.view_load_safety_rating_meta()
                rating_data = {**rating_meta, "assessments": assessments}
                with open(os.path.join(output_dir, "step3_safety_rating.json"), "w") as f:
                    json.dump(rating_data, f, indent=2)

            # Export physical impacts
            physicals_raw = self.view_get_physical_raw()
            if physicals_raw.get("physical_hazards"):
                with open(os.path.join(output_dir, "step4_physical_impacts.json"), "w") as f:
                    json.dump(physicals_raw, f, indent=2)

            # Export failures
            failures_raw = self.view_get_failures_raw()
            if failures_raw.get("failures"):
                with open(os.path.join(output_dir, "step5_failure_modes.json"), "w") as f:
                    json.dump(failures_raw, f, indent=2)

            # Export goals
            goals_raw = self.view_get_goals_raw()
            if goals_raw.get("safety_goals"):
                with open(os.path.join(output_dir, "step7_safety_goals.json"), "w") as f:
                    json.dump(goals_raw, f, indent=2)

            # Export requirements
            reqs_raw = self.view_get_requirements_raw()
            if reqs_raw.get("safety_requirements"):
                with open(os.path.join(output_dir, "step7_safety_requirements.json"), "w") as f:
                    json.dump(reqs_raw, f, indent=2)

            return True, ""
        except Exception as e:
            return False, f"Export failed: {e}"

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