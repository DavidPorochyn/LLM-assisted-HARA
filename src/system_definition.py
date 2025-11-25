import json
from json import JSONDecodeError
from jsonschema import ValidationError

from src.config.prompts import (FEW_SHOT_PROMPT_PARSING, PERSONS_SYSTEM_PROMPT, PERSONS_USER_PROMPT,
                                SYSTEM_PROMPT_PARSING_UML, USER_PROMPT_PARSING_UML,
                                SYSTEM_DEFINITION_CRITIQUE_SYSTEM_PROMPT,
                                SYSTEM_DEFINITION_CRITIQUE_USER_PROMPT, ITERATIVE_SYSTEM_DEFINITION_USER_PROMPT,
                                IMPROVEMENT_SYSTEM_PROMPT, IMPROVEMENT_USER_PROMPT)
from src.aisuite_client import AiSuiteClient
from src.config.JSON_schemas import SYSTEM_DESCRIPTION_SCHEMA, PERSONS_AT_RISK_SCHEMA, \
    SYSTEM_DESCRIPTION_CRITIQUE_SCHEMA


class SystemDefinition:
    def __init__(self, client: AiSuiteClient):
        self.client = client

    def __extract_description(self, description: str, model: str = "openai:gpt-5-mini"):
        """
        Extracts a JSON with the expected parameters from a text input.

        :param description: the raw text provided by the user
        :param model: model to use for the request
        :return: Structured JSON description or raises an error if invalid JSON
        """
        messages = FEW_SHOT_PROMPT_PARSING.copy()
        messages.append({"role": "user", "content": f"System: {description}"})
        try:
            response = self.client.generate_response_json_dict(messages,
                                                               model=model,
                                                               temperature=1,
                                                               schema=SYSTEM_DESCRIPTION_SCHEMA)
            return response
        except (JSONDecodeError, ValidationError) as e:
            raise

    def __extract_description_uml(self, uml: str, model: str = "openai:gpt-5-mini"):
        """
        Extracts a JSON with the expected parameters from a UML diagram in text format.

        :param uml: The UML converted to XMI/JSON
        :param model: model to use for the request
        :return: Structured JSON description or raises an error if invalid JSON
        """
        user_prompt = USER_PROMPT_PARSING_UML.format(uml=json.dumps(uml))
        try:
            response = self.client.generate_response_json(system_message=SYSTEM_PROMPT_PARSING_UML,
                                                          model=model,
                                                          temperature=1,
                                                          prompt=user_prompt,
                                                          schema=SYSTEM_DESCRIPTION_SCHEMA)
            return response
        except (JSONDecodeError, ValidationError) as e:
            raise

    def __extract_people(self, system_description: str, model: str = "openai:gpt-5-mini"):
        """
        Extracts or expands the list of persons at risk.

        :param system_description: the JSON system description
        :param model: model to use for the request
        :return: JSON string containing a list of persons at risk or raises an error if invalid JSON
        """

        user_prompt = PERSONS_USER_PROMPT.format(system_description=system_description)

        try:
            response = self.client.generate_response_json(prompt=user_prompt,
                                                          model=model,
                                                          temperature=1,
                                                          system_message=PERSONS_SYSTEM_PROMPT,
                                                          schema=PERSONS_AT_RISK_SCHEMA
                                                          )
            return response
        except (JSONDecodeError, ValidationError) as e:
            raise

    def __retry(self, fn, *args):
        """
        Executes a function three times or until it executes without error.
        :param fn: the function
        :param args: the arguments
        :return: The return value of the function or after three tries raises an error
        """
        attempts = 3
        for i in range(attempts):
            try:
                return fn(*args)
            except (JSONDecodeError, ValidationError):
                if i == attempts - 1:
                    raise
        return None

    def criticize(self, description_json: str, description_user: str, model: str = "openai:gpt-5-mini"):
        """
        Criticizes the system description.

        :param description_json: The JSON string of the system description
        :param description_user: The original user input description
        :param model: model to use for the request
        :return: A structured JSON string critic of the description
        """
        user_prompt = SYSTEM_DEFINITION_CRITIQUE_USER_PROMPT.format(user_input=description_user,
                                                                    system_json=description_json)

        try:
            response = self.client.generate_response_json(prompt=user_prompt,
                                                          model=model,
                                                          temperature=1,
                                                          system_message=SYSTEM_DEFINITION_CRITIQUE_SYSTEM_PROMPT,
                                                          schema=SYSTEM_DESCRIPTION_CRITIQUE_SCHEMA)
            return response
        except (JSONDecodeError, ValidationError) as e:
            raise

    def improve(self, previous_output: str, feedback: str, model: str = "openai:gpt-5-mini"):
        """
        Improves the system description based on user feedback.

        :param previous_output: The previous system description JSON
        :param feedback: The user feedback to improve the description
        :param model: model to use for the request
        :return: A structured JSON string with the improved description
        """
        user_prompt = IMPROVEMENT_USER_PROMPT.format(previous_output=previous_output, feedback=feedback)

        try:
            response = self.client.generate_response_json(prompt=user_prompt,
                                                          model=model,
                                                          temperature=1,
                                                          system_message=IMPROVEMENT_SYSTEM_PROMPT,
                                                          schema=SYSTEM_DESCRIPTION_SCHEMA
                                                          )
            return response
        except (JSONDecodeError, ValidationError) as e:
            raise

    def generate(self, description: str, uml: bool, model: str = "openai:gpt-5-mini"):
        """
        Main generation function that returns the complete JSON string description with expanded persons at risk.

        :param description: String describing the system
        :param uml: Boolean set true if the input is from a UML
        :param model: model to use for all requests
        :return: Structured final JSON String description
        """
        if uml:
            description_json = self.__retry(self.__extract_description_uml, description, model)
        else:
            description_json = self.__retry(self.__extract_description, description, model)

        persons_at_risk = self.__extract_people(description_json, model)
        description_dict = json.loads(description_json)
        persons_at_risk_dict = json.loads(persons_at_risk)

        description_dict["people"] = persons_at_risk_dict["persons_at_risk"]
        #Iterative prompting: self critique loop
        for i in range(1):
            critique_feedback = self.criticize(description_dict, description, model)

            user_message = ITERATIVE_SYSTEM_DEFINITION_USER_PROMPT.format(user_input=description,
                                                                          current_json=description_dict,
                                                                          critique_feedback=critique_feedback)
            description_dict = self.client.generate_response_json(prompt=user_message,
                                                          model=model,
                                                          temperature=1,
                                                          system_message=json.dumps(FEW_SHOT_PROMPT_PARSING[0]),
                                                          schema=SYSTEM_DESCRIPTION_SCHEMA
                                                          )
        return description_dict
