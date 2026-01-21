"""
UI Data Service - Bridge between Streamlit UI and SafetyDataManager.

This module provides a clean interface for the UI to interact with the database,
using the existing SafetyDataManager which requires RedisJSON.
"""

import json
import os
from typing import Any, Optional

import redis

from src.database import SafetyDataManager


class UIDataService:
    """
    Service layer for UI-database interaction.

    Wraps SafetyDataManager and handles:
    - Redis connection management with automatic reconnection
    - Data format conversion between UI formats and database models
    - Graceful fallback when database is unavailable
    """

    _instance: Optional['UIDataService'] = None
    _redis_client: Optional[redis.Redis] = None
    _manager: Optional[SafetyDataManager] = None

    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self.redis_url = redis_url
        self._connect()

    @classmethod
    def get_instance(cls, redis_url: str = "redis://localhost:6379") -> 'UIDataService':
        """Get or create singleton instance."""
        if cls._instance is None:
            cls._instance = cls(redis_url)
        return cls._instance

    def _connect(self) -> bool:
        """Establish Redis connection."""
        try:
            self._redis_client = redis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
            )
            self._redis_client.ping()
            self._manager = SafetyDataManager(self._redis_client)
            return True
        except (redis.ConnectionError, redis.TimeoutError) as e:
            print(f"[UIDataService] Redis connection failed: {e}")
            self._redis_client = None
            self._manager = None
            return False

    def is_connected(self) -> bool:
        """Check if database is available."""
        if self._redis_client is None:
            return False
        try:
            self._redis_client.ping()
            return True
        except (redis.ConnectionError, redis.TimeoutError):
            return False

    def reconnect(self) -> bool:
        """Attempt to reconnect to database."""
        return self._connect()

    # =========================================================================
    # System Operations
    # =========================================================================

    def save_system(self, system_data: dict) -> tuple[bool, str]:
        """Save system definition to database."""
        if not self.is_connected():
            return False, "Database not connected"

        try:
            system_json = json.dumps(system_data)
            self._manager.model_save_system(system_json)
            return True, ""
        except Exception as e:
            return False, f"Save failed: {e}"

    def load_system(self) -> tuple[Optional[dict], str]:
        """Load system definition from database."""
        if not self.is_connected():
            return None, "Database not connected"

        try:
            system_json = self._manager.model_load_system()
            return json.loads(system_json), ""
        except KeyError:
            return None, "No system found in database"
        except Exception as e:
            return None, f"Load failed: {e}"

    # =========================================================================
    # Hazards Operations
    # =========================================================================

    @staticmethod
    def _convert_hazard_for_db(hazard: dict) -> dict:
        """Convert hazard from UI format to DB format."""
        person_affected = hazard.get("person_affected", "")
        if isinstance(person_affected, str):
            if person_affected.strip():
                person_affected = [p.strip() for p in person_affected.split(",") if p.strip()]
            else:
                person_affected = ["Unknown"]
        elif not person_affected:
            person_affected = ["Unknown"]

        return {
            "description": hazard.get("description", ""),
            "hazard_category": hazard.get("hazard_category", ""),
            "person_affected": person_affected,
            "importance_score": hazard.get("importance_score", 0.5),
        }

    @staticmethod
    def _ensure_list(value: Any) -> list:
        """Ensure value is a list, converting from string if needed."""
        if isinstance(value, list):
            return value
        if isinstance(value, str) and value.strip():
            return [v.strip() for v in value.split(",") if v.strip()]
        return []

    def save_hazards(self, hazards_list: list[dict]) -> tuple[bool, str, list[str]]:
        """Save hazards to database."""
        if not self.is_connected():
            return False, "Database not connected", []

        try:
            # Convert UI format to database format
            db_hazards = [self._convert_hazard_for_db(h) for h in hazards_list]
            hazards_json = json.dumps({"hazard_list": db_hazards})
            ids = self._manager.model_save_hazards(hazards_json)
            return True, "", ids
        except Exception as e:
            return False, f"Save failed: {e}", []

    def load_hazards(self) -> tuple[Optional[list[dict]], str]:
        """Load all hazards from database."""
        if not self.is_connected():
            return None, "Database not connected"

        try:
            hazards_json = self._manager.model_load_hazards()
            data = json.loads(hazards_json)
            hazards = data.get("hazard_list", [])

            # Convert DB format to UI format
            # DB has person_affected as list, UI expects string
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

    # =========================================================================
    # Safety Rating / Assessments Operations
    # =========================================================================

    def save_assessments(self, rating_data: dict) -> tuple[bool, str, list[str]]:
        """Save safety rating data directly to database (simplified approach).

        Stores the entire rating_data as a single JSON document, preserving
        the original structure including hazard_description.
        """
        if not self.is_connected():
            return False, "Database not connected", []

        try:
            # Store the complete rating data directly (no complex transformations)
            # This preserves hazard_description and all other fields as-is
            self._redis_client.json().set("safety_rating_data", "$", rating_data)
            return True, "", []
        except Exception as e:
            return False, f"Save failed: {e}", []

    def load_safety_rating_meta(self) -> dict:
        """Load safety rating metadata from database."""
        if not self.is_connected():
            return {}
        try:
            data = self._redis_client.json().get("safety_rating_data")
            if not data:
                return {}
            # Extract metadata from the stored data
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
        """Load all assessments from database (simplified approach).

        Loads directly from the stored JSON document, preserving
        hazard_description exactly as it was saved.
        """
        if not self.is_connected():
            return None, "Database not connected"

        try:
            data = self._redis_client.json().get("safety_rating_data")
            if not data:
                return [], ""

            assessments = data.get("assessments", [])
            return assessments, ""
        except Exception as e:
            return None, f"Load failed: {e}"

    # =========================================================================
    # Physical Impacts Operations
    # =========================================================================

    def save_physical_impacts(self, physical_list: list[dict]) -> tuple[bool, str, list[str]]:
        """Save physical impacts directly to database (simplified approach)."""
        if not self.is_connected():
            return False, "Database not connected", []

        try:
            # Store directly without Pydantic validation
            # This preserves all fields as-is
            self._redis_client.json().set("physical_impacts_data", "$", {"physical_hazards": physical_list})
            return True, "", []
        except Exception as e:
            return False, f"Save failed: {e}", []

    def load_physical_impacts(self) -> tuple[Optional[list[dict]], str]:
        """Load physical impacts directly from database."""
        if not self.is_connected():
            return None, "Database not connected"

        try:
            data = self._redis_client.json().get("physical_impacts_data")
            if not data:
                return [], ""
            return data.get("physical_hazards", []), ""
        except Exception as e:
            return None, f"Load failed: {e}"

    # =========================================================================
    # Failure Modes Operations
    # =========================================================================

    def save_failures(self, failures_list: list[dict]) -> tuple[bool, str, list[str]]:
        """Save failure modes directly to database (simplified approach)."""
        if not self.is_connected():
            return False, "Database not connected", []

        try:
            self._redis_client.json().set("failures_data", "$", {"failures": failures_list})
            return True, "", []
        except Exception as e:
            return False, f"Save failed: {e}", []

    def load_failures(self) -> tuple[Optional[list[dict]], str]:
        """Load failure modes directly from database."""
        if not self.is_connected():
            return None, "Database not connected"

        try:
            data = self._redis_client.json().get("failures_data")
            if not data:
                return [], ""

            failures = data.get("failures", [])
            return failures, ""
        except Exception as e:
            return None, f"Load failed: {e}"

    # =========================================================================
    # Safety Goals Operations
    # =========================================================================

    def save_goals(self, goals_data: Any) -> tuple[bool, str, list[str]]:
        """Save safety goals directly to database (simplified approach).

        Stores the entire goals_data as a single JSON document, preserving
        the original structure with nested hazards.
        """
        if not self.is_connected():
            return False, "Database not connected", []

        try:
            if isinstance(goals_data, str):
                goals_data = json.loads(goals_data)

            # Store the complete goals data directly (no complex hazard lookups)
            self._redis_client.json().set("safety_goals_data", "$", goals_data)
            return True, "", []
        except Exception as e:
            return False, f"Save failed: {e}", []

    def load_goals(self) -> tuple[Optional[dict], str]:
        """Load safety goals directly from database."""
        if not self.is_connected():
            return None, "Database not connected"

        try:
            data = self._redis_client.json().get("safety_goals_data")
            if not data:
                return {}, ""
            return data, ""
        except Exception as e:
            return None, f"Load failed: {e}"

    # =========================================================================
    # Safety Requirements Operations
    # =========================================================================

    def save_requirements(self, requirements_data: Any) -> tuple[bool, str, list[str]]:
        """Save safety requirements directly to database (simplified approach).

        Stores the entire requirements_data as a single JSON document, preserving
        the original structure without complex goal lookups.
        """
        if not self.is_connected():
            return False, "Database not connected", []

        try:
            if isinstance(requirements_data, str):
                requirements_data = json.loads(requirements_data)

            # Store the complete requirements data directly
            self._redis_client.json().set("safety_requirements_data", "$", requirements_data)
            return True, "", []
        except Exception as e:
            return False, f"Save failed: {e}", []

    def load_requirements(self) -> tuple[Optional[dict], str]:
        """Load safety requirements directly from database."""
        if not self.is_connected():
            return None, "Database not connected"

        try:
            data = self._redis_client.json().get("safety_requirements_data")
            if not data:
                return {}, ""
            return data, ""
        except Exception as e:
            return None, f"Load failed: {e}"

    # =========================================================================
    # Bulk Operations
    # =========================================================================

    def clear_all_data(self) -> tuple[bool, str]:
        """Clear all data from the database."""
        if not self.is_connected():
            return False, "Database not connected"

        try:
            # Delete all indexed items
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

            # Delete system
            self._redis_client.delete("system")

            # Delete simplified storage keys
            self._redis_client.delete("safety_rating_data")
            self._redis_client.delete("physical_impacts_data")
            self._redis_client.delete("failures_data")
            self._redis_client.delete("safety_goals_data")
            self._redis_client.delete("safety_requirements_data")
            # Also delete old keys for backwards compatibility
            self._redis_client.delete("safety_rating_meta")

            return True, ""
        except Exception as e:
            return False, f"Clear failed: {e}"

    def export_all_to_files(self, output_dir: str = "outputs") -> tuple[bool, str]:
        """Export all database data to JSON files for backup."""
        if not self.is_connected():
            return False, "Database not connected"

        try:
            os.makedirs(output_dir, exist_ok=True)

            # Export system
            system, err = self.load_system()
            if system:
                with open(os.path.join(output_dir, "step1_system.json"), "w") as f:
                    json.dump(system, f, indent=2)

            # Export hazards
            hazards, err = self.load_hazards()
            if hazards:
                with open(os.path.join(output_dir, "step2_hazards.json"), "w") as f:
                    json.dump({"hazard_list": hazards}, f, indent=2)

            # Export safety rating (complete data with metadata)
            assessments, err = self.load_assessments()
            if assessments:
                rating_meta = self.load_safety_rating_meta()
                rating_data = {**rating_meta, "assessments": assessments}
                with open(os.path.join(output_dir, "step3_safety_rating.json"), "w") as f:
                    json.dump(rating_data, f, indent=2)

            # Export physical impacts
            physicals, err = self.load_physical_impacts()
            if physicals:
                with open(os.path.join(output_dir, "step4_physical_impacts.json"), "w") as f:
                    json.dump({"physical_hazards": physicals}, f, indent=2)

            # Export failures
            failures, err = self.load_failures()
            if failures:
                with open(os.path.join(output_dir, "step5_failure_modes.json"), "w") as f:
                    json.dump({"failures": failures}, f, indent=2)

            # Export goals
            goals, err = self.load_goals()
            if goals:
                with open(os.path.join(output_dir, "step7_safety_goals.json"), "w") as f:
                    json.dump(goals, f, indent=2)

            # Export requirements
            reqs, err = self.load_requirements()
            if reqs:
                with open(os.path.join(output_dir, "step7_safety_requirements.json"), "w") as f:
                    json.dump(reqs, f, indent=2)

            return True, ""
        except Exception as e:
            return False, f"Export failed: {e}"


    # =========================================================================
    # Convenience getters with defaults (for database-only UI)
    # =========================================================================

    def get_system_or_default(self, default: dict = None) -> dict:
        """Get system from database, returning default if not found."""
        data, _ = self.load_system()
        return data if data else (default or {})

    def get_hazards_or_default(self, default: list = None) -> list:
        """Get hazards from database, returning default if not found."""
        data, _ = self.load_hazards()
        return data if data else (default or [])

    def get_physical_or_default(self, default: list = None) -> list:
        """Get physical impacts from database, returning default if not found."""
        data, _ = self.load_physical_impacts()
        return data if data else (default or [])

    def get_failures_or_default(self, default: list = None) -> list:
        """Get failures from database, returning default if not found."""
        data, _ = self.load_failures()
        return data if data else (default or [])

    def get_goals_or_default(self, default: dict = None) -> dict:
        """Get safety goals from database, returning default if not found."""
        data, _ = self.load_goals()
        return data if data else (default or {})

    def get_requirements_or_default(self, default: dict = None) -> dict:
        """Get safety requirements from database, returning default if not found."""
        data, _ = self.load_requirements()
        return data if data else (default or {})


# Convenience function for getting service in Streamlit
def get_data_service() -> UIDataService:
    """Get the singleton UIDataService instance."""
    return UIDataService.get_instance()
