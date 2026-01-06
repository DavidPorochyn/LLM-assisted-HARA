import aisuite as ai
import json
from jsonschema import validate, ValidationError


def check_json_validity(json_string: str, schema: dict):
    """
    Parses a JSON string and validates it against a given JSON schema.
    
    Args:
        json_string: The raw JSON string to parse and validate.
        schema: A valid JSON Schema (dict) to validate against.

    Returns:
        The original json_string if valid, or raises an error if invalid.
    """
    try:
        # 1. Parse the JSON string into a Python object
        data = json.loads(json_string)

    except json.JSONDecodeError as e:
        # Handle cases where the string isn't even valid JSON
        raise

    try:
        # 2. Validate the parsed data against the JSON Schema
        validate(instance=data, schema=schema)
        
        # If validation succeeds:
        return json_string

    except ValidationError as e:
        # Handle cases where the JSON is valid, but the schema doesn't match
        raise

def strip_markdown(raw_text: str) -> str:
    """
    Strips Markdown code block markers from a given text.

    :param raw_text: The raw text possibly containing Markdown code block markers.

    :return: Text without Markdown code block markers.
    """
    lines = raw_text.strip().splitlines()
    if lines[0].startswith("```"):
        lines = lines[1:]  # Remove first line
    if lines[-1].strip() == "```":
        lines = lines[:-1]  # Remove last line
    return "\n".join(lines)

class AiSuiteClient:


    def __init__(self):
        self.client = ai.Client()
        self.models = ["openai:gpt-4o-mini", "anthropic:claude-3-5-sonnet", "google:gemini-1.5-pro"]

        try:
            from dotenv import load_dotenv
            _ = load_dotenv()
        except Exception as e:
            print("python-dotenv not installed or ..env not found.")

    def _print_token_usage(self, response, model: str):
        """
        Print token usage from API response to console.
        :param response:
        :param model:
        :return:
        """
        try:
            if hasattr(response, 'usage') and response.usage:
                usage = response.usage
                input_tk = getattr(usage, 'prompt_tokens', 0) or getattr(usage, 'input_tokens', 0) or 0
                output_tk = getattr(usage, 'completion_tokens', 0) or getattr(usage, 'output_tokens', 0) or 0
                total = input_tk + output_tk
                print(f"[Token Usage] {model} - Input: {input_tk}, Output: {output_tk}, Total: {total}")
        except Exception:
            pass

    def generate_response(self, prompt: str, model: str, temperature: float, system_message: str):
        """
        Gets the result for a specific prompt from the specified model with no JSON format verification.

        :param prompt: String containing the user prompt.
        :param model: String specifying the llm model to be used.
        :param temperature: Temperature (randomness/creativity of the response), float between 0.1 and 1.0.
        :param system_message: String containing the system prompt.

        :return: Raw response string
        """
        messages = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": prompt}
        ]
        response = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature
        )
        self._print_token_usage(response, model)
        if "openai" in model.lower():
            raw_response = response.choices[0].message.content
        elif "anthropic" in model.lower():
            raw_response_with_markdown = response.choices[0].message.content
            raw_response = strip_markdown(raw_response_with_markdown)
        else:
            raw_response = response.choices[0].message.content
        return raw_response


    def generate_response_json(self, prompt: str, model: str, temperature: float, system_message: str, schema: dict):
        """
        Same as generate_response, but with validation against a JSON schema.

        :param prompt: String containing the user prompt.
        :param model: String with llm to be used.
        :param temperature: Float for temperature.
        :param system_message: String containing the system prompt.
        :param schema: A valid JSON Schema (dict) to validate against.

        :return: The original json_string if valid, or raises an error if invalid.
        """
        raw_response = self.generate_response(prompt, model, temperature, system_message)

        return check_json_validity(raw_response, schema)


    def generate_response_json_dict(self, messages: list[dict[str, str]], model: str, temperature: float, schema: dict):
        """
        Same as generate_response_json, but allows a list of dictionaries as a user message to accommodate for few-shot messages.

        :param messages: Dictionary containing the "user", "system" and "assistant" prompts.
        :param model: String with llm to be used.
        :param temperature: Float for temperature.
        :param schema: A valid JSON Schema (dict) to validate against.

        :return: The original json_string if valid, or raises an error if invalid.
        """
        response = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature
        )
        self._print_token_usage(response, model)
        if "openai" in model.lower():
            raw_response = response.choices[0].message.content
        elif "anthropic" in model.lower():
            raw_response_with_markdown = response.choices[0].message.content
            raw_response = strip_markdown(raw_response_with_markdown)
        else:
            raw_response = response.choices[0].message.content
        return check_json_validity(raw_response, schema)


