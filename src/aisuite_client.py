import aisuite as ai
from src.config.JSON_schemas import StrictModel
from pydantic import ValidationError
import json

def check_json_validity(json_string: str, schema: type[StrictModel]):
    """
    Parses a JSON string and validates it against a given pydantic model.
    
    Args:
        json_string: The raw JSON string to parse and validate.
        object: A pydantic model

    Returns:
        The original json_string if valid, or raises an error if invalid.
    """
    try:
        # 1. Parse the JSON string into a Python object
        data = schema.model_validate_json(json_string)

    except Exception as e:
        # Handle cases where the string isn't even valid JSON
        raise


    return data.model_dump_json()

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

    def generate_response_json(self, prompt: str, model: str, temperature: float, system_message: str, schema: type[StrictModel]):
        """
        Same as generate_response, but with validation against a JSON schema.

        :param prompt: String containing the user prompt.
        :param model: String with llm to be used.
        :param temperature: Float for temperature.
        :param system_message: String containing the system prompt.
        :param schema: A valid JSON Schema (dict) to validate against.

        :return: The original json_string if valid, or raises an error if invalid.
        """

        messages = [
            {"role": "user", "content": prompt}
        ]
        return self.generate_response_json_dict(system_message, messages, model, temperature, schema)

    def generate_response_json_dict(self, system_message:str, messages: list[dict[str, str]], model: str, temperature: float, schema: type[StrictModel]):
        """
        Same as generate_response_json, but allows a list of dictionaries as a user message to accommodate for few-shot messages.

        :param messages: Dictionary containing the "user", "system" and "assistant" prompts.
        :param model: String with llm to be used.
        :param temperature: Float for temperature.
        :param schema: A valid JSON Schema (dict) to validate against.

        :return: The original json_string if valid, or raises an error if invalid.
        """

        def sanitize(response):
            if "openai" in model.lower():
                return response.choices[0].message.content
            elif "anthropic" in model.lower():
                raw_response_with_markdown = response.choices[0].message.content
                return strip_markdown(raw_response_with_markdown)
            else:
                return response.choices[0].message.content

        system_message += f"\nAnswer ONLY in minified JSON according to the following schema:\n{schema.model_json_schema()}"

        messages.insert(0, {"role": "system", "content": system_message})

        response = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature
        )
        raw_response = sanitize(response)
        self._print_token_usage(response, model)

        last_error = None
        for _ in range(10):
                try:
                    return check_json_validity(raw_response, schema)
                except (ValidationError, json.JSONDecodeError) as e:
                    last_error = e
                    error_message = 'There was an error while parsing the answer:\n'
                    if isinstance(e, ValidationError):
                        # Format Pydantic errors into a concise list
                        for err in e.errors():
                            loc = ".".join(str(x) for x in err['loc'])
                            msg = err['msg']
                            error_message += f"- Field '{loc}': {msg}\n"
                    else:
                        # Handle raw JSON syntax errors (missing brackets, etc.)
                        error_message += f"{str(e)}"
                    fix_message = "Fix the error and respond ONLY with the corrected minified JSON"
                    fix_prompt = raw_response + error_message + fix_message
                    raw_response = self.generate_response(fix_prompt, model, temperature, system_message)

        raise ValueError("Model did not return valid JSON after 10 attempts") from last_error

    def check_plausibility(self, system_message:str, model:str, temperature: float, to_verify:str) -> str:
        """Checks if a generated json seems plausible given the system prompt

        Args:
            system_message (str): the original system prompt
            model (str): the model to judge
            temperature (float): set to 1.0
            schema (type[StrictModel]): the schema to judge the json
            to_verify (str): the json to verify

        Returns:
            str: the same json string
            
        Raises:
            Error: Not Plausible, if not plausible
        """

        system_prompt = f"""Your job is to judge weather the generation of an AI contains irrational statements or halucinations. 
        You goal is to check wheather the output matches the provided system prompt. You strictly answer with PASS (if you detect nothing) or (if you do) FAIL:explanation.
        The following was the original system prompt:
        --------------------
        {system_message}
        --------------------
        Remember STRICT ONLY answer with PASS or FAIL:explanation why it failed"""

        raw_response = self.generate_response(to_verify, model, temperature, system_prompt)
        
        if raw_response == "PASS":
            return to_verify
        else:
            print("Hallucination detected!")
            print(raw_response)
            raise ValueError("The generation contained hallucinations")
        
    def generate_plausible_response_json(self, prompt: str, model: str, temperature: float, system_message: str, schema: type[StrictModel]):
        """
        Same as generate_response, but with validation against a JSON schema and plausibility_check

        :param prompt: String containing the user prompt.
        :param model: String with llm to be used.
        :param temperature: Float for temperature.
        :param system_message: String containing the system prompt.
        :param schema: A valid JSON Schema (dict) to validate against.

        :return: The original json_string if valid, or raises an error if invalid.
        """
        last_error = None
        for i in range(10):
            try:
                response = self.generate_response_json(prompt, model, temperature, system_message, schema)

                system_prompt = system_message + f"\nAnswer ONLY in minified JSON according to the following schema:\n{schema.model_json_schema()}"
                response = self.check_plausibility(system_prompt, model, temperature, response)
                return response
            except Exception as e:
                last_error = e
                continue
        raise ValueError("Model did not return a plausible response after 10 attempts") from last_error

