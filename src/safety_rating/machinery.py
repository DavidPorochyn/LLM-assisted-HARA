import json
from typing import List, Dict

from .base import SafetyRatingStrategy
from src.config.JSON_schemas import PlDeterminationOutput
from src.config.prompts import PL_SYSTEM_PROMPT, PL_USER_PROMPT


class PLStrategy(SafetyRatingStrategy):
    """PL rating strategy for machinery safety (ISO 13849).

    PL (Performance Level) is determined by evaluating:
    - Severity (S): Severity of injury
    - Frequency (F): Frequency/duration of exposure
    - Possibility (P): Possibility of avoiding hazard

    Levels: PL a (lowest), b, c, d, e (highest)
    """

    # ISO 13849 PL determination matrix
    # (Severity, Frequency, Possibility) -> PL
    PL_MATRIX = {
        ("S1", "F1", "P1"): "PL a",
        ("S1", "F1", "P2"): "PL b",
        ("S1", "F2", "P1"): "PL b",
        ("S1", "F2", "P2"): "PL c",
        ("S2", "F1", "P1"): "PL b",
        ("S2", "F1", "P2"): "PL c",
        ("S2", "F2", "P1"): "PL c",
        ("S2", "F2", "P2"): "PL d",
    }

    @property
    def standard_name(self) -> str:
        return "ISO 13849 (Performance Level)"

    @property
    def standard_code(self) -> str:
        return "PL"

    @property
    def domain(self) -> str:
        return "Machinery"

    @property
    def levels(self) -> List[str]:
        return ["PL a", "PL b", "PL c", "PL d", "PL e"]

    @property
    def parameters(self) -> List[str]:
        return ["severity", "frequency", "possibility"]

    @property
    def assessment_key(self) -> str:
        return "pl_assessment"

    @property
    def rating_field(self) -> str:
        return "pl_required"

    def get_system_prompt(self) -> str:
        return PL_SYSTEM_PROMPT

    def get_user_prompt(self, system: str, hazards: List[Dict]) -> str:
        hazards_text = json.dumps(hazards, indent=2)
        return PL_USER_PROMPT.format(system=system, hazards=hazards_text)

    def get_schema(self):
        return PlDeterminationOutput

    def calculate_rating(self, severity: str, frequency: str, possibility: str) -> str:
        """Calculate required PL from S/F/P values using ISO 13849 method."""
        pl = self.PL_MATRIX.get((severity, frequency, possibility), "PL a")
        return pl