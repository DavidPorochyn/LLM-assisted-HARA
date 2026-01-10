import json
from typing import List, Dict

from .base import SafetyRatingStrategy
from src.config.JSON_schemas import AsilDeterminationOutput
from src.config.prompts import ASIL_SYSTEM_PROMPT, ASIL_USER_PROMPT


class ASILStrategy(SafetyRatingStrategy):
    """ASIL rating strategy for automotive systems (ISO 26262).

    ASIL (Automotive Safety Integrity Level) is determined by evaluating:
    - Severity (S): Potential harm to persons
    - Exposure (E): Probability of operational situation
    - Controllability (C): Ability to avoid harm

    Levels: QM (Quality Management), A, B, C, D (highest criticality)
    """

    # ISO 26262 ASIL determination matrix
    # (Severity, Exposure, Controllability) -> ASIL
    ASIL_MATRIX = {
        ("S3", "E4", "C3"): "D", ("S3", "E4", "C2"): "D", ("S3", "E4", "C1"): "C",
        ("S3", "E3", "C3"): "D", ("S3", "E3", "C2"): "C", ("S3", "E3", "C1"): "B",
        ("S3", "E2", "C3"): "C", ("S3", "E2", "C2"): "B", ("S3", "E2", "C1"): "A",
        ("S3", "E1", "C3"): "B", ("S3", "E1", "C2"): "A", ("S3", "E1", "C1"): "QM",
        ("S2", "E4", "C3"): "D", ("S2", "E4", "C2"): "C", ("S2", "E4", "C1"): "B",
        ("S2", "E3", "C3"): "C", ("S2", "E3", "C2"): "B", ("S2", "E3", "C1"): "A",
        ("S2", "E2", "C3"): "B", ("S2", "E2", "C2"): "A", ("S2", "E2", "C1"): "QM",
        ("S2", "E1", "C3"): "A", ("S2", "E1", "C2"): "QM", ("S2", "E1", "C1"): "QM",
        ("S1", "E4", "C3"): "C", ("S1", "E4", "C2"): "B", ("S1", "E4", "C1"): "A",
        ("S1", "E3", "C3"): "B", ("S1", "E3", "C2"): "A", ("S1", "E3", "C1"): "QM",
        ("S1", "E2", "C3"): "A", ("S1", "E2", "C2"): "QM", ("S1", "E2", "C1"): "QM",
        ("S1", "E1", "C3"): "QM", ("S1", "E1", "C2"): "QM", ("S1", "E1", "C1"): "QM",
    }

    @property
    def standard_name(self) -> str:
        return "ISO 26262 (ASIL)"

    @property
    def standard_code(self) -> str:
        return "ASIL"

    @property
    def domain(self) -> str:
        return "Automotive"

    @property
    def levels(self) -> List[str]:
        return ["QM", "A", "B", "C", "D"]

    @property
    def parameters(self) -> List[str]:
        return ["severity", "exposure", "controllability"]

    @property
    def assessment_key(self) -> str:
        return "asil_assessment"

    @property
    def rating_field(self) -> str:
        return "asil"

    def get_system_prompt(self) -> str:
        return ASIL_SYSTEM_PROMPT

    def get_user_prompt(self, system: str, hazards: List[Dict]) -> str:
        hazards_text = json.dumps(hazards, indent=2)
        return ASIL_USER_PROMPT.format(system=system, hazards=hazards_text)

    def get_schema(self):
        return AsilDeterminationOutput

    def calculate_rating(self, severity: str, exposure: str, controllability: str) -> str:
        """Calculate ASIL from S/E/C values using the ISO 26262 matrix."""
        if severity == "S0" or exposure == "E0" or controllability == "C0":
            return "QM"
        return self.ASIL_MATRIX.get((severity, exposure, controllability), "QM")