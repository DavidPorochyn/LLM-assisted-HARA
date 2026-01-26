"""
HARA Tool - Hazard Analysis and Risk Assessment

Streamlit-based UI with database-only persistence.
Refactored to use modular components.
"""

import streamlit as st
import fakeredis

from src.aisuite_client import AiSuiteClient
from src.database import SafetyDataManager
from src.ui_components.hazard_inspector import render_inspector_tab
from src.ui_components.sidebar import show_db_status
from src.ui_components.results_tab import render_results_tab
from src.ui_components.steps import (
    SystemStep,
    HazardsStep,
    SafetyRatingStep,
    PhysicalStep,
    FailuresStep,
    GoalsStep,
    RequirementsStep,
)

# =============================================================================
# Constants
# =============================================================================
DEFAULT_MODEL = "openai:gpt-5-mini"
PROJECT_ID = "0"
TOOL_VERSION = "Alpha"

# =============================================================================
# Page Configuration
# =============================================================================
st.set_page_config(page_title="HARA", layout="wide")
st.title("HARA")

# =============================================================================
# Database & Client Setup
# =============================================================================
@st.cache_resource
def get_cached_db_service() -> SafetyDataManager:
    """Get cached database service instance using fakeredis."""
    redis_client = fakeredis.FakeRedis(decode_responses=True)
    return SafetyDataManager(redis_client)

db = get_cached_db_service()
client = AiSuiteClient()

# =============================================================================
# Sidebar
# =============================================================================
show_db_status(db)

# =============================================================================
# Session State Initialization
# =============================================================================
if "session_id" not in st.session_state:
    st.session_state["session_id"] = "tempSessionId"

# Initialize feedback keys
for key in [
    "system_desc",
    "system_feedback",
    "hazards_feedback",
    "physical_feedback",
    "failures_feedback",
    "safety_goals_feedback",
    "safety_requirements_feedback",
]:
    st.session_state.setdefault(key, "")

st.session_state.setdefault("safety_domain", "auto")
st.session_state.setdefault("use_uml", False)

# =============================================================================
# Create Tabs
# =============================================================================
tabs = st.tabs([
    "1: System & Persons",
    "2: Hazards",
    "3: Safety Rating",
    "4: Physical Impacts",
    "5: Failure Modes",
    "6: Safety Goals",
    "7: Safety Requirements",
    "8: Results",
    "9: Hazard Inspector",
])

# =============================================================================
# Render Tabs
# =============================================================================
session_id = st.session_state.session_id

with tabs[0]:
    SystemStep(db, client, DEFAULT_MODEL).render()

with tabs[1]:
    HazardsStep(db, client, PROJECT_ID, session_id, TOOL_VERSION).render()

with tabs[2]:
    SafetyRatingStep(db, client, DEFAULT_MODEL).render()

with tabs[3]:
    PhysicalStep(db, client, DEFAULT_MODEL).render()

with tabs[4]:
    FailuresStep(db, client, DEFAULT_MODEL).render()

with tabs[5]:
    GoalsStep(db, client, DEFAULT_MODEL).render()

with tabs[6]:
    RequirementsStep(db, client, DEFAULT_MODEL).render()

with tabs[7]:
    render_results_tab(db)

with tabs[8]:
    render_inspector_tab(db)
