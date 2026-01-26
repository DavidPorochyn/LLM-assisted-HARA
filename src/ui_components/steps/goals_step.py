"""Safety goals step for HARA UI."""
import json
import streamlit as st
from typing import Any

from ..base_step import BaseHARAStep
from ..step_config import StepConfig
from ..json_utils import to_json
from ..common_widgets import show_save_result
from src.safety_goals import SafetyGoals
from src.sanatize import sanatize_safety_goals
from src.editors import edit_records_table, debug_json


class GoalsStep(BaseHARAStep):
    """Safety goals step - needs to transform edited data back to nested structure."""

    def __init__(self, db, client, model: str):
        config = StepConfig(
            step_number=6,
            title="Safety Goals",
            description="Determines safety goals using hazards.",
            feedback_key="safety_goals_feedback",
            get_data_func=db.view_get_goals_or_default,
            save_data_func=db.view_save_goals,
            sanitize_func=sanatize_safety_goals,
            prerequisites=[
                (lambda: bool(db.view_get_hazards_raw().get("hazard_list")),
                 "Please complete previous steps first."),
            ],
            editor_columns=["goal_id", "goal_description", "hazard_description", "hazard_category", "person_affected"],
            editor_column_config={
                "goal_id": st.column_config.TextColumn("ID", width="small", disabled=True),
                "goal_description": st.column_config.TextColumn("Goal Description", width="large"),
                "hazard_description": st.column_config.TextColumn("Hazard", width="medium"),
                "hazard_category": st.column_config.TextColumn("Category", width="small"),
                "person_affected": st.column_config.TextColumn("Person Affected", width="small"),
            },
            editor_key="safety_goals_editor",
            output_default_key="safety_goals",
            feedback_placeholder="E.g. Remove irrelevant goals, add missing goals...",
        )
        super().__init__(config, db, client)
        self.model = model

    def _create_generator(self) -> Any:
        system_data = self.db.view_get_system_or_default()
        hazards_raw = self.db.view_get_hazards_raw()
        return SafetyGoals(
            system_description=to_json(system_data),
            hazards_json=to_json(hazards_raw),
        )

    def _get_previous_data_for_improve(self) -> Any:
        return self.db.view_get_goals_or_default()

    def _has_previous_data(self, data: Any) -> bool:
        if isinstance(data, dict):
            return bool(data.get("safety_goals"))
        return bool(data)

    def _run_improve(self, prev_data: Any, feedback: str) -> Any:
        """Custom improve that sets previous output."""
        generator = self._create_generator()
        generator.output = json.dumps(prev_data)
        return generator.improve(user_feedback=feedback)

    def render_editor(self, data: list[dict]):
        """Custom editor that transforms data back to nested format on save."""
        with st.form("safety_goals_edit_form", border=True):
            updated = edit_records_table(
                self.config.title,
                data,
                columns=self.config.editor_columns,
                key=self.config.editor_key,
                column_config=self.config.editor_column_config,
            )
            submitted = st.form_submit_button("Save edits")
            if submitted:
                # Convert back to the original format for storage
                goals_list = []
                for row in updated:
                    goals_list.append({
                        "hazard": {
                            "description": row.get("hazard_description", ""),
                            "hazard_category": row.get("hazard_category", ""),
                            "person_affected": [p.strip() for p in row.get("person_affected", "").split(",") if p.strip()],
                            "importance_score": 0.0,
                        },
                        "goal_description": row.get("goal_description", ""),
                    })
                goals_to_save = {"safety_goals": goals_list}
                success, err, _ = self.db.view_save_goals(goals_to_save)
                show_save_result(success, err)
