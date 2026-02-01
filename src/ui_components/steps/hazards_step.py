"""Hazards identification step for HARA UI."""
import json
import streamlit as st
from typing import Any

from ..base_step import BaseHARAStep
from ..step_config import StepConfig
from ..json_utils import to_json
from ..master_detail_editor import EditField
from src.hazards import Hazards
from src.sanatize import sanatize_hazards


class HazardsStep(BaseHARAStep):
    """Hazards identification step."""

    HAZARD_CATEGORIES = [
        "electrical",
        "mechanical",
        "chemical",
        "thermal",
        "biological",
        "information",
    ]

    def __init__(self, db, client, project_id: str, session_id: str, tool_version: str):
        config = StepConfig(
            step_number=2,
            title="Hazard Identification",
            description="Uses System + Persons from Step 1",
            feedback_key="hazards_feedback",
            get_data_func=db.view_get_hazards_raw,
            save_data_func=db.view_save_hazards,
            save_raw_func=db.view_save_hazards_raw,
            sanitize_func=sanatize_hazards,
            prerequisites=[
                (lambda: bool(db.view_get_system_or_default().get("name")),
                 "Please complete Step 1 first."),
            ],
            editor_columns=["hazard_id", "description", "hazard_category"],
            editor_column_config={
                "hazard_id": st.column_config.TextColumn("ID", width="small", disabled=True),
                "description": st.column_config.TextColumn("Description", width="large"),
                "hazard_category": st.column_config.TextColumn("Category", width="medium"),
                "person_affected": st.column_config.TextColumn("Person affected", width="medium"),
            },
            editor_id_field="hazard_id",
            editor_edit_fields=[
                EditField(key="hazard_id", label="ID", field_type="readonly"),
                EditField(key="hazard_category", label="Category", field_type="input"),
                EditField(key="person_affected", label="Person Affected", field_type="area", height=68),
                EditField(key="description", label="Description", field_type="area", height=150),
            ],
            editor_key="hazards_editor",
            import_list_key="hazard_list",
            output_default_key="hazard_list",
            feedback_placeholder="E.g. Add missing hazard category, clarify descriptions, remove duplicates...",
        )
        super().__init__(config, db, client)
        self.project_id = project_id
        self.session_id = session_id
        self.tool_version = tool_version

    def render_pre_generate(self):
        """Add hazard categories selector before generate button."""
        if "hazard_categories" not in st.session_state:
            st.session_state.hazard_categories = self.HAZARD_CATEGORIES.copy()

        st.multiselect(
            "Hazard Categories",
            options=self.HAZARD_CATEGORIES,
            default=st.session_state.hazard_categories,
            key="hazard_categories",
            help="Select which hazard categories to analyze. Each category will be evaluated by a specialized expert.",
        )

    def _create_generator(self) -> Any:
        system_data = self.db.view_get_system_or_default()
        persons_data = {"persons_at_risk": system_data.get("people", [])}
        categories = st.session_state.get("hazard_categories", self.HAZARD_CATEGORIES)
        return Hazards(to_json(system_data), to_json(persons_data), categories=categories)

    def _get_previous_data_for_improve(self) -> Any:
        return self.db.view_get_hazards_raw()

    def _has_previous_data(self, data: Any) -> bool:
        return bool(data.get("hazard_list"))

    def _post_generate(self, data: dict):
        system_data = self.db.view_get_system_or_default()
        persons_data = {"persons_at_risk": system_data.get("people", [])}
        categories = st.session_state.get("hazard_categories", self.HAZARD_CATEGORIES)

        self._log_event("run_step", {
            "step": "hazards",
            "system": system_data,
            "persons": persons_data,
            "hazard_categories": categories,
            "hazards_out": data,
            "source": "generate",
        })

    def _post_improve(self, data: dict, feedback: str):
        system_data = self.db.view_get_system_or_default()
        persons_data = {"persons_at_risk": system_data.get("people", [])}
        categories = st.session_state.get("hazard_categories", self.HAZARD_CATEGORIES)
        prev_raw = self.db.view_get_hazards_raw()

        self._log_event("improve", {
            "step": "hazards",
            "system": system_data,
            "persons": persons_data,
            "hazard_categories": categories,
            "hazards_before": prev_raw,
            "user_feedback": feedback,
            "hazards_after": data,
            "source": "improve",
        })

    def _process_edited_data(self, updated: list[dict]) -> list[dict]:
        return sanatize_hazards(updated)
