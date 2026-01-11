import json
from typing import Optional, Dict, Type, List

from .base import SafetyRatingStrategy
from .automotive import ASILStrategy
from .industrial import SILStrategy
from .aerospace import DALStrategy
from .machinery import PLStrategy
from .medical import MedicalSafetyStrategy
from .military import MILStrategy

from src.config.JSON_schemas import DomainClassificationOutput
from src.config.prompts import DOMAIN_CLASSIFICATION_SYSTEM_PROMPT, DOMAIN_CLASSIFICATION_USER_PROMPT


class SafetyRatingFactory:
    """Factory for creating appropriate safety rating strategies.

    This factory provides methods to:
    - Get a strategy by explicit domain name
    - Auto-detect domain from system description using LLM classification
    - List available domains and their strategies
    """

    # Map domain names to strategy classes
    _STRATEGIES: Dict[str, Type[SafetyRatingStrategy]] = {
        "automotive": ASILStrategy,
        "industrial": SILStrategy,
        "aerospace": DALStrategy,
        "machinery": PLStrategy,
        "medical": MedicalSafetyStrategy,
        "military": MILStrategy,
    }

    @classmethod
    def get_strategy(cls, domain: str) -> SafetyRatingStrategy:
        """Get a strategy instance by explicit domain name.

        Args:
            domain: Domain name (e.g., 'automotive', 'medical', 'aerospace')

        Returns:
            An instance of the appropriate SafetyRatingStrategy

        Raises:
            ValueError: If domain is not recognized
        """
        domain_lower = domain.lower().strip()
        strategy_class = cls._STRATEGIES.get(domain_lower)

        if strategy_class:
            return strategy_class()

        # Provide helpful error message
        available = cls.list_available_domains()
        raise ValueError(
            f"Unknown domain: '{domain}'. "
            f"Available domains: {', '.join(available)}"
        )

    @classmethod
    def detect_domain(cls, system_description: str, model: str = "openai:gpt-5-mini") -> Dict[str, str]:
        """Detect domain from system description using LLM classification.

        Args:
            system_description: Text description of the system
            model: LLM model to use for classification

        Returns:
            Dictionary with 'domain' and 'reasoning' keys
        """
        from src.aisuite_client import AiSuiteClient

        client = AiSuiteClient()

        user_prompt = DOMAIN_CLASSIFICATION_USER_PROMPT.format(
            system_description=system_description
        )

        try:
            response = client.generate_response_json(
                prompt=user_prompt,
                model=model,
                temperature=1,
                system_message=DOMAIN_CLASSIFICATION_SYSTEM_PROMPT,
                schema=DomainClassificationOutput
            )
            result = json.loads(response)
            return result
        except Exception as e:
            # Fallback to industrial (most general) on error
            print(f"Domain classification failed: {e}. Defaulting to 'industrial'.")
            return {
                "domain": "industrial",
                "reasoning": f"Classification failed ({str(e)}), defaulting to IEC 61508 as the most general standard."
            }

    @classmethod
    def get_strategy_for_system(
        cls,
        system_description: str,
        explicit_domain: Optional[str] = None,
        model: str = "openai:gpt-5-mini"
    ) -> SafetyRatingStrategy:
        """Get appropriate strategy, auto-detecting if domain not specified.

        Args:
            system_description: Text description of the system
            explicit_domain: Optional explicit domain override
            model: LLM model to use for classification (if auto-detecting)

        Returns:
            An instance of the appropriate SafetyRatingStrategy
        """
        if explicit_domain:
            return cls.get_strategy(explicit_domain)

        classification = cls.detect_domain(system_description, model)
        detected_domain = classification.get("domain", "industrial")
        print(f"Auto-detected domain: {detected_domain}")
        print(f"Reasoning: {classification.get('reasoning', 'N/A')}")

        return cls.get_strategy(detected_domain)

    @classmethod
    def list_available_domains(cls) -> List[str]:
        """List available domain names.

        Returns:
            List of domain names
        """
        return list(cls._STRATEGIES.keys())

    @classmethod
    def get_strategy_info(cls, domain: str) -> Dict[str, any]:
        """Get detailed information about a strategy.

        Args:
            domain: Domain name

        Returns:
            Dictionary with strategy information
        """
        strategy = cls.get_strategy(domain)
        return {
            "standard_name": strategy.standard_name,
            "standard_code": strategy.standard_code,
            "domain": strategy.domain,
            "levels": strategy.levels,
            "parameters": strategy.parameters,
            "assessment_key": strategy.assessment_key,
            "rating_field": strategy.rating_field,
        }

    @classmethod
    def get_all_strategies_info(cls) -> List[Dict[str, any]]:
        """Get information about all available strategies.

        Returns:
            List of dictionaries with strategy information
        """
        return [cls.get_strategy_info(domain) for domain in cls.list_available_domains()]

    # Map standard_code to domain for reverse lookup
    _STANDARD_CODE_TO_DOMAIN: Dict[str, str] = {
        "ASIL": "automotive",
        "SIL": "industrial",
        "DAL": "aerospace",
        "PL": "machinery",
        "IEC62304": "medical",
        "MIL-STD-882E": "military",
    }

    @classmethod
    def is_high_criticality(cls, rating: str, standard_code: str) -> bool:
        """Check if a rating is high criticality for its standard.

        Args:
            rating: The rating value (e.g., "D", "SIL 3", "DAL A")
            standard_code: The standard code (e.g., "ASIL", "SIL", "DAL")

        Returns:
            True if high criticality, False otherwise
        """
        domain = cls._STANDARD_CODE_TO_DOMAIN.get(standard_code.upper())
        if not domain:
            return False
        try:
            strategy = cls.get_strategy(domain)
            return strategy.is_high_criticality(rating)
        except (ValueError, Exception):
            return False
