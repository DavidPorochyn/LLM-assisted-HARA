"""Configuration dataclass for HARA steps."""
from dataclasses import dataclass, field
from typing import Callable, Any


@dataclass
class StepConfig:
    """Configuration for a HARA step."""
    # Basic info
    step_number: int
    title: str
    description: str

    # Session state keys
    feedback_key: str

    # Database operations
    get_data_func: Callable  # Function to get current data
    save_data_func: Callable  # Function to save data
    save_raw_func: Callable | None = None  # Optional raw save function
    sanitize_func: Callable | None = None  # Optional sanitization

    # Prerequisites - list of (check_func, warning_message) tuples
    prerequisites: list[tuple[Callable, str]] = field(default_factory=list)

    # Editor configuration
    editor_columns: list[str] = field(default_factory=list)
    editor_column_config: dict = field(default_factory=dict)
    editor_key: str = ""

    # Import configuration
    import_list_key: str | None = None  # e.g., "hazard_list", "failures"

    # Output parsing
    output_default_key: str = "items"  # Default key for empty output

    # Feedback placeholder
    feedback_placeholder: str = "Enter your feedback..."
