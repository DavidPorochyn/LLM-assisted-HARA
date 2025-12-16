import src.aisuite_client as ai
import src.config.JSON_schemas as schemas
import src.config.prompts as prompts
import json

class SafetyGoals: 
    def __init__(self, system_description, hazards_json) -> None:
        self.model_output = None
        self.system = system_description
        self.hazards = hazards_json
        self.ai = ai.AiSuiteClient()
        self.output = ""

    def generate(self) -> str: 
        try:
            hazards_data = json.loads(self.hazards)

            if isinstance(hazards_data, dict) and "hazard_list" in hazards_data:
                hazards_list = hazards_data["hazard_list"]
            elif isinstance(hazards_data, list):
                hazards_list = hazards_data
            else: 
                hazards_list = hazards_data

        except json.JSONDecodeError:
            print("--- Error parsing Hazards JSON input ---")
            hazards_list = []

        data = {
            "system": self.system, 
            "hazards": json.dumps(hazards_list)
        }

        output_json_str = self.ai.generate_response(prompts.SAFETY_GOALS_USER_PROMPT.format(**data), "openai:gpt-5-mini", 1, prompts.SAFETY_GOALS_SYSTEM_PROMPT)

        try: 
            valid_json_string = ai.check_json_validity(output_json_str, schemas.SAFETY_GOALS_LIST_SCHEMA)
            self.output = valid_json_string

        except Exception as e: 
            print(f"--- FAILED VALIDATION for Safety Goals ---")
            print(f"Error: {e}")
            self.output = json.dumps({"safety_goals": []})

        return self.output
    
    def improve(self, user_feedback:str) -> str:
        data = {
            "previous_output": self.output, 
            "feedback": user_feedback, 
            "system": self.system, 
            "hazards": self.hazards
        }

        user_prompt = prompts.SAFETY_GOALS_IMPROVE_USER_PROMPT.format(**data)

        improved_output = self.ai.generate_response(
            user_prompt, 
            "openai:gpt-5-mini", 
            1, 
            prompts.SAFETY_GOALS_IMPROVE_SYSTEM_PROMPT
        )

        try: 
            valid_json_string = ai.check_json_validity(improved_output, schemas.SAFETY_GOALS_LIST_SCHEMA)
            self.output = valid_json_string

        except Exception as e: 
            print("--- IMPROVEMENT FAILED VALIDATION ---")
            print(f"Error: {e}")

        return improved_output