"""Safety rating determination step for HARA UI."""
import streamlit as st
from typing import Any

from ..base_step import BaseHARAStep
from ..step_config import StepConfig
from ..json_utils import to_json, parse_json_output
from ..common_widgets import show_save_result
from ..master_detail_editor import render_master_detail_editor, EditField
from src.safety_rating import SafetyRatingDetermination, SafetyRatingFactory
from src.sanatize import sanatize_safety_rating
from src.editors import edit_records_table, debug_json


class SafetyRatingStep(BaseHARAStep):
    """Safety rating determination step - has domain selector."""

    def __init__(self, db, client, model: str):
        config = StepConfig(
            step_number=3,
            title="Safety Rating Determination",
            description="Determines safety ratings based on the appropriate industry standard for your system.",
            feedback_key="safety_rating_feedback",
            get_data_func=lambda: db.view_load_assessments()[0] or [],
            save_data_func=db.view_save_assessments,
            save_raw_func=db.view_save_assessments_raw,
            sanitize_func=None,  # Custom handling
            prerequisites=[
                (lambda: bool(db.view_get_system_or_default().get("name")),
                 "Please complete Step 1 (System) first."),
                (lambda: bool(db.view_get_hazards_raw().get("hazard_list")),
                 "Please complete Step 2 (Hazards) first."),
            ],
            editor_key="safety_rating_editor",
            output_default_key="assessments",
            feedback_placeholder="E.g. Adjust severity ratings, modify controllability assessments...",
        )
        super().__init__(config, db, client)
        self.model = model
        self._domain_info = None

    def render_pre_generate(self):
        """Add domain selector before generate button."""
        domain_options = {
            "auto": "Auto-detect (recommended)",
            "automotive": "Automotive (ISO 26262 - ASIL)",
            "industrial": "Industrial (IEC 61508 - SIL)",
            "aerospace": "Aerospace (DO-178C - DAL)",
            "machinery": "Machinery (ISO 13849 - PL)",
            "medical": "Medical Devices (IEC 62304)",
            "military": "Military/Defense (MIL-STD-882E)",
        }

        st.session_state.setdefault("safety_domain", "auto")
        st.selectbox(
            "Select Domain",
            options=list(domain_options.keys()),
            format_func=lambda x: domain_options[x],
            key="safety_domain",
            help="Choose the industry domain for safety rating, or let the system auto-detect based on your system description.",
        )

    def _run_generate(self) -> Any:
        """Custom generation with domain selection."""
        system_obj = self.db.view_get_system_or_default()
        hazards_raw = self.db.view_get_hazards_raw()

        domain = None if st.session_state.safety_domain == "auto" else st.session_state.safety_domain

        sr = SafetyRatingDetermination(
            system_description=to_json(system_obj),
            hazards=to_json(hazards_raw),
            model=self.model,
            domain=domain,
        )
        out = sr.generate()

        self._domain_info = sr.get_domain_info()
        if st.session_state.safety_domain == "auto":
            st.info(
                f"Detected domain: **{self._domain_info['domain']}** ({self._domain_info['standard_name']})\n\n"
                f"Reasoning: {self._domain_info['reasoning']}"
            )

        return out

    def _render_improve_section(self):
        """Safety rating step doesn't have improve - skip."""
        pass

    def _render_editor_section(self):
        """Custom editor for safety rating with master-detail pattern."""
        st.subheader("Intermediate Results")

        assessments = self.db.view_load_assessments()[0] or []
        rating_meta = self.db.view_load_safety_rating_meta()

        if not assessments:
            st.info("No safety rating data yet. Run Step 3 to generate.")
            return

        standard_code = rating_meta.get("standard_code", "SIL")
        rating_field = rating_meta.get("rating_field", "sil")

        def get_severity_key(item):
            rating = item.get("rating", "")
            try:
                domain = SafetyRatingFactory._STANDARD_CODE_TO_DOMAIN.get(standard_code.upper())
                if domain:
                    strategy = SafetyRatingFactory.get_strategy(domain)
                    return -strategy.get_level_index(rating)
            except Exception:
                pass
            return 0

        assessments_sorted = sorted(assessments, key=get_severity_key)

        # Build display columns dynamically based on available fields
        display_columns = ["hazard_description"]
        if assessments_sorted:
            param_cols = [
                k for k in assessments_sorted[0].keys()
                if k not in ["hazard_description", "hazard_id", "rating", "reasoning"]
            ]
            display_columns.extend(param_cols)
        display_columns.extend(["rating", "reasoning"])

        # Build edit fields - show rating-related fields conditionally
        edit_fields = [
            EditField(key="hazard_description", label="Hazard", field_type="readonly", height=100),
            EditField(key="severity", label="Severity (S)", field_type="input"),
            EditField(key="frequency", label="Exposure/Frequency (E/F)", field_type="input"),
            EditField(key="possibility", label="Controllability/Possibility (C/P)", field_type="input"),
            EditField(key="rating", label=f"{standard_code} Rating", field_type="input"),
            EditField(key="reasoning", label="Reasoning", field_type="area", height=200),
        ]

        def on_save(updated_data: list[dict]):
            before_state = {"meta": rating_meta, "assessments": assessments}
            rating_data = {
                **rating_meta,
                "assessments": updated_data,
            }
            success, err, _ = self.db.view_save_assessments(rating_data)
            if success:
                self._log_event(
                    "edit",
                    {
                        "before": before_state,
                        "after": rating_data,
                        "source": "manual_edit",
                    },
                )

        render_master_detail_editor(
            title=f"Review Safety Ratings ({standard_code})",
            state_key="safety_rating_editor",
            data_list=assessments_sorted,
            id_field="hazard_description",
            display_columns=display_columns,
            edit_fields=edit_fields,
            on_save=on_save,
        )

        debug_json({"meta": rating_meta, "assessments": assessments}, label="Raw Safety Rating JSON (debug)")

    def _render_import_section(self):
        """Custom import for safety rating."""
        from ..common_widgets import import_json_section
        from ..json_utils import import_json_file

        st.divider()
        st.subheader("Import from JSON")
        with st.form("import_rating_form", clear_on_submit=True):
            uploaded_rating = st.file_uploader(
                "Upload Safety Rating JSON file",
                type=["json"],
                key="import_rating",
                help="Import safety ratings from a JSON file",
            )
            if st.form_submit_button("Import Safety Rating"):
                if uploaded_rating is None:
                    st.warning("Please select a file first.")
                else:
                    data, err = import_json_file(uploaded_rating)
                    if err:
                        st.error(err)
                    elif data:
                        success, save_err, _ = self.db.view_save_assessments_raw(data)
                        if success:
                            assessments = data.get("assessments", data.get("sil_assessment", data.get("asil_assessment", [])))
                            st.success(f"Imported {len(assessments)} safety ratings!")
                            st.rerun()
                        else:
                            st.error(f"Failed to save: {save_err}")

    def _create_generator(self) -> Any:
        """Not used - custom _run_generate instead."""
        pass
