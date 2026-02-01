"""Physical impacts step for HARA UI."""
import json
import streamlit as st
from typing import Any

from ..base_step import BaseHARAStep
from ..step_config import StepConfig
from ..json_utils import to_json
from ..common_widgets import show_save_result
from ..master_detail_editor import EditField
from src.physical import PhysicalImpactIdentifier
from src.sanatize import sanatize_physical_impacts
from src.editors import debug_json


class PhysicalStep(BaseHARAStep):
    """Physical impacts identification step."""

    def __init__(self, db, client, model: str):
        config = StepConfig(
            step_number=4,
            title="Physical Impacts",
            description="Maps each hazard to the physical value causing the harm.",
            feedback_key="physical_feedback",
            get_data_func=db.view_get_physical_raw,
            save_data_func=lambda d: db.view_save_physical_impacts(sanatize_physical_impacts(d)),
            save_raw_func=db.view_save_physical_impacts_raw,
            sanitize_func=sanatize_physical_impacts,
            prerequisites=[
                (lambda: bool(db.view_get_system_or_default().get("name")),
                 "Please complete Step 1 (System) first."),
                (lambda: bool(db.view_get_hazards_raw().get("hazard_list")),
                 "Please complete Step 2 (Hazards) first."),
            ],
            editor_columns=["hazard", "physical_value", "impact_class"],
            editor_id_field="hazard",
            editor_edit_fields=[
                EditField(key="hazard", label="Hazard", field_type="readonly", height=100),
                EditField(key="physical_value", label="Physical Value", field_type="area", height=100),
                EditField(key="impact_class", label="Impact Class", field_type="input"),
                EditField(key="harm_description", label="Harm Description", field_type="area", height=100),
            ],
            editor_key="physical_editor",
            import_list_key="physical_hazards",
            output_default_key="physical_hazards",
            feedback_placeholder="E.g. Correct physical_value, adjust impact_class, add missing hazards...",
        )
        super().__init__(config, db, client)
        self.model = model

    def _create_generator(self) -> Any:
        system_obj = self.db.view_get_system_or_default()
        hazards_raw = self.db.view_get_hazards_raw()
        persons_obj = {"persons_at_risk": system_obj.get("people", [])}
        return PhysicalImpactIdentifier(
            system_description=to_json(system_obj),
            persons=to_json(persons_obj),
            hazards=to_json(hazards_raw),
        )

    def _get_previous_data_for_improve(self) -> Any:
        return self.db.view_get_physical_raw()

    def _has_previous_data(self, data: Any) -> bool:
        return bool(data.get("physical_hazards"))

    def _run_improve(self, prev_data: Any, feedback: str) -> Any:
        """Custom improve that sets previous output."""
        generator = self._create_generator()
        generator.output = json.dumps(prev_data, indent=2)
        return generator.improve(user_feedback=feedback)

    def _process_edited_data(self, updated: list[dict]) -> list[dict]:
        """Process edited data, filtering out empty rows."""
        new_physicals = []
        for row in updated:
            hazard = (row.get("hazard") or "").strip()
            harm_description = (row.get("harm_description") or "").strip()

            if not hazard and not harm_description:
                continue

            new_physicals.append({
                "hazard": hazard,
                "harm_description": harm_description,
                "physical_value": (row.get("physical_value") or "").strip(),
                "impact_class": (row.get("impact_class") or "").strip(),
            })
        return sanatize_physical_impacts(new_physicals)
