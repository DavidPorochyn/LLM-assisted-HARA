import json
from json import JSONDecodeError
from jsonschema import ValidationError

from src.config.prompts import FEW_SHOT_PROMPT_PARSING, PERSONS_SYSTEM_PROMPT, PERSONS_USER_PROMPT, SYSTEM_PROMPT_PARSING_UML, USER_PROMPT_PARSING_UML
from src.aisuite_client import AiSuiteClient
from src.config.JSON_schemas import SYSTEM_DESCRIPTION_SCHEMA, PERSONS_AT_RISK_SCHEMA

        # TODO: Implement criticize method
        # TODO: Add iterative prompting
        # TODO: Handle JSON error and remove prints

class SystemDefinition:
    def __init__(self, client: AiSuiteClient):
        self.client = client

    def extract_description(self, description: str):
        """
        Extracts a JSON with the expected parameters from a text input

        :param description: the raw text provided by the user
        :return: Structured JSON description
        """
        messages = FEW_SHOT_PROMPT_PARSING.copy()
        messages.append({"role": "user", "content": f"System: {description}"})
        try:
            response = self.client.generate_response_json_dict(messages,
                                                               model="openai:gpt-4o-mini",
                                                               temperature=0.2,
                                                               schema=SYSTEM_DESCRIPTION_SCHEMA)
            return response
        except JSONDecodeError as e:
            print(e)
        except ValidationError as e:
            print(e)


    def extract_description_uml(self, uml: str):
        """
        Extracts a JSON with the expected parameters from a UML diagram in text format
        :param uml: The UML converted to XMI/JSON
        :return: Structured JSON description
        """
        try:
            response = self.client.generate_response_json(system_message=SYSTEM_PROMPT_PARSING_UML,
                                                          model="openai:gpt-4o-mini",
                                                          temperature=0.2,
                                                          prompt= USER_PROMPT_PARSING_UML,
                                                          schema=SYSTEM_DESCRIPTION_SCHEMA)
            return response
        except JSONDecodeError as e:
            print(e)
        except ValidationError as e:
            print(e)

    def extract_people(self, system_description: str ):
        """
        Extracts or expands the list of persons at risk

        :param system_description: the JSON system description
        :return: JSON containing a list of persons at risk
        """

        user_prompt = PERSONS_USER_PROMPT.format(system_description)

        try:
            response = self.client.generate_response_json(user_prompt,
                                                          model="openai:gpt-4o-mini",
                                                          temperature=0.2,
                                                          system_message=PERSONS_SYSTEM_PROMPT,
                                                          schema= PERSONS_AT_RISK_SCHEMA
            )
            return response
        except JSONDecodeError as e:
            print(e)
        except ValidationError as e:
            print(e)

        def improve_description():
            return ""

        def improve_persons():
            return ""


