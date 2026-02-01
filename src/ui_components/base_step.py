"""Base class for HARA step UI components."""
import json
import streamlit as st
from abc import ABC, abstractmethod
from typing import Any

from .step_config import StepConfig
from .json_utils import parse_json_output
from .common_widgets import (
    show_save_result,
    prerequisite_check,
    feedback_textarea,
    import_json_section,
)
from .master_detail_editor import render_master_detail_editor, EditField
from src.editors import edit_records_table, debug_json
from src.logging import log_event


class BaseHARAStep(ABC):
    """Base class for HARA step UI components."""

    def __init__(self, config: StepConfig, db, client=None):
        self.config = config
        self.db = db
        self.client = client

    def render(self):
        """Main render method - orchestrates the full step UI."""
        st.header(f"Step {self.config.step_number}: {self.config.title}")
        st.write(self.config.description)

        self.render_pre_generate()
        self._render_generate_section()
        self._render_improve_section()
        self._render_editor_section()
        self._render_import_section()

    def render_pre_generate(self):
        """Override to add custom UI before generate button."""
        pass

    def _render_generate_section(self):
        """Render the generate button and logic."""
        if st.button(f"Run Step {self.config.step_number} (Generate {self.config.title})"):
            checks = [(func(), msg) for func, msg in self.config.prerequisites]
            if not prerequisite_check(checks):
                return

            with st.spinner(f"Generating {self.config.title.lower()}..."):
                output = self._run_generate()

            if output is None:
                return

            data = parse_json_output(output, self.config.output_default_key)
            if isinstance(data, str):
                st.error("Model returned invalid JSON.")
                return

            save_func = self.config.save_raw_func or self.config.save_data_func
            result = save_func(data)
            success = result[0] if isinstance(result, tuple) else result
            err = result[1] if isinstance(result, tuple) and len(result) > 1 else ""
            if success:
                self._log_event(
                    "run_step",
                    {
                        "out": data,
                        "source": "generate",
                    },
                )


            show_save_result(success, err, f"{self.config.title} generated and saved!")


    def _run_generate(self) -> Any:
        """Run the generation. Override for custom generation logic."""
        generator = self._create_generator()
        return generator.generate()

    def _render_improve_section(self):
        """Render the improve feedback section."""
        st.subheader(f"Improve {self.config.title}")

        feedback = feedback_textarea(
            self.config.feedback_key,
            self.config.feedback_placeholder
        )

        if st.button(f"Improve {self.config.title}"):
            prev_data = self._get_previous_data_for_improve()

            if not self._has_previous_data(prev_data):
                st.warning(f"Generate {self.config.title.lower()} first before improving.")
                return

            fb = feedback.strip()
            if not fb:
                st.warning("Enter feedback or leave section unused to skip.")
                return

            with st.spinner(f"Improving {self.config.title.lower()}..."):
                improved = self._run_improve(prev_data, fb)

            if improved is None:
                return

            data = parse_json_output(improved, self.config.output_default_key)
            if isinstance(data, str):
                st.error("Model returned invalid JSON.")
                return

            save_func = self.config.save_raw_func or self.config.save_data_func
            result = save_func(data)
            success = result[0] if isinstance(result, tuple) else result
            err = result[1] if isinstance(result, tuple) and len(result) > 1 else ""

            if success:
                self._log_event(
                    "improve",
                    {
                        "before": prev_data,
                        "user_feedback": fb,
                        "after": data,
                        "source": "improve",
                    },
                )

            show_save_result(success, err, f"{self.config.title} improved and saved!")


    def _get_previous_data_for_improve(self) -> Any:
        """Get previous data for improvement. Override if needed."""
        return self.config.get_data_func()

    def _run_improve(self, prev_data: Any, feedback: str) -> Any:
        """Run the improvement. Override for custom improvement logic."""
        generator = self._create_generator()
        generator.output = json.dumps(prev_data)
        return generator.improve(user_feedback=feedback)

    def _render_editor_section(self):
        """Render the intermediate results editor."""
        st.subheader("Intermediate Results")

        raw_data = self.config.get_data_func()
        if self.config.sanitize_func:
            data = self.config.sanitize_func(raw_data)
        else:
            data = raw_data

        if not data or (isinstance(data, list) and len(data) == 0):
            st.info(f"No {self.config.title.lower()} yet. Run Step {self.config.step_number} to generate.")
            return

        self.render_editor(data)
        debug_json(data, label=f"Raw {self.config.title} JSON (debug)")

    def render_editor(self, data: list[dict]):
        """Override to customize editor. Default uses master-detail editor."""
        before_raw = self.config.get_data_func()

        # Build edit fields from config
        edit_fields = self.config.editor_edit_fields
        if not edit_fields and self.config.editor_columns:
            # Fallback: auto-generate from editor_columns if edit_fields not specified
            edit_fields = [
                EditField(
                    key=col,
                    field_type="readonly" if self.config.editor_column_config.get(col, {}).get("disabled") else "input"
                )
                for col in self.config.editor_columns
            ]

        id_field = self.config.editor_id_field or (
            self.config.editor_columns[0] if self.config.editor_columns else "id"
        )

        def on_save(updated_data: list[dict]):
            processed = self._process_edited_data(updated_data)
            result = self.config.save_data_func(processed)
            success = result[0] if isinstance(result, tuple) else result
            err = result[1] if isinstance(result, tuple) and len(result) > 1 else ""

            if success:
                self._log_event(
                    "edit",
                    {
                        "before": before_raw,
                        "after": processed,
                        "source": "manual_edit",
                    },
                )

        render_master_detail_editor(
            title=f"Review {self.config.title}",
            state_key=self.config.editor_key,
            data_list=data,
            id_field=id_field,
            display_columns=self.config.editor_columns,
            edit_fields=edit_fields,
            on_save=on_save,
        )



    def _render_import_section(self):
        """Render the import from JSON section."""
        save_func = self.config.save_raw_func or self.config.save_data_func
        import_json_section(
            form_key=f"import_{self.config.editor_key}_form",
            uploader_key=f"import_{self.config.editor_key}",
            save_func=save_func,
            list_key=self.config.import_list_key,
            help_text=f"Import {self.config.title.lower()} from a JSON file",
        )

    @abstractmethod
    def _create_generator(self) -> Any:
        """Create and return the generator instance for this step."""
        pass

    def _has_previous_data(self, data: Any) -> bool:
        """Check if previous data exists. Override for custom logic."""
        if isinstance(data, dict):
            for key in ["hazard_list", "physical_hazards", "failures",
                        "safety_goals", "safety_requirements", "assessments"]:
                if data.get(key):
                    return True
            return bool(data.get("name"))
        return bool(data)

    def _process_edited_data(self, updated: list[dict]) -> Any:
        """Process edited data before saving. Override for custom transformation."""
        return updated

    def _log_event(self, event_type: str, payload: dict) -> None:
        print("log event base helper")
        try:
            log_event(
                event_type=event_type,
                project_id=st.session_state.get("project_id", "0"),
                session_id=st.session_state.get("session_id", "unknown-session"),
                step=self.config.editor_key,
                tool_version=st.session_state.get("tool_version", "Alpha"),
                payload=payload,
            )
        except Exception:
            pass
