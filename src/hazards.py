import src.aisuite_client as ai
import src.config.JSON_schemas as schemas
import src.config.prompts as prompts

class Hazards: 
    def __init__(self, system_description, persons) -> None:
        """Initializes an instance of Module 3 in the HARA analysis

        Args:
            system_description (str): A JSON string describing the system
            persons (str): A JSON string describing the persons at risk
        """
        self.model_output = None
        self.system = system_description
        self.persons = persons
        self.ai = ai.AiSuiteClient()

    def generate(self) -> str:
        data = {
            "system": self.system, 
            "persons": self.persons
        }
        user_prompt = prompts.HAZARDS_USER_PROMPT.format(**data)
        self.output = self.ai.generate_response(user_prompt, "openai:gpt-5-mini", 1, prompts.HAZARDS_SYSTEM_PROMPT)
        return self.output
    
    def improve(self, user_feedback:str) -> str:
        data = {
            "previous_output": self.output, 
            "feedback": user_feedback, 
            "system": self.system, 
            "persons": self.persons
        }
        user_prompt = prompts.HAZARDS_IMPROVE_USER_PROMPT.format(**data)
        improved_output = self.ai.generate_response(user_prompt, "openai:gpt-5-mini", 1, prompts.HAZARDS_IMPROVE_SYSTEM_PROMPT)
        self.output = improved_output
        return improved_output