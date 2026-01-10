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


# ===================================================================
# JSON SCHEMA EXPORTS (for jsonschema validation)
# ===================================================================

# Helper function to convert Pydantic models to JSON schema dicts
def get_json_schema(model: type) -> dict:
    """Convert a Pydantic model to a JSON schema dict."""
    return model.model_json_schema()


# Pre-generated JSON Schema dicts for backward compatibility
# These can be used with jsonschema.validate()

SYSTEM_DESCRIPTION_SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "components": {"type": "array", "items": {"type": "string"}},
        "description": {"type": "string"},
        "actuators": {"type": "array", "items": {"type": "string"}},
        "environment": {"type": "array", "items": {"type": "string"}},
        "people": {"type": "array", "items": {"type": "string"}}
    },
    "required": ["name", "components", "description", "actuators", "environment", "people"],
    "additionalProperties": False
}

PERSONS_AT_RISK_SCHEMA = {
    "type": "object",
    "properties": {
        "persons_at_risk": {"type": "array", "items": {"type": "string"}}
    },
    "required": ["persons_at_risk"],
    "additionalProperties": False
}

SINGLE_HAZARD_SCHEMA = {
    "type": "object",
    "properties": {
        "description": {"type": "string"},
        "person_affected": {"type": "array", "items": {"type": "string"}, "minItems": 1},
        "hazard_category": {"type": "string"}
    },
    "required": ["description", "person_affected", "hazard_category"],
    "additionalProperties": False
}

HAZARD_LIST_SCHEMA = {
    "type": "object",
    "properties": {
        "hazard_list": {
            "type": "array",
            "items": SINGLE_HAZARD_SCHEMA,
            "minItems": 1
        }
    },
    "required": ["hazard_list"],
    "additionalProperties": False
}

FAILURE_LIST_SCHEMA = {
    "type": "object",
    "properties": {
        "failures": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "actuator": {"type": "string"},
                    "hazard": SINGLE_HAZARD_SCHEMA,
                    "failure_description": {"type": "string"},
                    "failure_mode": {"type": "string"}
                },
                "required": ["actuator", "hazard", "failure_description", "failure_mode"],
                "additionalProperties": False
            },
            "minItems": 1
        }
    },
    "required": ["failures"],
    "additionalProperties": False
}

PHYSICAL_HAZARDS_SCHEMA = {
    "type": "object",
    "properties": {
        "physical_hazards": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "hazard": {"type": "string"},
                    "physical_value": {"type": "string"}
                },
                "required": ["hazard", "physical_value"]
            }
        }
    },
    "required": ["physical_hazards"]
}

ASIL_DETERMINATION_SCHEMA = {
    "type": "object",
    "properties": {
        "asil_assessment": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "hazard_description": {"type": "string"},
                    "severity": {"type": "string", "enum": ["S0", "S1", "S2", "S3"]},
                    "exposure": {"type": "string", "enum": ["E0", "E1", "E2", "E3", "E4"]},
                    "controllability": {"type": "string", "enum": ["C0", "C1", "C2", "C3"]},
                    "asil": {"type": "string", "enum": ["QM", "A", "B", "C", "D"]},
                    "reasoning": {"type": "string"}
                },
                "required": ["hazard_description", "severity", "exposure", "controllability", "asil", "reasoning"],
                "additionalProperties": False
            }
        }
    },
    "required": ["asil_assessment"],
    "additionalProperties": False
}

VECTOR_MERGE_SCHEMA = {
    "type": "array",
    "items": {
        "type": "array",
        "items": {"type": "string"}
    },
    "minItems": 1
}

SAFETY_GOALS_LIST_SCHEMA = {
    "type": "object",
    "properties": {
        "safety_goals": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "hazard": SINGLE_HAZARD_SCHEMA,
                    "goal_description": {"type": "string"}
                },
                "required": ["hazard", "goal_description"],
                "additionalProperties": False
            },
            "minItems": 1
        }
    },
    "required": ["safety_goals"],
    "additionalProperties": False
}

SAFETY_REQUIREMENTS_LIST_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "description": {"type": "string"},
            "safety_goal": {"type": "string"},
            "allocation": {"type": "string"}
        },
        "required": ["description", "safety_goal", "allocation"],
        "additionalProperties": False
    },
    "minItems": 1
}

SAFETY_REQUIREMENTS_FINAL_SCHEMA = {
    "type": "object",
    "properties": {
        "safety_requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "description": {"type": "string"},
                    "safety_goal": {"type": "array", "items": {"type": "string"}},
                    "allocation": {"type": "array", "items": {"type": "string"}}
                },
                "required": ["description", "safety_goal", "allocation"],
                "additionalProperties": False
            }
        }
    },
    "required": ["safety_requirements"],
    "additionalProperties": False
}

# Alias for backward compatibility
SAFETY_REQUIREMENTS_SCHEMA = SAFETY_REQUIREMENTS_FINAL_SCHEMA

SYSTEM_DESCRIPTION_CRITIQUE_SCHEMA = {
    "type": "object",
    "properties": {
        "correctness": {
            "type": "object",
            "properties": {
                "score": {"type": "string"},
                "issues": {"type": "string"}
            },
            "required": ["score", "issues"]
        },
        "specificity": {
            "type": "object",
            "properties": {
                "score": {"type": "string"},
                "issues": {"type": "string"}
            },
            "required": ["score", "issues"]
        },
        "extraction": {
            "type": "object",
            "properties": {
                "score": {"type": "string"},
                "issues": {"type": "string"}
            },
            "required": ["score", "issues"]
        },
        "overall_score": {"type": "number"}
    },
    "required": ["correctness", "specificity", "extraction", "overall_score"],
    "additionalProperties": False
}


# ===================================================================
# MULTI-DOMAIN SAFETY RATING JSON SCHEMAS
# ===================================================================

SIL_DETERMINATION_SCHEMA = {
    "type": "object",
    "properties": {
        "sil_assessment": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "hazard_description": {"type": "string"},
                    "consequence": {"type": "string", "enum": ["C1", "C2", "C3", "C4"]},
                    "frequency": {"type": "string", "enum": ["F1", "F2"]},
                    "possibility": {"type": "string", "enum": ["P1", "P2"]},
                    "probability": {"type": "string", "enum": ["W1", "W2", "W3"]},
                    "sil": {"type": "string", "enum": ["No SIL", "SIL 1", "SIL 2", "SIL 3", "SIL 4"]},
                    "reasoning": {"type": "string"}
                },
                "required": ["hazard_description", "consequence", "frequency", "possibility", "probability", "sil", "reasoning"],
                "additionalProperties": False
            }
        }
    },
    "required": ["sil_assessment"],
    "additionalProperties": False
}

DAL_DETERMINATION_SCHEMA = {
    "type": "object",
    "properties": {
        "dal_assessment": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "hazard_description": {"type": "string"},
                    "failure_condition": {
                        "type": "string",
                        "enum": ["Catastrophic", "Hazardous", "Major", "Minor", "No Effect"]
                    },
                    "dal": {"type": "string", "enum": ["DAL E", "DAL D", "DAL C", "DAL B", "DAL A"]},
                    "reasoning": {"type": "string"}
                },
                "required": ["hazard_description", "failure_condition", "dal", "reasoning"],
                "additionalProperties": False
            }
        }
    },
    "required": ["dal_assessment"],
    "additionalProperties": False
}

PL_DETERMINATION_SCHEMA = {
    "type": "object",
    "properties": {
        "pl_assessment": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "hazard_description": {"type": "string"},
                    "severity": {"type": "string", "enum": ["S1", "S2"]},
                    "frequency": {"type": "string", "enum": ["F1", "F2"]},
                    "possibility": {"type": "string", "enum": ["P1", "P2"]},
                    "pl_required": {"type": "string", "enum": ["PL a", "PL b", "PL c", "PL d", "PL e"]},
                    "reasoning": {"type": "string"}
                },
                "required": ["hazard_description", "severity", "frequency", "possibility", "pl_required", "reasoning"],
                "additionalProperties": False
            }
        }
    },
    "required": ["pl_assessment"],
    "additionalProperties": False
}

MEDICAL_DETERMINATION_SCHEMA = {
    "type": "object",
    "properties": {
        "medical_assessment": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "hazard_description": {"type": "string"},
                    "harm_severity": {
                        "type": "string",
                        "enum": ["No injury", "Non-serious injury", "Serious injury", "Death"]
                    },
                    "software_contribution": {
                        "type": "string",
                        "enum": ["None", "Indirect", "Direct"]
                    },
                    "classification": {"type": "string", "enum": ["Class A", "Class B", "Class C"]},
                    "reasoning": {"type": "string"}
                },
                "required": ["hazard_description", "harm_severity", "software_contribution", "classification", "reasoning"],
                "additionalProperties": False
            }
        }
    },
    "required": ["medical_assessment"],
    "additionalProperties": False
}

MIL_DETERMINATION_SCHEMA = {
    "type": "object",
    "properties": {
        "mil_assessment": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "hazard_description": {"type": "string"},
                    "severity": {
                        "type": "string",
                        "enum": ["Catastrophic", "Critical", "Marginal", "Negligible"]
                    },
                    "probability": {
                        "type": "string",
                        "enum": ["Frequent", "Probable", "Occasional", "Remote", "Improbable", "Eliminated"]
                    },
                    "rac": {"type": "integer", "minimum": 1, "maximum": 7},
                    "risk_level": {"type": "string", "enum": ["High", "Serious", "Medium", "Low"]},
                    "reasoning": {"type": "string"}
                },
                "required": ["hazard_description", "severity", "probability", "rac", "risk_level", "reasoning"],
                "additionalProperties": False
            }
        }
    },
    "required": ["mil_assessment"],
    "additionalProperties": False
}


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

DOMAIN_CLASSIFICATION_SCHEMA = {
    "type": "object",
    "properties": {
        "domain": {
            "type": "string",
            "enum": ["automotive", "industrial", "aerospace", "machinery", "medical", "military"]
        },
        "reasoning": {"type": "string"}
    },
    "required": ["domain", "reasoning"],
    "additionalProperties": False
}