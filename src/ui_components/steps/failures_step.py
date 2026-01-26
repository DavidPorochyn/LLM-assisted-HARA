"""Failure modes step for HARA UI."""
import json
import streamlit as st
from typing import Any

from ..base_step import BaseHARAStep
from ..step_config import StepConfig
from ..json_utils import to_json
from ..common_widgets import show_save_result
from src.actuators import FailureModeGenerator
from src.sanatize import sanatize_failures
from src.editors import debug_json


class FailuresStep(BaseHARAStep):
    """Failure modes identification step - has custom editor with truncation."""

    def __init__(self, db, client, model: str):
        config = StepConfig(
            step_number=5,
            title="Actuator Failure Modes",
            description="Uses System, Persons, Hazards and Physical Impacts.",
            feedback_key="failures_feedback",
            get_data_func=db.view_get_failures_raw,
            save_data_func=lambda d: db.view_save_failures(sanatize_failures(d)),
            save_raw_func=db.view_save_failures_raw,
            sanitize_func=sanatize_failures,
            prerequisites=[
                (lambda: bool(db.view_get_system_or_default().get("name")),
                 "Please complete Step 1 (System) first."),
                (lambda: bool(db.view_get_hazards_raw().get("hazard_list")),
                 "Please complete Step 2 (Hazards) first."),
                (lambda: bool(db.view_get_physical_raw().get("physical_hazards")),
                 "Please complete Step 4 (Physical Impacts) first."),
            ],
            editor_key="failures_editor",
            import_list_key="failures",
            output_default_key="failures",
            feedback_placeholder="E.g. Remove irrelevant modes, add missing actuators, fix failure_mode labels...",
        )
        super().__init__(config, db, client)
        self.model = model

    def _create_generator(self) -> Any:
        system_obj = self.db.view_get_system_or_default()
        hazards_raw = self.db.view_get_hazards_raw()
        physical_raw = self.db.view_get_physical_raw()
        persons_obj = {"persons_at_risk": system_obj.get("people", [])}
        return FailureModeGenerator(
            model=self.model,
            system_description=to_json(system_obj),
            persons=to_json(persons_obj),
            hazards=to_json(hazards_raw),
            physical_hazards=to_json(physical_raw),
        )

    def _run_generate(self) -> Any:
        """Custom generate that passes max_failures parameter."""
        generator = self._create_generator()
        return generator.generate(5)

    def _get_previous_data_for_improve(self) -> Any:
        return self.db.view_get_failures_raw()

    def _has_previous_data(self, data: Any) -> bool:
        return bool(data.get("failures"))

    def _run_improve(self, prev_data: Any, feedback: str) -> Any:
        """Custom improve that sets previous output."""
        generator = self._create_generator()
        generator.output = json.dumps(prev_data, indent=2)
        return generator.improve(user_feedback=feedback)

    def _render_editor_section(self):
        """Custom editor for failure modes."""
        st.subheader("Intermediate Results")

        failures_obj = sanatize_failures(self.db.view_get_failures_or_default())

        if not failures_obj:
            st.info("No failure modes yet.")
            return

        updated = st.data_editor(
            failures_obj,
            width="stretch",
            hide_index=True,
            num_rows="dynamic",
            column_config={
                "actuator": st.column_config.TextColumn("Actuator", width="medium"),
                "failure_mode": st.column_config.TextColumn("Failure mode", width="small"),
                "failure_description": st.column_config.TextColumn("Failure description", width="large"),
                "hazard_description": st.column_config.TextColumn("Hazard", width="large"),
                "hazard_category": st.column_config.TextColumn("Category", width="small"),
                "person_affected": st.column_config.TextColumn("Person", width="small"),
            },
            key="failures_editor",
        )

        if st.button("Save edits", key="failures_save"):
            new_failures = []
            for row in updated:
                actuator = (row.get("actuator") or "").strip()
                failure_mode = (row.get("failure_mode") or "").strip()
                failure_description = (row.get("failure_description") or "").strip()

                if not actuator and not failure_mode and not failure_description:
                    continue

                new_failures.append({
                    "actuator": actuator,
                    "failure_mode": failure_mode,
                    "failure_description": failure_description,
                    "hazard_description": (row.get("hazard_description") or "").strip(),
                    "hazard_category": (row.get("hazard_category") or "").strip(),
                    "person_affected": (row.get("person_affected") or "").strip(),
                })

            failures = sanatize_failures(new_failures)
            success, err, _ = self.db.view_save_failures(failures)
            show_save_result(success, err)

        debug_json(failures_obj, label="Raw Failure Modes JSON (debug)")
