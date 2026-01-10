from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Dict, Any, Optional


@dataclass
class SafetyAssessment:
    """Universal safety assessment result"""
    hazard_description: str
    parameters: Dict[str, str]
    rating: str
    rating_level: int
    reasoning: str
    standard: str


class SafetyRatingStrategy(ABC):
    """Abstract base class for safety rating strategies.

    Each domain-specific safety standard (ASIL, SIL, DAL, etc.) implements
    this interface to provide consistent hazard assessment capabilities.
    """

    @property
    @abstractmethod
    def standard_name(self) -> str:
        """Return the full name of the safety standard (e.g., 'ISO 26262 (ASIL)')"""
        pass

    @property
    @abstractmethod
    def standard_code(self) -> str:
        """Return the short code for the standard (e.g., 'ASIL', 'SIL', 'DAL')"""
        pass

    @property
    @abstractmethod
    def domain(self) -> str:
        """Return the domain this standard applies to (e.g., 'Automotive')"""
        pass

    @property
    @abstractmethod
    def levels(self) -> List[str]:
        """Return ordered list of rating levels from lowest to highest criticality"""
        pass

    @property
    @abstractmethod
    def parameters(self) -> List[str]:
        """Return the parameter names used for assessment"""
        pass

    @property
    @abstractmethod
    def assessment_key(self) -> str:
        """Return the key used in JSON output for assessments (e.g., 'asil_assessment')"""
        pass

    @property
    @abstractmethod
    def rating_field(self) -> str:
        """Return the field name for the rating in assessment output (e.g., 'asil')"""
        pass

    @abstractmethod
    def get_system_prompt(self) -> str:
        """Return the system prompt for LLM assessment"""
        pass

    @abstractmethod
    def get_user_prompt(self, system: str, hazards: List[Dict]) -> str:
        """Return the user prompt for assessing given hazards.

        Args:
            system: System description string
            hazards: List of hazard dictionaries to assess
        """
        pass

    @abstractmethod
    def get_schema(self):
        """Return Pydantic model class for JSON schema validation"""
        pass

    @abstractmethod
    def calculate_rating(self, **params) -> str:
        """Calculate the rating from parameters deterministically.

        This is used to verify LLM outputs against the standard's rules.
        """
        pass

    def verify_rating(self, assessment: dict) -> Dict[str, Any]:
        """Verify LLM's rating matches calculated value.

        Returns a dict with 'valid' bool and optional 'expected' and 'error' fields.
        """
        try:
            params = {p: assessment.get(p) for p in self.parameters}
            calculated = self.calculate_rating(**params)
            claimed = assessment.get(self.rating_field)

            if calculated == claimed:
                return {"valid": True}
            else:
                return {
                    "valid": False,
                    "claimed": claimed,
                    "expected": calculated,
                    "error": f"Rating mismatch: claimed {claimed}, expected {calculated}"
                }
        except Exception as e:
            return {
                "valid": False,
                "error": f"Verification error: {str(e)}"
            }

    def get_level_index(self, rating: str) -> int:
        """Get numeric index of rating level (higher = more critical)"""
        try:
            return self.levels.index(rating)
        except ValueError:
            return -1

    def is_high_criticality(self, rating: str, threshold_index: Optional[int] = None) -> bool:
        """Check if rating is considered high criticality.

        Args:
            rating: The rating to check
            threshold_index: Index above which is considered high criticality.
                           Defaults to middle of range.
        """
        if threshold_index is None:
            threshold_index = len(self.levels) // 2
        return self.get_level_index(rating) >= threshold_index
