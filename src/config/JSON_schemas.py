# JSON Schema for system description parsing output
SYSTEM_DESCRIPTION_SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "components": {"type": "array"},
        "description": {"type": "string"},
        "actuators": {"type": "array"},
        "environment": {"type": "array"},
        "people": {"type": "array"}
    },
    # All keys are required
    "required": [
        "name", 
        "components", 
        "description", 
        "actuators", 
        "environment", 
        "people"
    ],
    # No other top-level keys are allowed
    "additionalProperties": False
}

# JSON Schema for persons at risk output
PERSONS_AT_RISK_SCHEMA = {
    "type": "object",
    "properties": {
        "persons_at_risk": {"type": "array"}
    },
    # This key is required
    "required": ["persons_at_risk"],
    # No other top-level keys are allowed
    "additionalProperties": False
}

# -------------------------------------------------------------------
# Schema for system definition critique
# -------------------------------------------------------------------
SYSTEM_DESCRIPTION_CRITIQUE_SCHEMA = {
  "type": "object",
  "properties": {
    "correctness": {
      "type": "object",
      "properties": {
        "score": { "type": "string" },
        "issues": { "type": "string" }
      },
      "required": ["score", "issues"]
    },
    "specificity": {
      "type": "object",
      "properties": {
        "score": { "type": "string" },
        "issues": { "type": "string" }
      },
      "required": ["score", "issues"]
    },
    "extraction": {
      "type": "object",
      "properties": {
        "score": { "type": "string" },
        "issues": { "type": "string" }
      },
      "required": ["score", "issues"]
    },
    "overall_score": {
      "type": "number"
    }
  },
  "required": ["correctness", "specificity", "extraction", "overall_score"],
    "additionalProperties": False
}



# -------------------------------------------------------------------
# Re-usable definition for a single hazard object
# Based on: {"description": "..", "person_affected":"", "hazard_category":""}
# -------------------------------------------------------------------
SINGLE_HAZARD_SCHEMA = {
    "type": "object",
    "properties": {
        "description": {"type": "string"},
        "person_affected": {"type": "string"},
        "hazard_category": {"type": "string"}
    },
    "required": ["description", "person_affected", "hazard_category"],
    "additionalProperties": False
}


# -------------------------------------------------------------------
# Schema for: {"hazard":[{"description": "..", ...}, ...]}
# -------------------------------------------------------------------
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

# -------------------------------------------------------------------
# Schema for: {"failure":[{"actuator": "...", "hazard": {...}, ...}]}
# -------------------------------------------------------------------
FAILURE_LIST_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "actuator": {"type": "string"},
            "hazard": SINGLE_HAZARD_SCHEMA,
            "failure_description": {"type": "string"},
            "failure_mode" : {"type": "string"}
        },
        "required": ["actuator", "hazard", "failure_description", "failure_mode"],
        "additionalProperties": False
    },
    "minItems": 1
}

# -------------------------------------------------------------------
# Hazard Identification physical value impact
# -------------------------------------------------------------------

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

#--------------------------------------------------------------------
# Schema for ASIL determination
#--------------------------------------------------------------------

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
# -------------------------------------------------------------------
# Output schema for a single step of vector merging
# -------------------------------------------------------------------
VECTOR_MERGE_SCHEMA = {
  "type": "array",
  "items": {
    "type": "array",
    "items": {
      "type": "string"
    }
  },
  "minItems": 1
}

# -------------------------------------------------------------------
# Schema for safety goals
# -------------------------------------------------------------------
SINGLE_SAFETY_GOAL_SCHEMA = {
    "type" : "object",
    "properties" : {
        "hazard" : SINGLE_HAZARD_SCHEMA,
        "goal_description" : {"type": "string"}
    },
    "required": ["hazard", "goal_description"],
    "additionalProperties": False
}

SAFETY_GOALS_LIST_SCHEMA = {
    "type": "object",
    "properties": {
        "safety_goals": {
            "type": "array",
            "items": SINGLE_SAFETY_GOAL_SCHEMA,
            "minItems": 1
        }
    },
    "required": ["safety_goals"],
    "additionalProperties": False
}


# -------------------------------------------------------------------
# Re-usable definition for a single Safety Requirement
# derived from a Safety Goal.
# !IMPORTANT: This is not how the returned object looks like!
# -------------------------------------------------------------------
SINGLE_SAFETY_REQUIREMENT_SCHEMA = {
    "type": "object",
    "properties": {
        "description": {"type": "string"},    # The technical requirement text (e.g., "The system shall...")
        "safety_goal": {"type":"string"},# the parent Safety Goal 
        "allocation": {"type": "string"},     # The system component responsible (e.g., "Brake Controller")
    },
    "required": ["description", "safety_goal", "allocation"],
    "additionalProperties": False
}

# -------------------------------------------------------------------
# Schema for the final output: {"safety_requirements": [...]}
# !IMPORTANT: This is not how the returned object looks like!
# -------------------------------------------------------------------
SAFETY_REQUIREMENTS_LIST_SCHEMA = {
    "type": "array",
    "items": SINGLE_SAFETY_REQUIREMENT_SCHEMA,
    "minItems": 1
}

SAFETY_REQUIREMENTS_FINAL_SCHEMA = SAFETY_REQUIREMENTS_SCHEMA = {
    "type": "object",
    "properties": {
        "safety_requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "description": {
                        "type": "string"
                    },
                    "safety_goal": {
                        "type": "array",
                        "items": {
                            "type": "string"
                        }
                    },
                    "allocation": {
                        "type": "array",
                        "items": {
                            "type": "string"
                        }
                    }
                },
                "required": ["description", "safety_goal", "allocation"],
                "additionalProperties": False
            }
        }
    },
    "required": ["safety_requirements"],
    "additionalProperties": False
}
