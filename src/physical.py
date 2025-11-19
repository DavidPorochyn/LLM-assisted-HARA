import src.aisuite_client as ai
from src.config.JSON_schemas import  PHYSICAL_HAZARDS_SCHEMA
from src.config.prompts import   (
    PHYSICAL_SYSTEM_PROMPT,
    PHYSICAL_USER_PROMPT,
PHYSICAL_IMPROVE_USER_PROMPT,
PHYSICAL_IMPROVE_SYSTEM_PROMPT,
)
persons = "general Person, maintainance Worker, Bystander, Cleaning Personell"


class PhysicalImpactIdentifier:


    def __init__(self, system_description: str, persons: str, hazards: str):
        self.system = system_description
        self.persons = persons
        self.hazards = hazards
        self.ai = ai.AiSuiteClient()
        self.output: str | None = None


    def generate(self) -> str:
        user_prompt =  PHYSICAL_USER_PROMPT.format(
            system=self.system,
            persons=self.persons,
            hazards=self.hazards,
        )

        self.output = self.ai.generate_response_json(
            prompt=user_prompt,
            model="openai:gpt-5-mini",
            temperature=1.0,
            system_message=PHYSICAL_SYSTEM_PROMPT,
            schema=PHYSICAL_HAZARDS_SCHEMA,
        )
        return self.output

    def improve(self, user_feedback: str) -> str:
        base_prompt = PHYSICAL_USER_PROMPT.format(
            system=self.system,
            persons=self.persons,
            hazards=self.hazards,
        )

        messages = [
            {"role": "system", "content": PHYSICAL_SYSTEM_PROMPT},
            {"role": "user", "content": base_prompt},
            {"role": "assistant", "content": self.output or "{}"},
            {"role": "system", "content": PHYSICAL_IMPROVE_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": PHYSICAL_IMPROVE_USER_PROMPT.format(
                    previous_output=self.output or "{}",
                    feedback=user_feedback,
                ),
            },
        ]

        self.output = self.ai.generate_response_json_dict(
            messages=messages,
            model="openai:gpt-5-mini",
            temperature=1.0,
            schema=PHYSICAL_HAZARDS_SCHEMA,
        )
        return self.output



