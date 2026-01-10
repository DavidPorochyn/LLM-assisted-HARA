import json
from typing import List, Dict

from .base import SafetyRatingStrategy
from src.config.JSON_schemas import MedicalDeterminationOutput
from src.config.prompts import MEDICAL_SYSTEM_PROMPT, MEDICAL_USER_PROMPT


class MedicalSafetyStrategy(SafetyRatingStrategy):
    """Safety classification for medical device software (IEC 62304).

    Classification is determined by:
    - Harm Severity: Potential harm from software failure
    - Software Contribution: How software contributes to hazard

    Levels: Class A (no injury), Class B (non-serious injury), Class C (death/serious injury)
    """

    @property
    def standard_name(self) -> str:
        return "IEC 62304 (Medical Device Software Safety)"

    @property
    def standard_code(self) -> str:
        return "IEC62304"

    @property
    def domain(self) -> str:
        return "Medical Devices"

    @property
    def levels(self) -> List[str]:
        return ["Class A", "Class B", "Class C"]

    @property
    def parameters(self) -> List[str]:
        return ["harm_severity", "software_contribution"]

    @property
    def assessment_key(self) -> str:
        return "medical_assessment"

    @property
    def rating_field(self) -> str:
        return "classification"

    def get_system_prompt(self) -> str:
        return MEDICAL_SYSTEM_PROMPT

    def get_user_prompt(self, system: str, hazards: List[Dict]) -> str:
        hazards_text = json.dumps(hazards, indent=2)
        return MEDICAL_USER_PROMPT.format(system=system, hazards=hazards_text)

    def get_schema(self):
        return MedicalDeterminationOutput

    def calculate_rating(self, harm_severity: str, software_contribution: str) -> str:
        """Calculate classification from harm severity and software contribution."""
        # If software cannot contribute, it's Class A
        if software_contribution == "None":
            return "Class A"

        # If no injury possible, it's Class A
        if harm_severity == "No injury":
            return "Class A"

        # Non-serious injury -> Class B
        if harm_severity == "Non-serious injury":
            return "Class B"

        # Death or serious injury -> Class C
        if harm_severity in ["Serious injury", "Death"]:
            return "Class C"

        return "Class A"