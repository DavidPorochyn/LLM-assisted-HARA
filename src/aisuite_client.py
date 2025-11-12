import aisuite as ai
import json

class AiSuiteClient:


    def __init__(self):
        self.client = ai.Client()
        self.models = ["openai:gpt-4o-mini", "anthropic:claude-3-5-sonnet"]

        try:
            from dotenv import load_dotenv
            _ = load_dotenv()
            print("Loaded ..env (if present).")
        except Exception as e:
            print("python-dotenv not installed or ..env not found. That's okay.")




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


