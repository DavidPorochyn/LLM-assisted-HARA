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
    importance_score: float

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
    impact_class: str
    harm_description: str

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


# ===================================================================
# MULTI-DOMAIN SAFETY RATING SCHEMAS
# ===================================================================

# -------------------------------------------------------------------
# 10. SIL Determination (IEC 61508 - Industrial)
# -------------------------------------------------------------------
class SilConsequenceEnum(str, Enum):
    C1 = "C1"  # Minor injury
    C2 = "C2"  # Serious permanent injury
    C3 = "C3"  # Death of one person
    C4 = "C4"  # Death of several people

class SilFrequencyEnum(str, Enum):
    F1 = "F1"  # Rare to more often exposure
    F2 = "F2"  # Frequent to permanent exposure

class SilPossibilityEnum(str, Enum):
    P1 = "P1"  # Possible under certain conditions
    P2 = "P2"  # Almost impossible

class SilProbabilityEnum(str, Enum):
    W1 = "W1"  # Very slight probability
    W2 = "W2"  # Slight probability
    W3 = "W3"  # Relatively high probability

class SilLevelEnum(str, Enum):
    NO_SIL = "No SIL"
    SIL_1 = "SIL 1"
    SIL_2 = "SIL 2"
    SIL_3 = "SIL 3"
    SIL_4 = "SIL 4"

class SilAssessmentItem(StrictModel):
    hazard_description: str
    consequence: SilConsequenceEnum
    frequency: SilFrequencyEnum
    possibility: SilPossibilityEnum
    probability: SilProbabilityEnum
    sil: SilLevelEnum
    reasoning: str

class SilDeterminationOutput(StrictModel):
    sil_assessment: List[SilAssessmentItem]


# -------------------------------------------------------------------
# 11. DAL Determination (DO-178C / ARP 4754A - Aerospace)
# -------------------------------------------------------------------
class DalFailureConditionEnum(str, Enum):
    CATASTROPHIC = "Catastrophic"
    HAZARDOUS = "Hazardous"
    MAJOR = "Major"
    MINOR = "Minor"
    NO_EFFECT = "No Effect"

class DalLevelEnum(str, Enum):
    DAL_E = "DAL E"
    DAL_D = "DAL D"
    DAL_C = "DAL C"
    DAL_B = "DAL B"
    DAL_A = "DAL A"

class DalAssessmentItem(StrictModel):
    hazard_description: str
    failure_condition: DalFailureConditionEnum
    dal: DalLevelEnum
    reasoning: str

class DalDeterminationOutput(StrictModel):
    dal_assessment: List[DalAssessmentItem]


# -------------------------------------------------------------------
# 12. PL Determination (ISO 13849 - Machinery)
# -------------------------------------------------------------------
class PlSeverityEnum(str, Enum):
    S1 = "S1"  # Slight injury (reversible)
    S2 = "S2"  # Serious injury (irreversible, including death)

class PlFrequencyEnum(str, Enum):
    F1 = "F1"  # Seldom to less often / short exposure
    F2 = "F2"  # Frequent to continuous / long exposure

class PlPossibilityEnum(str, Enum):
    P1 = "P1"  # Possible under specific conditions
    P2 = "P2"  # Scarcely possible

class PlLevelEnum(str, Enum):
    PL_A = "PL a"
    PL_B = "PL b"
    PL_C = "PL c"
    PL_D = "PL d"
    PL_E = "PL e"

class PlAssessmentItem(StrictModel):
    hazard_description: str
    severity: PlSeverityEnum
    frequency: PlFrequencyEnum
    possibility: PlPossibilityEnum
    pl_required: PlLevelEnum
    reasoning: str

class PlDeterminationOutput(StrictModel):
    pl_assessment: List[PlAssessmentItem]


# -------------------------------------------------------------------
# 13. Medical Device Safety (IEC 62304)
# -------------------------------------------------------------------
class MedicalHarmSeverityEnum(str, Enum):
    NO_INJURY = "No injury"
    NON_SERIOUS = "Non-serious injury"
    SERIOUS = "Serious injury"
    DEATH = "Death"

class MedicalSoftwareContributionEnum(str, Enum):
    NONE = "None"
    INDIRECT = "Indirect"
    DIRECT = "Direct"

class MedicalClassificationEnum(str, Enum):
    CLASS_A = "Class A"
    CLASS_B = "Class B"
    CLASS_C = "Class C"

class MedicalAssessmentItem(StrictModel):
    hazard_description: str
    harm_severity: MedicalHarmSeverityEnum
    software_contribution: MedicalSoftwareContributionEnum
    classification: MedicalClassificationEnum
    reasoning: str

class MedicalDeterminationOutput(StrictModel):
    medical_assessment: List[MedicalAssessmentItem]


# -------------------------------------------------------------------
# 14. Military Safety (MIL-STD-882E)
# -------------------------------------------------------------------
class MilSeverityEnum(str, Enum):
    CATASTROPHIC = "Catastrophic"
    CRITICAL = "Critical"
    MARGINAL = "Marginal"
    NEGLIGIBLE = "Negligible"

class MilProbabilityEnum(str, Enum):
    FREQUENT = "Frequent"
    PROBABLE = "Probable"
    OCCASIONAL = "Occasional"
    REMOTE = "Remote"
    IMPROBABLE = "Improbable"
    ELIMINATED = "Eliminated"

class MilRiskLevelEnum(str, Enum):
    HIGH = "High"
    SERIOUS = "Serious"
    MEDIUM = "Medium"
    LOW = "Low"

class MilAssessmentItem(StrictModel):
    hazard_description: str
    severity: MilSeverityEnum
    probability: MilProbabilityEnum
    rac: int = Field(ge=1, le=7)
    risk_level: MilRiskLevelEnum
    reasoning: str

class MilDeterminationOutput(StrictModel):
    mil_assessment: List[MilAssessmentItem]


# -------------------------------------------------------------------
# 15. Domain Classification (for auto-detecting safety standard)
# -------------------------------------------------------------------
class DomainEnum(str, Enum):
    AUTOMOTIVE = "automotive"
    INDUSTRIAL = "industrial"
    AEROSPACE = "aerospace"
    MACHINERY = "machinery"
    MEDICAL = "medical"
    MILITARY = "military"

class DomainClassificationOutput(StrictModel):
    domain: DomainEnum
    reasoning: str
