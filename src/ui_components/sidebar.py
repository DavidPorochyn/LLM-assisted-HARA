"""Sidebar component for HARA UI."""
import streamlit as st
from src.database import SafetyDataManager


def show_db_status(db: SafetyDataManager):
    """Display database actions in sidebar."""
    with st.sidebar:
        st.subheader("Database")
        st.success("In-memory (fakeredis)", icon="✅")

        st.divider()

        # Database actions
        col1, col2 = st.columns(2)
        with col1:
            if st.button("Export All", help="Export all data to JSON files"):
                success, err = db.view_export_all_to_files()
                if success:
                    st.success("Exported to outputs/")
                else:
                    st.error(f"Export failed: {err}")

        with col2:
            if st.button("Clear DB", help="Clear all data from database"):
                success, err = db.view_clear_all_data()
                if success:
                    st.warning("Database cleared")
                    st.rerun()
                else:
                    st.error(f"Clear failed: {err}")
