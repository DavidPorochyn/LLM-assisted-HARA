# file: modules/hara_view.py
import streamlit as st
import textwrap
import graphviz
import src.database as _db
import re

# =========================================================================
# Graph generation
# =========================================================================

def wrap_text(text, width=40, point_size=10):
    """
    Wrap text for Graphviz HTML labels.
    Dedent, wrap lines, and wrap each line in FONT.
    """
    if not text:
        return ""

    # Wrap text to the desired width
    wrapped_lines = textwrap.fill(text, width=width).splitlines()

    # Wrap each line in FONT
    return "".join(
        f'<FONT POINT-SIZE="{point_size}">{line}</FONT><BR ALIGN="LEFT"/>'
        for line in wrapped_lines
    )
    
def clean_html(html_str):
    """
    Removes whitespace between HTML tags to prevent Graphviz layout issues.
    
    1. strip(): Removes leading/trailing whitespace from the full string.
    2. re.sub(): Replaces '> whitespace <' with '><'.
    """
    return re.sub(r'>\s+<', '><', html_str.strip())

# Helper function to generate the graph (keeps the render function clean)
def _generate_hara_graph(hazard_id, data_manager: _db.SafetyDataManager):
    # 1. FETCH DATA 
    hazard = data_manager.view_load_hazard(hazard_id)
    try:
        sil = data_manager.view_load_assessment(hazard_id)
    except KeyError:
        sil = {
            "rating" : "not rated"
        }
    try:
        physical = data_manager.view_load_physical(hazard_id)
    except KeyError:
        physical = {
            "physical_value": "-",
            "impact_class": "-"
        }

    failure_modes = data_manager.view_load_hazard_failure_modes(hazard_id)

    # Fetch Safety Goals
    try:
        safety_goals = data_manager.view_load_safety_goals(hazard_id)
    except (AttributeError, KeyError):
        safety_goals = []

    dot = graphviz.Digraph(comment=hazard['id'])
    dot.attr(rankdir='LR', ranksep='0.8', nodesep='0.5')
    dot.attr(splines='ortho') # Orthogonal lines for engineering diagrams

    # ---------------------------------------------------------
    # ZONE 1: INPUTS (Failure Modes)
    # ---------------------------------------------------------
    with dot.subgraph(name='cluster_inputs') as c:
        for fm in failure_modes:
            fm_html = f'''<
                <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="4" BGCOLOR="white">
                    <TR>
                        <TD ALIGN="LEFT" BGCOLOR="{"#EF245A"}">
                            <FONT><b>ID: {fm['id']}</b></FONT>
                        </TD> 
                    </TR>
                    <TR>
                        <TD ALIGN="LEFT">
                            <FONT>Actuator: {fm['actuator']}</FONT>
                        </TD>
                    </TR>
                    <TR>
                        <TD ALIGN="LEFT">
                            <FONT>Mode: {fm['failure_mode']}</FONT>
                        </TD>
                    </TR>
                    <TR>
                        <TD ALIGN="LEFT">
                            {wrap_text(fm["failure_description"], width=50)}
                        </TD>
                    </TR>
                </TABLE>>'''
            
            fm_html = clean_html(fm_html)
            # Simple note shape for inputs
            c.node(fm["id"], fm_html, shape='plaintext')
            c.edge(fm['id'], hazard['id'], color='#888888')
    
    # ---------------------------------------------------------
    # ZONE 2: THE HAZARD (The Hero Node)
    # ---------------------------------------------------------
    
    header_desc_html = wrap_text(hazard['description'], width=50) # Wrap at 50 chars

    physical_value_html = wrap_text(physical["physical_value"], width=30)
    physical_impact_html = wrap_text(physical["impact_class"], width=50)

    assessment_fields_html = []
    for f in sil:
        col = f'''
            <TD ALIGN="LEFT">
                <FONT>{f}: {sil[f]}</FONT>
            </TD>
        '''
        assessment_fields_html.append(col)

    assessment_html = "".join(assessment_fields_html)

    label_head = f'''<
    <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="4" BGCOLOR="white">
        <TR>
            <TD ALIGN="LEFT" BGCOLOR="{"#2472EF"}">
                <FONT><b>ID: {hazard['id']}</b></FONT>
            </TD>
        </TR> 
        <TR>
            <TD>
                <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" BGCOLOR="white">         
                    <TR>
                        {assessment_html}
                    </TR>
                </TABLE>
            </TD>
        </TR>
        <TR>
            <TD ALIGN="LEFT">
                {header_desc_html} 
            </TD>
        </TR>
        <TR>
            <TD>
                <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" BGCOLOR="white">         
                    <TR>
                        <TD ALIGN="LEFT">
                            <b>Physical value</b>
                        </TD>
                    </TR>
                    <TR>
                        <TD ALIGN="LEFT">
                            {physical_impact_html}
                        </TD> 
                        <TD ALIGN="LEFT">
                            {physical_value_html} 
                        </TD>
                    </TR>
                </TABLE>
            </TD>
        </TR> 
    </TABLE>>'''

    label_html = clean_html(label_head)

    dot.node(hazard['id'], label_html, shape='plaintext')

    # ---------------------------------------------------------
    # ZONE 3: SAFETY GOALS 
    # ---------------------------------------------------------
    for i, sg in enumerate(safety_goals):
        sg_id = sg.get('id')
        sg_desc = sg.get('goal_description')
        
        # We group the SG in a cluster
        with dot.subgraph(name=f'cluster_goal_{i}') as c:
            c.attr(label='Safety Chain', style='dashed', color='grey')
            
            # --- 3. Safety Goal Node ---
            sg_html_raw = f'''<
                <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="4" BGCOLOR="white">
                    <TR>
                        <TD ALIGN="LEFT" BGCOLOR="{"#00CC66"}">
                            <FONT><b>{sg_id}</b></FONT>
                        </TD>
                    </TR>
                    <TR>
                        <TD ALIGN="LEFT">
                            {wrap_text(sg_desc, width=50)}
                        </TD>
                    </TR>
                </TABLE>>'''
            
            sg_html = clean_html(sg_html_raw)
            c.node(sg_id, sg_html, shape='plaintext')
            
            # Link Hazard -> SG
            dot.edge(hazard['id'], sg_id, penwidth='2.0')

    # ---------------------------------------------------------
    # ZONE 4: SAFETY REQUIREMENTS (Implementation)
    # ---------------------------------------------------------
    with dot.subgraph(name='cluster_requirements') as c_req:
        c_req.attr(label='Requirements', style='dashed', color='grey')
        
        drawn_reqs = set() # Avoid duplicates if multiple SGs link to same Req

        for sg in safety_goals:
            sg_id = sg.get('id')
            # Fetch Safety Reqs
            reqs = data_manager.view_load_safety_requirements(sg_id)
            
            for req in reqs:
                req_id = req.get('id')
                # If we haven't drawn this requirement yet, create the node
                if req_id not in drawn_reqs:
                    req_desc = req.get('description')
                    alloc = req.get('allocation')

                    allocations_html = []
                    for a in alloc:
                        col = f'''
                            <TD ALIGN="LEFT">
                                <FONT>{a}</FONT>
                            </TD>
                        '''
                        allocations_html.append(col)

                    allocations_html = "".join(allocations_html)
                    
                    sr_html_raw = f'''<
                    <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="4" BGCOLOR="white">
                        <TR>
                            <TD ALIGN="LEFT" BGCOLOR="{"#e6f3ff"}">
                                <FONT><b>{req_id}</b></FONT>
                            </TD>
                        </TR>
                        <TR>
                            <TD ALIGN="LEFT">
                                {wrap_text(req_desc, width=40)}
                            </TD>
                        </TR>
                        <TR>
                            <TD ALIGN="RIGHT">
                                <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" BGCOLOR="white">         
                                    <TR>
                                        <TD ALIGN="LEFT">
                                            <b>Allocations</b>
                                        </TD>
                                    </TR>
                                    <TR>
                                        {allocations_html}
                                    </TR>
                                </TABLE>
                            </TD>
                        </TR>
                    </TABLE>>'''
                    
                    sr_html = clean_html(sr_html_raw)
                    c_req.node(req_id, sr_html, shape='plaintext')
                    drawn_reqs.add(req_id)
                
                # Create Edge SG -> SR
                dot.edge(sg_id, req_id)
    
    return dot
    


# =========================================================================
# Ui rendering
# =========================================================================

# The Main Entry Point for this Tab
def render_inspector_tab(data_manager):
    """
    Renders the entire HARA verification UI.
    args:
        data_manager: Your class/object that holds the HARA data
    """
    st.header("Hazard Analysis Verification")
    
    # 1. Layout
    col_list, col_graph = st.columns([1, 2])

    # 2. Left Column Logic
    with col_list:
        def format_hazard_option(hazard):
            # Create a "Synthetic Title"
            # distinct ID + first 40 chars + ellipsis
            short_desc = textwrap.shorten(hazard['description'], width=40, placeholder="...")
            
            # Add a status icon for extra utility
            #icon = "🟢" if hazard['status'] == 'closed' else "🔴"
            icon = "🔴" 
            
            return f"{icon} | {short_desc}"

        hazards = data_manager.view_get_hazards_or_default()
        selected_hazard = st.radio("Select Hazard", options=hazards, format_func=format_hazard_option)
    
    # 3. Right Column Logic
    with col_graph:
        
        # Call internal helper
        if selected_hazard:
            graph = _generate_hara_graph(selected_hazard["hazard_id"], data_manager)
            st.graphviz_chart(graph)
        
            # Verification buttons
            if st.button("Approve"):
                data_manager.approve_hazard(selected_hazard)
                st.success("Verified!")