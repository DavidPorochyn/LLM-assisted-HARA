import src.aisuite_client as ai
from src.config.JSON_schemas import HazardListOutput
import src.config.prompts as prompts
import json
import concurrent.futures
from typing import List, Dict, Any

class Hazards: 
    def __init__(self, system_description, persons, model = "openai:gpt-5-mini", categories = ["electrical", "mechanical", "chemical", "thermal", "biological", "information"]) -> None:
        """Initializes an instance of Module 3 in the HARA analysis

        Args:
            system_description (str): A JSON string describing the system
            persons (str): A JSON string describing the persons at risk
        """
        self.model = model
        self.model_output = None
        self.system = system_description
        self.persons = persons
        self.ai = ai.AiSuiteClient()
        self.categories = categories

    def _generate_expert_hazards(self, category: str):
        """
        Worker function for a single 'Expert' thread.
        Generates specific hazards for one category.
        """
        # Create a local copy of data for the prompt to avoid race conditions
        data = {
            "system": self.system, 
            "persons": self.persons,
            "category_name": category
        }

        system_prompt = prompts.HAZARDS_SYSTEM_PROMPT.format(**data)
        user_prompt = prompts.HAZARDS_USER_PROMPT.format(**data)
        
        try:
            output_json_str = self.ai.generate_response_json(
                user_prompt, 
                self.model,
                1, 
                system_prompt, 
                HazardListOutput
            )
            hazards = json.loads(output_json_str)
            
            return hazards
            
        except Exception as e:
            print(f"--- EXPERT FAILURE for category: {category} ---")
            print(f"Error: {e}")
            raise

    def _supervisor_synthesis(self, raw_hazards, categories_list):
        """
        Supervisor function.
        Takes raw, low-level hazards and abstracts them into high-level system hazards.
        """
        if not raw_hazards:
            print("No raw hazards generated to synthesize.")
            return []

        # Serialize raw hazards to JSON to pass to the supervisor model
        raw_hazards_str = json.dumps(raw_hazards)

        data = {
            "system": self.system,
            "persons": self.persons,
            "raw_hazards": raw_hazards_str,
            "hazard_categories" : categories_list
        }

        user_prompt = prompts.HAZARDS_SUPERVISOR_USER_PROMPT.format(**data)
        system_prompt = prompts.HAZARDS_SUPERVISOR_SYSTEM_PROMPT.format(**data)
        
        try:
            # The supervisor uses the same output schema (HazardListOutput) 
            # but fills it with high-level hazards.
            output_json_str = self.ai.generate_response_json(
                user_prompt, 
                self.model,
                1, 
                system_prompt,
                HazardListOutput
            )
            final_data = json.loads(output_json_str)
            return final_data
            
        except Exception as e:
            print("--- SUPERVISOR FAILURE ---")
            print(f"Error: {e}")
            raise

    def generate(self) -> str:
        categories = self.categories

        print(f"Starting {len(categories)} Expert threads...")
        
        # Parallel execution for Experts
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(categories)) as executor:
            # Submit all tasks
            future_to_category = {
                executor.submit(self._generate_expert_hazards, cat): cat 
                for cat in categories
            }
            
            # Gather results as they complete
            all_hazards = None
            for future in concurrent.futures.as_completed(future_to_category):
                category = future_to_category[future]
                try:
                    hazards = future.result()
                    if all_hazards:
                        all_hazards["hazard_list"].extend(hazards["hazard_list"])
                    else:
                        all_hazards = hazards.copy()
                except Exception as exc:
                    print(f"Expert {category} generated an exception: {exc}")

        print("Starting Supervisor synthesis...")

        # Supervisor Step
        final_hazards = self._supervisor_synthesis(all_hazards, categories)

        self.output = json.dumps(final_hazards)

        return self.output
    
    def improve(self, user_feedback:str) -> str:
        data = {
            "previous_output": self.output, 
            "feedback": user_feedback, 
            "system": self.system, 
            "persons": self.persons
        }
        user_prompt = prompts.HAZARDS_IMPROVE_USER_PROMPT.format(**data)
        try:
            improved_output = self.ai.generate_response_json(user_prompt, self.model, 1, prompts.HAZARDS_IMPROVE_SYSTEM_PROMPT, HazardListOutput)
            self.output = improved_output
        except Exception as e: 
            print("--- IMPROVEMENT FAILED VALIDATION ---")
            print(f"Error: {e}")
            print("Keeping previous output due to validation failure.")
        
        return self.output