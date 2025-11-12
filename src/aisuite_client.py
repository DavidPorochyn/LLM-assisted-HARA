import aisuite as ai
import json


def check_json_validity(json_string: str, schema: dict):
    data = json.loads(json_string)
    missing_keys = [k for k in schema if k not in data]
    extra_keys = [k for k in data.keys() if k not in schema]
    try:
        if missing_keys:
            print(f"Missing keys in output: {missing_keys}")
        if extra_keys:
            print(f"Extra keys found : {extra_keys}")

        print("\nParsed JSON ✅\n", json.dumps(data, indent=2))
        return json_string
    except json.JSONDecodeError as e:
        print("\nJSON decoding error:", e)
        print("\nRaw output was:\n", json_string)
        return {"_raw_output": json_string}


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


