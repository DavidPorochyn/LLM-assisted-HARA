"""Physical impacts step for HARA UI."""
import json
import streamlit as st
from typing import Any

from ..base_step import BaseHARAStep
from ..step_config import StepConfig
from ..json_utils import to_json
from ..common_widgets import show_save_result
from src.physical import PhysicalImpactIdentifier
from src.sanatize import sanatize_physical_impacts
from src.editors import debug_json


class PhysicalStep(BaseHARAStep):
    """Physical impacts identification step - has custom editor with truncation."""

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

    def _render_editor_section(self):
        """Custom editor with truncated display and full-text expander."""
        st.subheader("Intermediate Results")

        physical_obj = sanatize_physical_impacts(self.db.view_get_physical_or_default())

        if not physical_obj:
            st.info("No physical impacts yet. Run Step 4 to generate.")
            return

        # Build view with truncated text
        view = []
        for i, r in enumerate(physical_obj):
            row_id = (r.get("hazard_id") or "").strip() or f"row_{i}"

            hazard = (r.get("hazard") or "").strip()
            harm = (r.get("harm_description") or "").strip()

            view.append({
                "_row_id": row_id,
                "hazard": hazard[:80] + ("..." if len(hazard) > 80 else ""),
                "harm_description": harm[:80] + ("..." if len(harm) > 80 else ""),
                "physical_value": (r.get("physical_value") or "").strip(),
                "impact_class": (r.get("impact_class") or "").strip(),
            })

        updated = st.data_editor(
            view,
            use_container_width=True,
            hide_index=True,
            num_rows="fixed",
            column_order=["hazard", "physical_value", "impact_class"],
            column_config={
                "hazard": st.column_config.TextColumn("Hazard", width="large", disabled=True),
                "physical_value": st.column_config.TextColumn("Physical value", width="large"),
                "impact_class": st.column_config.TextColumn("Impact class", width="small"),
            },
            key="physical_editor_v3",
        )

        if st.button("Save edits", key="physical_save_v3"):
            upd_by_id = {row["_row_id"]: row for row in updated}

            for i, r in enumerate(physical_obj):
                row_id = (r.get("hazard_id") or "").strip() or f"row_{i}"
                u = upd_by_id.get(row_id)
                if not u:
                    continue
                r["physical_value"] = (u.get("physical_value") or "").strip()
                r["impact_class"] = (u.get("impact_class") or "").strip()

            phys = sanatize_physical_impacts(physical_obj)
            success, err, _ = self.db.view_save_physical_impacts(phys)
            show_save_result(success, err)

        with st.expander("Show full text (read-only)"):
            for i, r in enumerate(physical_obj):
                st.markdown(f"**{i} - Hazard**")
                st.write(r.get("hazard", ""))
                st.markdown("**Harm**")
                st.write(r.get("harm_description", ""))
                st.markdown("---")

        debug_json(physical_obj, label="Raw Physical Impacts JSON (debug)")
