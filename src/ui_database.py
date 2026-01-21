"""
UI Database Service - Database integration layer for the HARA UI.

This module provides:
- DatabaseService: Service layer for UI-database interaction using in-memory Redis (fakeredis)
- Converter functions: Convert UI format data to database format
"""

import json
import os
from typing import Any, Optional

import fakeredis

from src.database import SafetyDataManager


# =============================================================================
# Converter Functions: UI format -> Database format
# =============================================================================

def convert_hazards_to_db_format(hazards_list: list[dict]) -> str:
    """Convert hazards from UI format to database JSON format.

    UI format has person_affected as comma-separated string.
    DB format has person_affected as list.
    """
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
    return json.dumps({"hazard_list": db_hazards})


def convert_goals_to_db_format(goals_list: list[dict]) -> str:
    """Convert safety goals from UI format to database JSON format."""
    db_goals = []
    for row in goals_list:
        person_aff_str = row.get("person_affected", "")
        person_aff_list = [p.strip() for p in person_aff_str.split(",") if p.strip()] if person_aff_str else []

        db_goals.append({
            "hazard": {
                "description": row.get("hazard_description", ""),
                "hazard_category": row.get("hazard_category", ""),
                "person_affected": person_aff_list,
                "importance_score": 0.0,
            },
            "goal_description": row.get("goal_description", ""),
        })
    return json.dumps({"safety_goals": db_goals})


def convert_requirements_to_db_format(reqs_list: list[dict]) -> str:
    """Convert safety requirements from UI format to database JSON format."""
    db_reqs = []
    for row in reqs_list:
        sg_str = row.get("safety_goal", "")
        safety_goals = [g.strip() for g in sg_str.split(";") if g.strip()]

        alloc_str = row.get("allocation", "")
        allocations = [a.strip() for a in alloc_str.split(",") if a.strip()]

        db_reqs.append({
            "description": row.get("description", ""),
            "safety_goal": safety_goals,
            "allocation": allocations,
        })
    return json.dumps({"safety_requirements": db_reqs})


def convert_failures_to_db_format(failures_list: list[dict]) -> str:
    """Convert failures from UI format to database JSON format."""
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
    return json.dumps({"failures": db_failures})


def convert_physicals_to_db_format(physicals_list: list[dict]) -> str:
    """Convert physical impacts from UI format to database JSON format."""
    db_physicals = []
    for r in physicals_list:
        db_physicals.append({
            "hazard": r.get("hazard", ""),
            "harm_description": r.get("harm_description", ""),
            "physical_value": r.get("physical_value", ""),
            "impact_class": r.get("impact_class", ""),
        })
    return json.dumps({"physical_hazards": db_physicals})


# =============================================================================
# Database Service
# =============================================================================

class DatabaseService:
    """
    Service layer for UI-database interaction using in-memory Redis (fakeredis).
    Uses SafetyDataManager directly for data persistence.
    """

    def __init__(self):
        self._redis_client = fakeredis.FakeRedis(decode_responses=True)
        self._manager = SafetyDataManager(self._redis_client)

    # =========================================================================
    # System Operations
    # =========================================================================

    def save_system_raw(self, system_data: Any) -> tuple[bool, str]:
        """Save system definition to database directly (no conversion).

        Use this for generation and import - data is already in DB format.
        """
        try:
            if isinstance(system_data, str):
                system_json = system_data
            else:
                system_json = json.dumps(system_data)
            self._manager.model_save_system(system_json)
            return True, ""
        except Exception as e:
            return False, f"Save failed: {e}"

    def save_system(self, system_data: dict) -> tuple[bool, str]:
        """Save system definition to database (for editing - data already in correct format)."""
        return self.save_system_raw(system_data)

    def load_system(self) -> tuple[Optional[dict], str]:
        """Load system definition from database."""
        try:
            system_json = self._manager.model_load_system()
            return json.loads(system_json), ""
        except KeyError:
            return None, "No system found in database"
        except Exception as e:
            return None, f"Load failed: {e}"

    def get_system_or_default(self, default: dict = None) -> dict:
        """Get system from database, returning default if not found."""
        data, _ = self.load_system()
        return data if data else (default or {})

    # =========================================================================
    # Hazards Operations
    # =========================================================================

    def save_hazards_raw(self, hazards_data: Any) -> tuple[bool, str, list[str]]:
        """Save hazards to database directly (no conversion).

        Use this for generation and import - data is already in DB format.
        Expects: {"hazard_list": [...]} or JSON string in that format.
        """
        try:
            if isinstance(hazards_data, str):
                hazards_json = hazards_data
            else:
                hazards_json = json.dumps(hazards_data)
            ids = self._manager.model_save_hazards(hazards_json)
            return True, "", ids
        except Exception as e:
            return False, f"Save failed: {e}", []

    def save_hazards(self, hazards_list: list[dict]) -> tuple[bool, str, list[str]]:
        """Save hazards to database (for editing - converts UI format to DB format).

        UI format has person_affected as comma-separated string.
        """
        try:
            hazards_json = convert_hazards_to_db_format(hazards_list)
            ids = self._manager.model_save_hazards(hazards_json)
            return True, "", ids
        except Exception as e:
            return False, f"Save failed: {e}", []

    def load_hazards(self) -> tuple[Optional[list[dict]], str]:
        """Load all hazards from database."""
        try:
            hazards_json = self._manager.model_load_hazards()
            data = json.loads(hazards_json)
            hazards = data.get("hazard_list", [])

            # Convert DB format to UI format (person_affected: list -> string)
            ui_hazards = []
            for h in hazards:
                person_affected = h.get("person_affected", [])
                if isinstance(person_affected, list):
                    person_affected = ", ".join(person_affected)

                ui_hazards.append({
                    "hazard_id": h.get("hazard_id", ""),
                    "description": h.get("description", ""),
                    "hazard_category": h.get("hazard_category", ""),
                    "person_affected": person_affected,
                })

            return ui_hazards, ""
        except Exception as e:
            return None, f"Load failed: {e}"

    def get_hazards_or_default(self, default: list = None) -> list:
        """Get hazards from database in UI format, returning default if not found."""
        data, _ = self.load_hazards()
        return data if data else (default or [])

    def get_hazards_raw(self) -> dict:
        """Get hazards from database in DB format (no conversion).

        Returns: {"hazard_list": [...]} or empty dict if not found.
        """
        try:
            hazards_json = self._manager.model_load_hazards()
            return json.loads(hazards_json)
        except Exception:
            return {"hazard_list": []}

    # =========================================================================
    # Safety Rating / Assessments Operations
    # =========================================================================

    def save_assessments_raw(self, rating_data: Any) -> tuple[bool, str, list[str]]:
        """Save safety rating data to database directly (no conversion).

        Use this for generation and import - data is already in DB format.
        """
        try:
            if isinstance(rating_data, str):
                rating_data = json.loads(rating_data)
            self._redis_client.json().set("safety_rating_data", "$", rating_data)
            return True, "", []
        except Exception as e:
            return False, f"Save failed: {e}", []

    def save_assessments(self, rating_data: dict) -> tuple[bool, str, list[str]]:
        """Save safety rating data to database (for editing)."""
        return self.save_assessments_raw(rating_data)

    def load_safety_rating_meta(self) -> dict:
        """Load safety rating metadata from database."""
        try:
            data = self._redis_client.json().get("safety_rating_data")
            if not data:
                return {}
            return {
                "standard": data.get("standard", ""),
                "standard_code": data.get("standard_code", ""),
                "domain": data.get("domain", ""),
                "assessment_key": data.get("assessment_key", ""),
                "rating_field": data.get("rating_field", ""),
            }
        except Exception:
            return {}

    def load_assessments(self) -> tuple[Optional[list[dict]], str]:
        """Load all assessments from database."""
        try:
            data = self._redis_client.json().get("safety_rating_data")
            if not data:
                return [], ""
            return data.get("assessments", []), ""
        except Exception as e:
            return None, f"Load failed: {e}"

    # =========================================================================
    # Physical Impacts Operations
    # =========================================================================

    def save_physical_impacts_raw(self, physical_data: Any) -> tuple[bool, str, list[str]]:
        """Save physical impacts to database directly (no conversion).

        Use this for generation and import - data is already in DB format.
        Expects: {"physical_hazards": [...]} or JSON string in that format.
        """
        try:
            if isinstance(physical_data, str):
                physical_json = physical_data
            else:
                physical_json = json.dumps(physical_data)
            ids = self._manager.model_save_physicals(physical_json)
            return True, "", ids
        except Exception as e:
            return False, f"Save failed: {e}", []

    def save_physical_impacts(self, physical_list: list[dict]) -> tuple[bool, str, list[str]]:
        """Save physical impacts to database (for editing - converts UI format to DB format)."""
        try:
            physical_json = convert_physicals_to_db_format(physical_list)
            ids = self._manager.model_save_physicals(physical_json)
            return True, "", ids
        except Exception as e:
            return False, f"Save failed: {e}", []

    def load_physical_impacts(self) -> tuple[Optional[list[dict]], str]:
        """Load physical impacts from database."""
        try:
            physicals_json = self._manager.model_load_physicals()
            data = json.loads(physicals_json)
            return data.get("physical_hazards", []), ""
        except Exception as e:
            return None, f"Load failed: {e}"

    def get_physical_or_default(self, default: list = None) -> list:
        """Get physical impacts from database in UI format, returning default if not found."""
        data, _ = self.load_physical_impacts()
        return data if data else (default or [])

    def get_physical_raw(self) -> dict:
        """Get physical impacts from database in DB format (no conversion).

        Returns: {"physical_hazards": [...]} or empty dict if not found.
        """
        try:
            physicals_json = self._manager.model_load_physicals()
            return json.loads(physicals_json)
        except Exception:
            return {"physical_hazards": []}

    # =========================================================================
    # Failure Modes Operations
    # =========================================================================

    def save_failures_raw(self, failures_data: Any) -> tuple[bool, str, list[str]]:
        """Save failure modes to database directly (no conversion).

        Use this for generation and import - data is already in DB format.
        Expects: {"failures": [...]} or JSON string in that format.
        """
        try:
            if isinstance(failures_data, str):
                failures_json = failures_data
            else:
                failures_json = json.dumps(failures_data)
            ids = self._manager.model_save_failures(failures_json)
            return True, "", ids
        except Exception as e:
            return False, f"Save failed: {e}", []

    def save_failures(self, failures_list: list[dict]) -> tuple[bool, str, list[str]]:
        """Save failure modes to database (for editing - converts UI format to DB format)."""
        try:
            failures_json = convert_failures_to_db_format(failures_list)
            ids = self._manager.model_save_failures(failures_json)
            return True, "", ids
        except Exception as e:
            return False, f"Save failed: {e}", []

    def load_failures(self) -> tuple[Optional[list[dict]], str]:
        """Load failure modes from database."""
        try:
            failures_json = self._manager.model_load_failures()
            data = json.loads(failures_json)
            return data.get("failures", []), ""
        except Exception as e:
            return None, f"Load failed: {e}"

    def get_failures_or_default(self, default: list = None) -> list:
        """Get failures from database in UI format, returning default if not found."""
        data, _ = self.load_failures()
        return data if data else (default or [])

    def get_failures_raw(self) -> dict:
        """Get failures from database in DB format (no conversion).

        Returns: {"failures": [...]} or empty dict if not found.
        """
        try:
            failures_json = self._manager.model_load_failures()
            return json.loads(failures_json)
        except Exception:
            return {"failures": []}

    # =========================================================================
    # Safety Goals Operations
    # =========================================================================

    def save_goals(self, goals_data: Any) -> tuple[bool, str, list[str]]:
        """Save safety goals to database."""
        try:
            if isinstance(goals_data, str):
                goals_data = json.loads(goals_data)

            goals_json = json.dumps(goals_data)
            ids = self._manager.model_save_goals(goals_json)
            return True, "", ids
        except Exception as e:
            return False, f"Save failed: {e}", []

    def load_goals(self) -> tuple[Optional[dict], str]:
        """Load safety goals from database."""
        try:
            goals_json = self._manager.model_load_goals()
            return json.loads(goals_json), ""
        except Exception as e:
            return None, f"Load failed: {e}"

    def get_goals_or_default(self, default: dict = None) -> dict:
        """Get safety goals from database, returning default if not found."""
        data, _ = self.load_goals()
        return data if data else (default or {})

    # =========================================================================
    # Safety Requirements Operations
    # =========================================================================

    def save_requirements(self, requirements_data: Any) -> tuple[bool, str, list[str]]:
        """Save safety requirements to database."""
        try:
            if isinstance(requirements_data, str):
                requirements_data = json.loads(requirements_data)

            reqs_json = json.dumps(requirements_data)
            ids = self._manager.model_save_requirements(reqs_json)
            return True, "", ids
        except Exception as e:
            return False, f"Save failed: {e}", []

    def load_requirements(self) -> tuple[Optional[dict], str]:
        """Load safety requirements from database."""
        try:
            reqs_json = self._manager.model_load_requirements()
            return json.loads(reqs_json), ""
        except Exception as e:
            return None, f"Load failed: {e}"

    def get_requirements_or_default(self, default: dict = None) -> dict:
        """Get safety requirements from database, returning default if not found."""
        data, _ = self.load_requirements()
        return data if data else (default or {})

    # =========================================================================
    # Bulk Operations
    # =========================================================================

    def clear_all_data(self) -> tuple[bool, str]:
        """Clear all data from the database."""
        try:
            for hazard_id in self._manager.get_hazards():
                self._manager.delete_hazard(hazard_id)

            for assessment_id in self._manager.get_assessments():
                self._manager.delete_assessment(assessment_id)

            for physical_id in self._manager.get_physicals():
                self._manager.delete_physical(physical_id)

            for failure_id in self._manager.get_failures():
                self._manager.delete_failure(failure_id)

            for goal_id in self._manager.get_goals():
                self._manager.delete_goal(goal_id)

            for req_id in self._manager.get_requirements():
                self._manager.delete_requirement(req_id)

            self._redis_client.delete("system")
            self._redis_client.delete("safety_rating_data")

            return True, ""
        except Exception as e:
            return False, f"Clear failed: {e}"

    def export_all_to_files(self, output_dir: str = "outputs") -> tuple[bool, str]:
        """Export all database data to JSON files for backup."""
        try:
            os.makedirs(output_dir, exist_ok=True)

            # Export system
            system, _ = self.load_system()
            if system:
                with open(os.path.join(output_dir, "step1_system.json"), "w") as f:
                    json.dump(system, f, indent=2)

            # Export hazards
            hazards, _ = self.load_hazards()
            if hazards:
                with open(os.path.join(output_dir, "step2_hazards.json"), "w") as f:
                    json.dump({"hazard_list": hazards}, f, indent=2)

            # Export safety rating
            assessments, _ = self.load_assessments()
            if assessments:
                rating_meta = self.load_safety_rating_meta()
                rating_data = {**rating_meta, "assessments": assessments}
                with open(os.path.join(output_dir, "step3_safety_rating.json"), "w") as f:
                    json.dump(rating_data, f, indent=2)

            # Export physical impacts
            physicals, _ = self.load_physical_impacts()
            if physicals:
                with open(os.path.join(output_dir, "step4_physical_impacts.json"), "w") as f:
                    json.dump({"physical_hazards": physicals}, f, indent=2)

            # Export failures
            failures, _ = self.load_failures()
            if failures:
                with open(os.path.join(output_dir, "step5_failure_modes.json"), "w") as f:
                    json.dump({"failures": failures}, f, indent=2)

            # Export goals
            goals, _ = self.load_goals()
            if goals:
                with open(os.path.join(output_dir, "step7_safety_goals.json"), "w") as f:
                    json.dump(goals, f, indent=2)

            # Export requirements
            reqs, _ = self.load_requirements()
            if reqs:
                with open(os.path.join(output_dir, "step7_safety_requirements.json"), "w") as f:
                    json.dump(reqs, f, indent=2)

            return True, ""
        except Exception as e:
            return False, f"Export failed: {e}"


def get_db_service() -> DatabaseService:
    """Get a new database service instance.

    Note: In the UI, this is wrapped with @st.cache_resource to cache the instance.
    """
    return DatabaseService()
