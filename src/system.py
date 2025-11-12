import json
from config.prompts import FEW_SHOT_PROMPT_PARSING
from aisuite_client import AiSuiteClient
from config.JSON_schemas import SYSTEM_DESCRIPTION_SCHEMA

class SystemDefinition:
    def __init__(self, description: str, client: AiSuiteClient):
        self.description = description
        self.client = client

    def extract(self):
        messages = FEW_SHOT_PROMPT_PARSING.copy()
        messages.append({"role": "user", "content": f"System: {self.description}"})

        response = self.client.generate_response_json_dict(messages,
                                                           model="openai:gpt-4o-mini",
                                                           temperature=0.2,
                                                           schema=SYSTEM_DESCRIPTION_SCHEMA)

        return response





