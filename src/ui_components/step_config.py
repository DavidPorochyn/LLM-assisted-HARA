"""Configuration dataclass for HARA steps."""
from dataclasses import dataclass, field
from typing import Callable, Any


@dataclass
class StepConfig:
    """Configuration for a HARA step."""
    step_number: int
    title: str
    description: str

    feedback_key: str

    get_data_func: Callable
    save_data_func: Callable
    save_raw_func: Callable | None = None
    sanitize_func: Callable | None = None

    prerequisites: list[tuple[Callable, str]] = field(default_factory=list)

    editor_columns: list[str] = field(default_factory=list)
    editor_column_config: dict = field(default_factory=dict)
    editor_key: str = ""

    editor_id_field: str = ""
    editor_edit_fields: list = field(default_factory=list)

    import_list_key: str | None = None

    output_default_key: str = "items"

    feedback_placeholder: str = "Enter your feedback..."
