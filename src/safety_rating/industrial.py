import json
from typing import List, Dict

from .base import SafetyRatingStrategy
from src.config.JSON_schemas import SilDeterminationOutput
from src.config.prompts import SIL_SYSTEM_PROMPT, SIL_USER_PROMPT


class SILStrategy(SafetyRatingStrategy):
    """SIL rating strategy for industrial systems (IEC 61508).

    SIL (Safety Integrity Level) is determined using the risk graph method:
    - Consequence (C): Severity of harm
    - Frequency (F): Frequency of exposure to hazard
    - Possibility (P): Possibility of avoiding hazard
    - Probability (W): Probability of unwanted occurrence

    Levels: No SIL, SIL 1, SIL 2, SIL 3, SIL 4 (highest)
    """

    # IEC 61508 Risk Graph method (simplified)
    # Based on starting point from consequence and modifiers
    SIL_MATRIX = {
        # C4 (multiple deaths) combinations
        ("C4", "F2", "P2", "W3"): "SIL 4",
        ("C4", "F2", "P2", "W2"): "SIL 3",
        ("C4", "F2", "P2", "W1"): "SIL 2",
        ("C4", "F2", "P1", "W3"): "SIL 3",
        ("C4", "F2", "P1", "W2"): "SIL 2",
        ("C4", "F2", "P1", "W1"): "SIL 1",
        ("C4", "F1", "P2", "W3"): "SIL 3",
        ("C4", "F1", "P2", "W2"): "SIL 2",
        ("C4", "F1", "P2", "W1"): "SIL 1",
        ("C4", "F1", "P1", "W3"): "SIL 2",
        ("C4", "F1", "P1", "W2"): "SIL 1",
        ("C4", "F1", "P1", "W1"): "No SIL",

        # C3 (single death) combinations
        ("C3", "F2", "P2", "W3"): "SIL 3",
        ("C3", "F2", "P2", "W2"): "SIL 2",
        ("C3", "F2", "P2", "W1"): "SIL 1",
        ("C3", "F2", "P1", "W3"): "SIL 2",
        ("C3", "F2", "P1", "W2"): "SIL 1",
        ("C3", "F2", "P1", "W1"): "No SIL",
        ("C3", "F1", "P2", "W3"): "SIL 2",
        ("C3", "F1", "P2", "W2"): "SIL 1",
        ("C3", "F1", "P2", "W1"): "No SIL",
        ("C3", "F1", "P1", "W3"): "SIL 1",
        ("C3", "F1", "P1", "W2"): "No SIL",
        ("C3", "F1", "P1", "W1"): "No SIL",

        # C2 (serious permanent injury) combinations
        ("C2", "F2", "P2", "W3"): "SIL 2",
        ("C2", "F2", "P2", "W2"): "SIL 1",
        ("C2", "F2", "P2", "W1"): "No SIL",
        ("C2", "F2", "P1", "W3"): "SIL 1",
        ("C2", "F2", "P1", "W2"): "No SIL",
        ("C2", "F2", "P1", "W1"): "No SIL",
        ("C2", "F1", "P2", "W3"): "SIL 1",
        ("C2", "F1", "P2", "W2"): "No SIL",
        ("C2", "F1", "P2", "W1"): "No SIL",
        ("C2", "F1", "P1", "W3"): "No SIL",
        ("C2", "F1", "P1", "W2"): "No SIL",
        ("C2", "F1", "P1", "W1"): "No SIL",

        # C1 (minor injury) combinations - all result in No SIL
        ("C1", "F2", "P2", "W3"): "SIL 1",
        ("C1", "F2", "P2", "W2"): "No SIL",
        ("C1", "F2", "P2", "W1"): "No SIL",
        ("C1", "F2", "P1", "W3"): "No SIL",
        ("C1", "F2", "P1", "W2"): "No SIL",
        ("C1", "F2", "P1", "W1"): "No SIL",
        ("C1", "F1", "P2", "W3"): "No SIL",
        ("C1", "F1", "P2", "W2"): "No SIL",
        ("C1", "F1", "P2", "W1"): "No SIL",
        ("C1", "F1", "P1", "W3"): "No SIL",
        ("C1", "F1", "P1", "W2"): "No SIL",
        ("C1", "F1", "P1", "W1"): "No SIL",
    }

    @property
    def standard_name(self) -> str:
        return "IEC 61508 (SIL)"

    @property
    def standard_code(self) -> str:
        return "SIL"

    @property
    def domain(self) -> str:
        return "Industrial / Process"

    @property
    def levels(self) -> List[str]:
        return ["No SIL", "SIL 1", "SIL 2", "SIL 3", "SIL 4"]

    @property
    def parameters(self) -> List[str]:
        return ["consequence", "frequency", "possibility", "probability"]

    @property
    def assessment_key(self) -> str:
        return "sil_assessment"

    @property
    def rating_field(self) -> str:
        return "sil"

    def get_system_prompt(self) -> str:
        return SIL_SYSTEM_PROMPT

    def get_user_prompt(self, system: str, hazards: List[Dict]) -> str:
        hazards_text = json.dumps(hazards, indent=2)
        return SIL_USER_PROMPT.format(system=system, hazards=hazards_text)

    def get_schema(self):
        return SilDeterminationOutput

    def calculate_rating(self, consequence: str, frequency: str, possibility: str, probability: str) -> str:
        """Calculate SIL from C/F/P/W values using the IEC 61508 risk graph."""
        return self.SIL_MATRIX.get((consequence, frequency, possibility, probability), "No SIL")