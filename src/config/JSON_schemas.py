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