import src.aisuite_client as ai
import src.config.JSON_schemas as schemas
import src.config.prompts as prompts
import json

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
        categories = ["electrical", "mechanical", "chemical", "thermal", "biological", "information"]
        all_hazards = []

        data = {
            "system": self.system, 
            "persons": self.persons,
            "category_name": ""
        }

        for category in categories: 
            data["category_name"] = category
            system_prompt = prompts.HAZARDS_SYSTEM_PROMPT.format(**data)
            user_prompt = prompts.HAZARDS_USER_PROMPT.format(**data)
            output_json_str = self.ai.generate_response(user_prompt, "openai:gpt-5-mini", 1, prompts.HAZARDS_SYSTEM_PROMPT)

            try: 
                valid_json_string = ai.check_json_validity(output_json_str, schemas.HAZARD_LIST_SCHEMA)
                hazard_data = json.loads(valid_json_string)
                if "hazard_list" in hazard_data and isinstance(hazard_data["hazard_list"], list):
                    all_hazards.extend(hazard_data["hazard_list"])

            except Exception as e: 
                print(f"--- FAILED VALIDATION for category: {category} ---")
                print(f"Error: {e}")
                print(f"Raw Output: {output_json_str[:200]}...")
                continue

        final_output_structure = {"hazard_list": all_hazards}
        self.output = json.dumps(final_output_structure)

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
        try: 
            valid_json_string = ai.check_json_validity(improved_output, schemas.HAZARD_LIST_SCHEMA)
            self.output = valid_json_string
        
        except Exception as e: 
            print("--- IMPROVEMENT FAILED VALIDATION ---")
            print(f"Error: {e}")
            print("Keeping previous output due to validation failure.")
        
        return improved_output