import json
import threading
import queue as q
from json import JSONDecodeError
from jsonschema import ValidationError
from src.aisuite_client import AiSuiteClient
from src.config.prompts import (ASIL_SYSTEM_PROMPT, ASIL_USER_PROMPT)
from src.config.JSON_schemas import ASIL_DETERMINATION_SCHEMA



class ASILDetermination:
    def __init__(self, system_description, hazards, model: str = "openai:gpt-5-mini"):
        self.system = json.loads(system_description)
        self.hazards = json.loads(hazards)
        self.client = AiSuiteClient()
        self.model = model

    def generate_batch(self, hazards_batch, result_queue) -> None:
        """
        Generates ASIL determinations for a batch of hazards and puts the result in the provided queue.
        :param hazards_batch:
        :param result_queue:
        :return: None
        """
        hazards_string = json.dumps(hazards_batch)

        user_prompt = ASIL_USER_PROMPT.format(system=json.dumps(self.system), hazards=hazards_string)

        try:
            output = self.client.generate_response_json(
                prompt=user_prompt,
                model=self.model,
                temperature=1.0,
                system_message=ASIL_SYSTEM_PROMPT,
                schema=ASIL_DETERMINATION_SCHEMA,
            )
            result_queue.put(json.loads(output))


        except (JSONDecodeError, ValidationError) as e:
            result_queue.put([])
            raise e

    def generate(self, batch_size: int = 5) -> str:
        """
        Generates ASIL determinations for a batch of hazards.
        :param batch_size:
        :return: JSON string of the generated ASIL determinations
        """
        all_hazards = self.hazards["hazard_list"]
        n_hazards = len(all_hazards)
        if batch_size < 1:
            batch_size = 5

        threads = []
        results_queue = q.Queue()

        for i in range(0, n_hazards, batch_size):
            batch = all_hazards[i:i + batch_size]

            t = threading.Thread(target=self.generate_batch, args=(batch, results_queue))
            t.start()
            threads.append(t)

        for t in threads:
            t.join()

        final_results = []
        while not results_queue.empty():
            final_results.extend(results_queue.get()['asil_assessment'])

        return json.dumps(final_results)
