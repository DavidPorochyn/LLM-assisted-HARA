import json
from typing import List, Dict

from .base import SafetyRatingStrategy
from src.config.JSON_schemas import MilDeterminationOutput
from src.config.prompts import MIL_SYSTEM_PROMPT, MIL_USER_PROMPT


class MILStrategy(SafetyRatingStrategy):
    """Military safety assessment strategy (MIL-STD-882E).

    Risk Assessment Code (RAC) is determined by:
    - Severity: Severity category (Catastrophic to Negligible)
    - Probability: Probability level (Frequent to Eliminated)

    RAC 1-7 where 1 is highest risk, 7 is lowest risk.
    """

    # MIL-STD-882E Risk Assessment Code (RAC) Matrix
    # (Severity, Probability) -> RAC
    RAC_MATRIX = {
        # Catastrophic (I) - Death, system loss, severe environmental damage
        ("Catastrophic", "Frequent"): 1,
        ("Catastrophic", "Probable"): 1,
        ("Catastrophic", "Occasional"): 2,
        ("Catastrophic", "Remote"): 3,
        ("Catastrophic", "Improbable"): 4,

        # Critical (II) - Severe injury, major damage, reversible environmental damage
        ("Critical", "Frequent"): 1,
        ("Critical", "Probable"): 2,
        ("Critical", "Occasional"): 3,
        ("Critical", "Remote"): 4,
        ("Critical", "Improbable"): 5,

        # Marginal (III) - Minor injury, minor damage, mitigatable environmental damage
        ("Marginal", "Frequent"): 2,
        ("Marginal", "Probable"): 3,
        ("Marginal", "Occasional"): 4,
        ("Marginal", "Remote"): 5,
        ("Marginal", "Improbable"): 6,

        # Negligible (IV) - Less than minor injury, minimal damage
        ("Negligible", "Frequent"): 3,
        ("Negligible", "Probable"): 4,
        ("Negligible", "Occasional"): 5,
        ("Negligible", "Remote"): 6,
        ("Negligible", "Improbable"): 7,
    }

    # RAC to Risk Level mapping
    RAC_TO_RISK_LEVEL = {
        1: "High",
        2: "High",
        3: "Serious",
        4: "Serious",
        5: "Medium",
        6: "Medium",
        7: "Low",
    }

    @property
    def standard_name(self) -> str:
        return "MIL-STD-882E (System Safety)"

    @property
    def standard_code(self) -> str:
        return "MIL-STD-882E"

    @property
    def domain(self) -> str:
        return "Military / Defense"

    @property
    def levels(self) -> List[str]:
        return ["RAC 7", "RAC 6", "RAC 5", "RAC 4", "RAC 3", "RAC 2", "RAC 1"]

    @property
    def parameters(self) -> List[str]:
        return ["severity", "probability"]

    @property
    def assessment_key(self) -> str:
        return "mil_assessment"

    @property
    def rating_field(self) -> str:
        return "rac"

    def get_system_prompt(self) -> str:
        return MIL_SYSTEM_PROMPT

    def get_user_prompt(self, system: str, hazards: List[Dict]) -> str:
        hazards_text = json.dumps(hazards, indent=2)
        return MIL_USER_PROMPT.format(system=system, hazards=hazards_text)

    def get_schema(self):
        return MilDeterminationOutput

    def calculate_rating(self, severity: str, probability: str) -> int:
        """Calculate RAC from severity and probability using MIL-STD-882E matrix."""
        if probability == "Eliminated":
            return 7
        return self.RAC_MATRIX.get((severity, probability), 7)

    def get_risk_level(self, rac: int) -> str:
        """Get risk level string from RAC value."""
        return self.RAC_TO_RISK_LEVEL.get(rac, "Low")

    def verify_rating(self, assessment: dict) -> Dict:
        """Override to also verify risk_level matches RAC."""
        base_result = super().verify_rating(assessment)

        # Also check risk_level consistency
        rac = assessment.get("rac")
        claimed_risk_level = assessment.get("risk_level")
        expected_risk_level = self.get_risk_level(rac) if isinstance(rac, int) else None

        if expected_risk_level and claimed_risk_level != expected_risk_level:
            if base_result.get("valid"):
                return {
                    "valid": False,
                    "claimed_risk_level": claimed_risk_level,
                    "expected_risk_level": expected_risk_level,
                    "error": f"Risk level mismatch: claimed {claimed_risk_level}, expected {expected_risk_level} for RAC {rac}"
                }
            else:
                base_result["risk_level_error"] = f"Risk level should be {expected_risk_level} for RAC {rac}"

        return base_result