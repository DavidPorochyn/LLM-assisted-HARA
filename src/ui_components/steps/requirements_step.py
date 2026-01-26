"""Safety requirements step for HARA UI."""
import json
import streamlit as st
from typing import Any

from ..base_step import BaseHARAStep
from ..step_config import StepConfig
from ..json_utils import to_json
from ..common_widgets import show_save_result
from src.safety_requirements import SafetyRequirementsGenerator
from src.sanatize import sanatize_safety_requirements
from src.editors import edit_records_table, debug_json


class RequirementsStep(BaseHARAStep):
    """Safety requirements step - needs to parse semicolon/comma separated fields."""

    def __init__(self, db, client, model: str):
        config = StepConfig(
            step_number=7,
            title="Safety Requirements",
            description="Uses System, actuator failure modes and safety goals.",
            feedback_key="safety_requirements_feedback",
            get_data_func=db.view_get_requirements_or_default,
            save_data_func=db.view_save_requirements,
            sanitize_func=sanatize_safety_requirements,
            prerequisites=[
                (lambda: bool(db.view_get_failures_raw().get("failures")),
                 "Please complete previous steps first."),
            ],
            editor_columns=["requirement_id", "description", "safety_goal", "allocation"],
            editor_column_config={
                "requirement_id": st.column_config.TextColumn("ID", width="small", disabled=True),
                "description": st.column_config.TextColumn("Description", width="large"),
                "safety_goal": st.column_config.TextColumn("Safety Goals", width="medium"),
                "allocation": st.column_config.TextColumn("Allocation", width="medium"),
            },
            editor_key="safety_requirements_editor",
            output_default_key="safety_requirements",
            feedback_placeholder="E.g. Remove irrelevant requirements, change requirements...",
        )
        super().__init__(config, db, client)
        self.model = model

    def _create_generator(self) -> Any:
        system_data = self.db.view_get_system_or_default()
        goals_data = self.db.view_get_goals_or_default()
        failures_raw = self.db.view_get_failures_raw()
        return SafetyRequirementsGenerator(
            model=self.model,
            system_description=to_json(system_data),
            safety_goals=to_json(goals_data),
            actuator_failures=to_json(failures_raw),
        )

    def _get_previous_data_for_improve(self) -> Any:
        return self.db.view_get_requirements_or_default()

    def _has_previous_data(self, data: Any) -> bool:
        if isinstance(data, dict):
            return bool(data.get("safety_requirements"))
        return bool(data)

    def _run_improve(self, prev_data: Any, feedback: str) -> Any:
        """Custom improve that sets previous output."""
        generator = self._create_generator()
        generator.output = json.dumps(prev_data)
        return generator.improve(user_feedback=feedback)

    def render_editor(self, data: list[dict]):
        """Custom editor that parses semicolon/comma separated fields back to lists."""
        with st.form("safety_requirements_edit_form", border=True):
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
                reqs_list = []
                for row in updated:
                    # Parse safety_goal back to list (separated by semicolon)
                    sg_str = row.get("safety_goal", "")
                    safety_goals = [g.strip() for g in sg_str.split(";") if g.strip()]

                    # Parse allocation back to list (separated by comma)
                    alloc_str = row.get("allocation", "")
                    allocations = [a.strip() for a in alloc_str.split(",") if a.strip()]

                    reqs_list.append({
                        "description": row.get("description", ""),
                        "safety_goal": safety_goals,
                        "allocation": allocations,
                    })
                reqs_to_save = {"safety_requirements": reqs_list}
                success, err, _ = self.db.view_save_requirements(reqs_to_save)
                show_save_result(success, err)
