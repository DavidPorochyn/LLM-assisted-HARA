import json
from src.config.prompts import FEW_SHOT_PROMPT_PARSING, PERSONS_SYSTEM_PROMPT, PERSONS_USER_PROMPT, SYSTEM_PROMPT_PARSING_UML, USER_PROMPT_PARSING_UML
from src.aisuite_client import AiSuiteClient
from src.config.JSON_schemas import SYSTEM_DESCRIPTION_SCHEMA, PERSONS_AT_RISK_SCHEMA

class SystemDefinition:
    def __init__(self, client: AiSuiteClient):
        self.client = client

    def extract_description(self, description: str):
        messages = FEW_SHOT_PROMPT_PARSING.copy()
        messages.append({"role": "user", "content": f"System: {description}"})

        response = self.client.generate_response_json_dict(messages,
                                                           model="openai:gpt-4o-mini",
                                                           temperature=0.2,
                                                           schema=SYSTEM_DESCRIPTION_SCHEMA)

        return response

    # extracts description from UML text
    def extract_description_uml(self, uml: str):


        response = self.client.generate_response_json(system_message=SYSTEM_PROMPT_PARSING_UML,
                                                      model="openai:gpt-4o-mini",
                                                      temperature=0.2,
                                                      prompt= USER_PROMPT_PARSING_UML,
                                                      schema=SYSTEM_DESCRIPTION_SCHEMA)
        return response
    # Extract and expand persons at risk from system description
    def extract_people(self, system_description: str ):
        user_prompt = PERSONS_USER_PROMPT.format(system_description)

        response = self.client.generate_response_json(user_prompt,
                                                      model="openai:gpt-4o-mini",
                                                      temperature=0.2,
                                                      system_message=PERSONS_SYSTEM_PROMPT,
                                                      schema= PERSONS_AT_RISK_SCHEMA
        )
        return response
