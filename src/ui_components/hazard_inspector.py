import streamlit as st
import streamlit.components.v1 as components
import textwrap
import graphviz
import src.database as _db
import re

# =========================================================================
# Interactive Rendering Helper (New)
# =========================================================================

def render_interactive_graphviz(dot, height=600):
    """
    Renders a Graphviz object as an interactive SVG with Pan/Zoom capabilities.
    """
    # 1. Convert Dot to SVG string
    # We use pipe() to get the SVG source code directly from the Graphviz engine
    try:
        svg_bytes = dot.pipe(format='svg')
        svg_str = svg_bytes.decode('utf-8')
    except Exception as e:
        st.error(f"Graphviz rendering failed. Ensure Graphviz is installed on the server. Error: {e}")
        st.graphviz_chart(dot) # Fallback to static
        return

    # 2. Clean SVG for responsiveness
    # Remove fixed width/height attributes so it scales with our JS container
    svg_str = re.sub(r'width="[^"]*"', '', svg_str, count=1)
    svg_str = re.sub(r'height="[^"]*"', '', svg_str, count=1)

    # 3. HTML/JS Wrapper for Pan/Zoom
    # This creates a container that captures mouse events to transform (scale/translate) the SVG
    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ margin: 0; padding: 0; overflow: hidden; font-family: sans-serif; }}
            #graph-container {{
                width: 100%;
                height: 100vh;
                overflow: hidden;
                background-color: #f8f9fa;
                border: 1px solid #ddd;
                border-radius: 4px;
                position: relative;
                cursor: grab;
            }}
            #graph-container:active {{ cursor: grabbing; }}
            #graph-content {{
                transform-origin: 0 0;
                transition: transform 0.1s ease-out;
            }}
            #controls {{
                position: absolute;
                bottom: 10px;
                right: 10px;
                background: white;
                padding: 5px;
                border: 1px solid #ccc;
                border-radius: 4px;
                z-index: 100;
                opacity: 0.8;
                font-size: 12px;
            }}
        </style>
    </head>
    <body>
        <div id="graph-container">
            <div id="graph-content">
                {svg_str}
            </div>
            <div id="controls">Scroll to Zoom • Drag to Pan</div>
        </div>

        <script>
            const container = document.getElementById('graph-container');
            const content = document.getElementById('graph-content');
            
            let state = {{
                scale: 1,
                panning: false,
                pointX: 0,
                pointY: 0,
                startX: 0,
                startY: 0
            }};

            // ZOOM (Wheel)
            container.addEventListener('wheel', (e) => {{
                e.preventDefault();
                const xs = (e.clientX - container.getBoundingClientRect().x - state.pointX) / state.scale;
                const ys = (e.clientY - container.getBoundingClientRect().y - state.pointY) / state.scale;
                
                const delta = e.deltaY > 0 ? 0.9 : 1.1;
                state.scale *= delta;
                
                // Limit zoom scaling
                state.scale = Math.min(Math.max(0.1, state.scale), 5);

                state.pointX = e.clientX - container.getBoundingClientRect().x - xs * state.scale;
                state.pointY = e.clientY - container.getBoundingClientRect().y - ys * state.scale;

                updateTransform();
            }});

            // PAN (Mouse Drag)
            container.addEventListener('mousedown', (e) => {{
                state.panning = true;
                state.startX = e.clientX - state.pointX;
                state.startY = e.clientY - state.pointY;
            }});

            window.addEventListener('mouseup', () => {{
                state.panning = false;
            }});

            window.addEventListener('mousemove', (e) => {{
                if (!state.panning) return;
                e.preventDefault();
                state.pointX = e.clientX - state.startX;
                state.pointY = e.clientY - state.startY;
                updateTransform();
            }});

            function updateTransform() {{
                content.style.transform = `translate(${{state.pointX}}px, ${{state.pointY}}px) scale(${{state.scale}})`;
            }}
            
            // Initial Center (Optional - simplistic centering)
            state.pointX = 20; 
            state.pointY = 20;
            updateTransform();
        </script>
    </body>
    </html>
    """

    # 4. Render via Streamlit Components
    components.html(html_code, height=height)

# =========================================================================
# Graph generation
# =========================================================================

def wrap_text(text, width=40, point_size=14):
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
                <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="10" BGCOLOR="white">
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
    <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="10" BGCOLOR="white">
        <TR>
            <TD ALIGN="LEFT" BGCOLOR="{"#2472EF"}">
                <FONT><b>ID: {hazard['id']}</b></FONT>
            </TD>
        </TR> 
        <TR>
            <TD>
                <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="4" BGCOLOR="white">         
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
            c.attr(label='Safety Goals', style='dashed', color='grey')
            
            # --- 3. Safety Goal Node ---
            sg_html_raw = f'''<
                <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="10" BGCOLOR="white">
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
                    <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="10" BGCOLOR="white">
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
                                <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0"  CELLPADDING="4" BGCOLOR="white">         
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
            return f"{short_desc}"

        hazards = data_manager.view_get_hazards_or_default()
        selected_hazard = st.radio("Select Hazard", options=hazards, format_func=format_hazard_option)
    
    # 3. Right Column Logic
    with col_graph:
        
        # Call internal helper
        if selected_hazard:
            try:
                # 1. Generate the DOT object
                graph = _generate_hara_graph(selected_hazard["hazard_id"], data_manager)
                
                # 2. Render it INTERACTIVELY instead of statically
                render_interactive_graphviz(graph, height=700)
                
            except Exception as e:
                st.error(f"Error generating graph: {e}")