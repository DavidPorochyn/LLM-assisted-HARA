import aisuite as ai
import json
from jsonschema import validate, ValidationError


# TODO: Remove the print statements, either use a logger or pass the error
def check_json_validity(json_string: str, schema: dict):
    """
    Parses a JSON string and validates it against a given JSON schema.
    
    Args:
        json_string: The raw JSON string to parse and validate.
        schema: A valid JSON Schema (dict) to validate against.

    Returns:
        The original json_string if valid, or a dictionary
        containing the raw output and error message if invalid.
    """
    try:
        # 1. Parse the JSON string into a Python object
        data = json.loads(json_string)
    
    except json.JSONDecodeError as e:
        # Handle cases where the string isn't even valid JSON
        print(f"\nJSON decoding error: {e}")
        print("\nRaw output was:\n", json_string)
        return {"_raw_output": json_string, "_error": str(e)}

    try:
        # 2. Validate the parsed data against the JSON Schema
        validate(instance=data, schema=schema)
        
        # If validation succeeds:
        print("\nParsed and validated JSON ✅\n", json.dumps(data, indent=2))
        return json_string

    except ValidationError as e:
        # Handle cases where the JSON is valid, but the schema doesn't match
        print(f"\nJSON validation error: {e.message}")
        print("\nData was:\n", json.dumps(data, indent=2))
        return {"_raw_output": json_string, "_error": e.message}


class AiSuiteClient:


    def __init__(self):
        self.client = ai.Client()
        self.models = ["openai:gpt-4o-mini", "anthropic:claude-3-5-sonnet"]

        try:
            from dotenv import load_dotenv
            _ = load_dotenv()
            print("Loaded ..env.")
        except Exception as e:
            print("python-dotenv not installed or ..env not found.")

    # Basic request with no JSON validation
    def generate_response(self, prompt: str, model: str, temperature: float, system_message: str):
        messages = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": prompt}
        ]
        response = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature
        )
        return response.choices[0].message.content

    # JSON validated response
    def generate_response_json(self, prompt: str, model: str, temperature: float, system_message: str, schema: dict):
        raw_response = self.generate_response(prompt, model, temperature, system_message)
        return check_json_validity(raw_response, schema)

    # JSON validated response with dictionary containing messages (for few-shot prompts e.g.)
    def generate_response_json_dict(self, messages: list[dict[str, str]], model: str, temperature: float, schema: dict):

        response = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature
        )

        raw_response = response.choices[0].message.content
        return check_json_validity(raw_response, schema)


