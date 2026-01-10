import json
import threading
import queue as q
from json import JSONDecodeError
from typing import Optional, Dict, List

from pydantic import ValidationError

from src.aisuite_client import AiSuiteClient
from src.safety_rating.factory import SafetyRatingFactory
from src.safety_rating.base import SafetyRatingStrategy


class SafetyRatingDetermination:
    """Multi-domain safety rating determination class.

    Supports multiple safety standards:
    - automotive: ISO 26262 (ASIL)
    - industrial: IEC 61508 (SIL)
    - aerospace: DO-178C (DAL)
    - machinery: ISO 13849 (PL)
    - medical: IEC 62304
    - military: MIL-STD-882E

    The domain can be explicitly set or auto-detected from the system description.
    """

    def __init__(
        self,
        system_description: str,
        hazards: str,
        model: str = "openai:gpt-5-mini",
        domain: Optional[str] = None
    ):
        """Initialize the safety rating determination.

        Args:
            system_description: JSON string of system description
            hazards: JSON string of hazards list
            model: LLM model to use
            domain: Optional explicit domain (auto-detected if None)
        """
        self.system = json.loads(system_description)
        self.system_str = system_description
        self.hazards = json.loads(hazards)
        self.client = AiSuiteClient()
        self.model = model
        self.domain = domain
        self.strategy: Optional[SafetyRatingStrategy] = None
        self.detected_domain: Optional[str] = None
        self.detection_reasoning: Optional[str] = None

        # Initialize strategy
        self._init_strategy()

    def _init_strategy(self) -> None:
        """Initialize the appropriate strategy based on domain."""
        if self.domain:
            self.strategy = SafetyRatingFactory.get_strategy(self.domain)
            self.detected_domain = self.domain
        else:
            # Auto-detect domain using LLM
            classification = SafetyRatingFactory.detect_domain(
                self.system_str,
                model=self.model
            )
            self.detected_domain = classification.get("domain", "industrial")
            self.detection_reasoning = classification.get("reasoning", "")
            self.strategy = SafetyRatingFactory.get_strategy(self.detected_domain)

    def get_domain_info(self) -> Dict[str, str]:
        """Get information about the detected/selected domain."""
        return {
            "domain": self.detected_domain,
            "standard_name": self.strategy.standard_name,
            "standard_code": self.strategy.standard_code,
            "reasoning": self.detection_reasoning or "Explicitly selected"
        }

    def generate_batch(self, hazards_batch: List[Dict], result_queue: q.Queue) -> None:
        """Generate safety ratings for a batch of hazards.

        Args:
            hazards_batch: List of hazard dictionaries
            result_queue: Queue to put results in
        """
        user_prompt = self.strategy.get_user_prompt(
            system=json.dumps(self.system),
            hazards=hazards_batch
        )

        try:
            output = self.client.generate_response_json(
                prompt=user_prompt,
                model=self.model,
                temperature=1.0,
                system_message=self.strategy.get_system_prompt(),
                schema=self.strategy.get_schema(),
            )
            result_queue.put(json.loads(output))

        except (JSONDecodeError, ValidationError) as e:
            result_queue.put({})
            raise e

    def generate(self, batch_size: int = 5) -> str:
        """Generate safety ratings for all hazards.

        Args:
            batch_size: Number of hazards to process per batch

        Returns:
            JSON string of the generated safety assessments
        """
        all_hazards = self.hazards.get("hazard_list", [])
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
        assessment_key = self.strategy.assessment_key

        while not results_queue.empty():
            result = results_queue.get()
            if result and assessment_key in result:
                final_results.extend(result[assessment_key])

        # Return with metadata about the standard used
        output = {
            "standard": self.strategy.standard_name,
            "standard_code": self.strategy.standard_code,
            "domain": self.detected_domain,
            "assessment_key": assessment_key,
            "rating_field": self.strategy.rating_field,
            assessment_key: final_results
        }

        return json.dumps(output)

    def verify_results(self, results_json: str) -> List[Dict]:
        """Verify the generated results against the standard's rules.

        Args:
            results_json: JSON string of results to verify

        Returns:
            List of verification errors (empty if all valid)
        """
        results = json.loads(results_json)
        assessment_key = self.strategy.assessment_key
        assessments = results.get(assessment_key, [])

        errors = []
        for i, assessment in enumerate(assessments):
            verification = self.strategy.verify_rating(assessment)
            if not verification.get("valid", True):
                errors.append({
                    "index": i,
                    "hazard": assessment.get("hazard_description", "Unknown")[:50],
                    **verification
                })

        return errors