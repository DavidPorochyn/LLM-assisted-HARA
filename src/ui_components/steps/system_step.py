"""System definition step for HARA UI."""
import json
import pandas as pd
import streamlit as st
from typing import Any

from ..base_step import BaseHARAStep
from ..step_config import StepConfig
from ..json_utils import parse_json_output
from ..common_widgets import show_save_result, feedback_textarea, import_json_section
from src.system_definition import SystemDefinition
from src.sanatize import sanatize_system
from src.editors import edit_string_list, debug_json
from src.logging import log_event

class SystemStep(BaseHARAStep):
    """System definition step - has custom structure (not list-based)."""

    def __init__(self, db, client, model: str):
        config = StepConfig(
            step_number=1,
            title="System Definition & Persons at Risk",
            description="**Describe your system in plain English or provide UML input.** "
                       "The model will extract a structured system description and the persons at risk.",
            feedback_key="system_feedback",
            get_data_func=db.view_get_system_or_default,
            save_data_func=db.view_save_system,
            sanitize_func=sanatize_system,
            prerequisites=[],  # No prerequisites for step 1
            editor_key="system",
            output_default_key="name",
            feedback_placeholder="E.g. Add missing components, clarify environment, expand people list...",
        )
        super().__init__(config, db, client)
        self.model = model

    def render(self):
        """Custom render for system step - different structure than other steps."""
        st.header(f"Step {self.config.step_number}: {self.config.title}")
        st.write(self.config.description)

        # UML toggle
        st.session_state.setdefault("use_uml", False)
        st.session_state.use_uml = st.toggle(
            "Use UML Input",
            value=st.session_state.use_uml,
            help="Enable this if your input is a UML diagram (XMI/JSON format)",
        )

        # System description input
        st.session_state.setdefault("system_desc", "")
        st.session_state.system_desc = st.text_area(
            "UML Input" if st.session_state.use_uml else "System Description",
            value=st.session_state.system_desc
            or "We develop a cargo drone transporting up to 5 kg with max speed 3 m/s...",
            height=180,
        )

        self._render_generate_section()

        self._render_improve_section()

        self._render_system_editor()

        self._render_import_section()

    def _log(self, event_type: str, payload: dict):
        log_event(
            event_type=event_type,
            project_id=st.session_state.get("project_id", "0"),
            session_id=st.session_state.get("session_id"),
            step="system",
            tool_version=st.session_state.get("tool_version", "Alpha"),
            payload=payload,
        )

    def _render_generate_section(self):
        """Custom generate for system step."""
        if st.button("Run Step 1 (Generate System + Persons)"):
            desc = st.session_state.system_desc.strip()
            if not desc:
                st.warning("Please enter a system description first.")
                return

            with st.spinner("Generating system description..."):
                sd = SystemDefinition(self.client)
                raw = sd.generate(desc, uml=st.session_state.use_uml, model=self.model)

            data = parse_json_output(raw, "name")
            if isinstance(data, str):
                st.error("Model returned invalid JSON.")
                return

            success, err = self.db.view_save_system(data)
            if success:
                self._log("generate", {"system_out": data, "use_uml": st.session_state.use_uml})

            show_save_result(success, err, "System and persons extracted and saved!")

    def _render_improve_section(self):
        """Custom improve for system step."""
        st.subheader("Improve System Definition")

        feedback = feedback_textarea(
            self.config.feedback_key,
            self.config.feedback_placeholder
        )

        if st.button("Improve System"):
            system = sanatize_system(self.db.view_get_system_or_default())

            system_before = dict(system)
            previous = json.dumps(system) if system.get("name") else ""

            if not previous:
                st.warning("Generate the system first before improving.")
                return

            fb = feedback.strip()
            if not fb:
                st.warning("Enter feedback or leave section unused to skip.")
                return

            with st.spinner("Improving system description..."):
                sd = SystemDefinition(self.client)
                improved_raw = sd.improve(previous_output=previous, feedback=fb, model=self.model)

            if isinstance(improved_raw, str):
                try:
                    improved_dict = json.loads(improved_raw)
                except Exception:
                    st.error("Improvement step returned invalid JSON; keeping previous version.")
                    return
            else:
                improved_dict = improved_raw

            if improved_dict:
                success, err = self.db.view_save_system(improved_dict)
                if success:
                    #print("success improve section")
                    self._log("improve", {
                        "system_before": system_before,
                        "user_feedback": fb,
                        "system_after": improved_dict,
                    })
                show_save_result(success, err, "System improved and saved!")


    def _render_system_editor(self):
        """Custom editor for system - uses dashboard style with tabs."""
        st.subheader("System Definition Dashboard")
        system = sanatize_system(self.db.view_get_system_or_default())
        system_before = dict(system)

        # Section 1: System Details (Name and Description)
        with st.container(border=True):
            new_name = st.text_input("System Name", value=system.get("name", ""))

            st.write("**System Description**")
            new_desc = st.text_area(
                "System Description",
                value=system.get("description", ""),
                height=300,
                label_visibility="collapsed",
                help="Describe the system structure and behavior here.",
            )

            # Auto-save name/description changes
            if new_name != system.get("name") or new_desc != system.get("description"):
                system["name"] = new_name
                system["description"] = new_desc
                self.db.view_save_system(system)

        st.markdown("### System Elements")

        # Section 2: Tabbed List Editors
        list_tabs = st.tabs([
            "🧩 Components",
            "⚡ Actuators",
            "🌍 Environment",
            "👥 People at Risk",
        ])

        def render_list_tab(tab, key: str, label: str):
            with tab:
                current_list = system.get(key, [])
                if not isinstance(current_list, list):
                    current_list = []

                # Ensure list items are strings
                clean_list = [str(x) for x in current_list if x is not None]

                # Create DataFrame with proper string type
                if clean_list:
                    df = pd.DataFrame({"Name": clean_list})
                    df["Name"] = df["Name"].astype(str)
                else:
                    df = pd.DataFrame({"Name": pd.Series(dtype="str")})

                updated_df = st.data_editor(
                    df,
                    num_rows="dynamic",
                    use_container_width=True,
                    key=f"editor_{key}",
                    hide_index=True,
                    height=400,
                    column_config={
                        "Name": st.column_config.TextColumn(
                            label,
                            width="large",
                            required=True,
                        )
                    },
                )

                new_list = [str(x) for x in updated_df["Name"].tolist() if str(x).strip()]

                if new_list != current_list:
                    system[key] = new_list
                    system_sanitized = sanatize_system(system)
                    success, err = self.db.view_save_system(system_sanitized)
                    if success:
                        self._log("edit", {"system_before": system_before, "system_after": system_sanitized})

        render_list_tab(list_tabs[0], "components", "Component Name")
        render_list_tab(list_tabs[1], "actuators", "Actuator Name")
        render_list_tab(list_tabs[2], "environment", "Environmental Factor")
        render_list_tab(list_tabs[3], "people", "Person / Group")

    def _render_import_section(self):
        """Import section for system."""
        import_json_section(
            form_key="import_system_form",
            uploader_key="import_system",
            save_func=self.db.view_save_system,
            help_text="Import a system definition from a JSON file",
        )

    def _create_generator(self) -> Any:
        """Not used for system step - custom generation logic."""
        return SystemDefinition(self.client)
