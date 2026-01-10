import json
from typing import List, Dict

from .base import SafetyRatingStrategy
from src.config.JSON_schemas import DalDeterminationOutput
from src.config.prompts import DAL_SYSTEM_PROMPT, DAL_USER_PROMPT


class DALStrategy(SafetyRatingStrategy):
    """DAL rating strategy for aerospace systems (DO-178C / ARP 4754A).

    DAL (Design Assurance Level) is determined by the failure condition classification:
    - Catastrophic -> DAL A
    - Hazardous -> DAL B
    - Major -> DAL C
    - Minor -> DAL D
    - No Effect -> DAL E

    Used for aircraft systems, avionics, UAVs, and spacecraft.
    """

    # Direct mapping from failure condition to DAL
    DAL_MAPPING = {
        "Catastrophic": "DAL A",
        "Hazardous": "DAL B",
        "Major": "DAL C",
        "Minor": "DAL D",
        "No Effect": "DAL E",
    }

    @property
    def standard_name(self) -> str:
        return "DO-178C / ARP 4754A (DAL)"

    @property
    def standard_code(self) -> str:
        return "DAL"

    @property
    def domain(self) -> str:
        return "Aerospace / Aviation"

    @property
    def levels(self) -> List[str]:
        return ["DAL E", "DAL D", "DAL C", "DAL B", "DAL A"]

    @property
    def parameters(self) -> List[str]:
        return ["failure_condition"]

    @property
    def assessment_key(self) -> str:
        return "dal_assessment"

    @property
    def rating_field(self) -> str:
        return "dal"

    def get_system_prompt(self) -> str:
        return DAL_SYSTEM_PROMPT

    def get_user_prompt(self, system: str, hazards: List[Dict]) -> str:
        hazards_text = json.dumps(hazards, indent=2)
        return DAL_USER_PROMPT.format(system=system, hazards=hazards_text)

    def get_schema(self):
        return DalDeterminationOutput

    def calculate_rating(self, failure_condition: str) -> str:
        """Calculate DAL from failure condition classification."""
        return self.DAL_MAPPING.get(failure_condition, "DAL E")