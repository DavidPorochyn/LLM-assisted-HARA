"""Failure modes step for HARA UI."""
import json
import streamlit as st
from typing import Any

from ..base_step import BaseHARAStep
from ..step_config import StepConfig
from ..json_utils import to_json
from ..common_widgets import show_save_result
from ..master_detail_editor import EditField
from src.actuators import FailureModeGenerator
from src.sanatize import sanatize_failures
from src.editors import debug_json


class FailuresStep(BaseHARAStep):
    """Failure modes identification step."""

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
            editor_columns=["actuator", "failure_mode", "failure_description"],
            editor_id_field="actuator",
            editor_edit_fields=[
                EditField(key="actuator", label="Actuator", field_type="input"),
                EditField(key="failure_mode", label="Failure Mode", field_type="input"),
                EditField(key="failure_description", label="Failure Description", field_type="area", height=120),
                EditField(key="hazard_description", label="Linked Hazard", field_type="readonly", height=120),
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

    def _process_edited_data(self, updated: list[dict]) -> list[dict]:
        """Process edited data, filtering out empty rows."""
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
        return sanatize_failures(new_failures)

    def _post_edit(self, before: Any, after: Any):
        self._log_event(
            "edit",
            {
                "before": before,
                "after": after,
                "source": "manual_edit",
            },
        )
