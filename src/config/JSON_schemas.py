from typing import List
from enum import Enum
from pydantic import BaseModel, Field, ConfigDict

# -------------------------------------------------------------------
# Base Configuration
# -------------------------------------------------------------------
class StrictModel(BaseModel):
    """
    Base model that forbids extra fields, mimicking "additionalProperties": False
    """
    model_config = ConfigDict(extra='forbid')

# -------------------------------------------------------------------
# 1. System Description
# -------------------------------------------------------------------
class SystemDescription(StrictModel):
    name: str
    components: List[str]
    description: str
    actuators: List[str]
    environment: List[str]
    people: List[str]

class PersonsAtRisk(StrictModel):
    persons_at_risk: List[str]

# -------------------------------------------------------------------
# 2. System Critique
# -------------------------------------------------------------------
class CritiqueScore(StrictModel):
    score: str
    issues: str

class SystemDescriptionCritique(StrictModel):
    correctness: CritiqueScore
    specificity: CritiqueScore
    extraction: CritiqueScore
    overall_score: float

# -------------------------------------------------------------------
# 3. Hazards (Re-usable components)
# -------------------------------------------------------------------
class SingleHazard(StrictModel):
    description: str
    person_affected: List[str] = Field(min_length=1)
    hazard_category: str

class HazardListOutput(StrictModel):
    hazard_list: List[SingleHazard] = Field(min_length=1)

# -------------------------------------------------------------------
# 4. Failures
# -------------------------------------------------------------------
class FailureItem(StrictModel):
    actuator: str
    hazard: SingleHazard
    failure_description: str
    failure_mode: str

class FailureListOutput(StrictModel):
    failures: List[FailureItem] = Field(min_length=1)

# -------------------------------------------------------------------
# 5. Physical Hazards
# -------------------------------------------------------------------
class PhysicalHazardItem(StrictModel):
    hazard: str
    physical_value: str

class PhysicalHazardsOutput(StrictModel):
    physical_hazards: List[PhysicalHazardItem]

# -------------------------------------------------------------------
# 6. ASIL Determination
# -------------------------------------------------------------------
class SeverityEnum(str, Enum):
    S0 = "S0"
    S1 = "S1"
    S2 = "S2"
    S3 = "S3"

class ExposureEnum(str, Enum):
    E0 = "E0"
    E1 = "E1"
    E2 = "E2"
    E3 = "E3"
    E4 = "E4"

class ControllabilityEnum(str, Enum):
    C0 = "C0"
    C1 = "C1"
    C2 = "C2"
    C3 = "C3"

class AsilLevelEnum(str, Enum):
    QM = "QM"
    A = "A"
    B = "B"
    C = "C"
    D = "D"

class AsilAssessmentItem(StrictModel):
    hazard_description: str
    severity: SeverityEnum
    exposure: ExposureEnum
    controllability: ControllabilityEnum
    asil: AsilLevelEnum
    reasoning: str

class AsilDeterminationOutput(StrictModel):
    asil_assessment: List[AsilAssessmentItem]

# -------------------------------------------------------------------
# 7. Vector Merge
# -------------------------------------------------------------------
class VectorMergeOutput(StrictModel):
    merged_vectors: List[List[str]] = Field(min_length=1)

# -------------------------------------------------------------------
# 8. Safety Goals
# -------------------------------------------------------------------
class SingleSafetyGoal(StrictModel):
    hazard: SingleHazard
    goal_description: str

class SafetyGoalsListOutput(StrictModel):
    safety_goals: List[SingleSafetyGoal] = Field(min_length=1)

# -------------------------------------------------------------------
# 9. Safety Requirements
# -------------------------------------------------------------------
class SingleSafetyRequirement(StrictModel):
    description: str
    safety_goal: List[str]
    allocation: List[str]

class SafetyRequirementsOutput(StrictModel):
    safety_requirements: List[SingleSafetyRequirement]