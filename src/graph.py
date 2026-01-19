import json
import os
import unicodedata
import networkx as nx
from pyvis.network import Network
from src.safety_rating import SafetyRatingFactory

class SafetyGraphVisualizer:

    def __init__(self, output_file="system_visualization.html"):
        self.output_file = output_file

        self.G = nx.DiGraph()

        self.colors = {
            "component": "#4dabf7",
            "person": "#ffd43b",
            "hazard": "#ff6b6b",
            "failure": "#ffa94d",
            "physical": "#cc5de8",
            "safety_rating": "#20c997",
            "safety_goal": "#339af0",
            "safety_req": "#f06595"
        }

    def _add_node(self, node_id, label, title, group, shape="dot", **kwargs):
        """
        Helper to add a node if it doesn't already exist.
        """
        if not self.G.has_node(node_id):
            self.G.add_node(
                node_id,
                label=label,
                title=title,
                color=self.colors.get(group, "#dddddd"),
                group=group,
                shape=shape,
                **kwargs
            )

    def _normalize_string(self, s: str) -> str:
        """
        Normalize a string by replacing Unicode characters with ASCII equivalents.
        """
        if not s:
            return s
        normalized = unicodedata.normalize('NFKC', s)
        replacements = {
            '\u2011': '-', '\u2010': '-', '\u2012': '-', '\u2013': '-', '\u2014': '-',
            '\u2018': "'", '\u2019': "'", '\u201c': '"', '\u201d': '"', '\u00a0': ' ',
        }
        for unicode_char, ascii_char in replacements.items():
            normalized = normalized.replace(unicode_char, ascii_char)
        return normalized

    def _find_node_by_group(self, search_term: str, group: str) -> str:
        """
        Find a node ID by searching within a specific group.
        Prioritizes:
        1. Exact Match
        2. Case-insensitive Match
        3. Unambiguous Partial Match (search_term is a substring of exactly one candidate)
        """
        if not search_term:
            return None

        # Check if exact match exists AND belongs to the correct group
        if self.G.has_node(search_term):
            node_data = self.G.nodes[search_term]
            if node_data.get('group') == group:
                return search_term

        candidates = [
            node_id for node_id, data in self.G.nodes(data=True)
            if data.get('group') == group
        ]

        if not candidates:
            return None

        normalized_search = self._normalize_string(search_term)
        normalized_search_lower = normalized_search.lower()
        
        # 1. Try exact normalized match
        for candidate in candidates:
            if self._normalize_string(candidate) == normalized_search:
                return candidate
        
        # 2. Try case-insensitive normalized match
        for candidate in candidates:
            if self._normalize_string(candidate).lower() == normalized_search_lower:
                return candidate

        # 3. Try partial match (search_term inside candidate) - STRICTLY UNAMBIGUOUS
        partial_matches = []
        for candidate in candidates:
            if normalized_search_lower in self._normalize_string(candidate).lower():
                partial_matches.append(candidate)
        
        if len(partial_matches) == 1:
            return partial_matches[0]
        elif len(partial_matches) > 1:
            print(f"Ambiguous partial match for '{search_term}': found {len(partial_matches)} candidates. Skipping link.")

        return None
    
    def _parse_to_list(self, value):
        """
        Helper to ensure value is a list of strings.
        If it's a comma-separated string, split it.
        If it's a list, return it.
        """
        if not value:
            return []
        if isinstance(value, str):
            return [x.strip() for x in value.split(',') if x.strip()]
        if isinstance(value, list):
            results = []
            for item in value:
                if isinstance(item, str):
                    results.extend([x.strip() for x in item.split(',') if x.strip()])
                elif item:
                    results.append(str(item))
            return results
        return [str(value)]

    def _extract_list_from_field(self, data, field_name, key_if_dict="description"):
        """
        Robustly extract a LIST of strings from a field.
        Used for fields specified as Lists (e.g., person_affected, allocation).
        """
        value = data.get(field_name)
        if not value:
            return []
        
        items = value if isinstance(value, list) else [value]
        
        results = []
        for item in items:
            text = None
            if isinstance(item, str):
                text = item
            elif isinstance(item, dict):
                text = item.get(key_if_dict)
            
            if text:
                results.extend(self._parse_to_list(text))
                
        return results

    def _extract_single_from_field(self, data, field_name, key_if_dict="description"):
        """
        Robustly extract a SINGLE string from a field.
        Used for fields specified as Single (e.g., hazard, actuator, safety_goal).
        """
        value = data.get(field_name)
        if not value:
            return None
        
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            return value.get(key_if_dict)
        
        # Fallback if it's a list (take first item if user data is messy, or stringify)
        if isinstance(value, list) and len(value) > 0:
            item = value[0]
            if isinstance(item, str): return item
            if isinstance(item, dict): return item.get(key_if_dict)
            
        return str(value)

    def load_system_components(self, system_definition_json):
        """
        Load system components.
        Spec: 'components' is a JSON list.
        """
        raw_components = system_definition_json.get("components", [])
        components = raw_components

        for comp in components:
            self._add_node(
                node_id=comp,
                label=comp,
                title=f"Component: {comp}",
                group="component",
                shape="box"
            )

    def load_persons_at_risk(self, persons_data):
        """
        Load persons at risk.
        Spec: 'persons_at_risk' is a JSON list.
        """
        raw_persons = persons_data.get("persons_at_risk", [])
        persons = self._parse_to_list(raw_persons)

        for person in persons:
            self._add_node(
                node_id=person,
                label=person,
                title=f"Person at Risk: {person}",
                group="person",
                shape="ellipse"
            )

    def load_hazards(self, hazards_data):
        """
        Load hazards.
        Spec: 
        - description: Single
        - hazard_category: Single
        - person_affected: List
        """
        hazard_list = hazards_data.get("hazard_list", [])

        for i, hazard in enumerate(hazard_list):
            desc = hazard.get("description", "Unknown Hazard")
            category = hazard.get("hazard_category", "General")
            
            # List
            persons_affected_list = self._extract_list_from_field(hazard, "person_affected")

            hazard_id = desc
            short_label = (desc[:40] + '..') if len(desc) > 40 else desc

            self._add_node(
                node_id=hazard_id,
                label=short_label,
                title=f"<b>Hazard:</b> {desc}<br><b>Category:</b> {category}",
                group="hazard",
                shape="triangle"
            )

            for p in persons_affected_list:
                matched_person = self._find_node_by_group(p, "person")
                if matched_person:
                    self.G.add_edge(hazard_id, matched_person, title="Affects")

    def load_physical_hazards(self, physical_data):
        """
        Load physical hazards.
        Spec:
        - physical_value: Single
        - hazard: Single
        """
        items = physical_data.get("physical_hazards", [])

        for i, item in enumerate(items):
            # Single
            hazard_ref = self._extract_single_from_field(item, "hazard")
            val = item.get("physical_value")

            phy_id = f"PHY_{i}_{val[:10]}"

            self._add_node(
                node_id=phy_id,
                label=val,
                title=f"Physical Impact: {val}",
                group="physical",
                shape="diamond"
            )

            if hazard_ref:
                matched_hazard = self._find_node_by_group(hazard_ref, "hazard")
                if matched_hazard:
                    self.G.add_edge(matched_hazard, phy_id, title="Results in Impact")

    def load_failure_modes(self, failure_data):
        """
        Load failure modes.
        Spec:
        - failure_mode: Single
        - failure_description: Single
        - actuator: Single
        - hazard: Single
        """
        if "failure_modes" in failure_data:
            items = failure_data["failure_modes"]
        elif isinstance(failure_data, list):
            items = failure_data
        else:
            items = []

        for i, failure in enumerate(items):
            mode = failure.get("failure_mode", "Unknown Mode")
            fail_desc = failure.get("failure_description", "")
            
            # Singles
            actuator_name = self._extract_single_from_field(failure, "actuator")
            hazard_ref = self._extract_single_from_field(failure, "hazard", key_if_dict="description")

            fail_id = f"FM_{i}_{mode}"

            self._add_node(
                node_id=fail_id,
                label=mode,
                title=f"<b>Failure Mode:</b> {mode}<br><b>Desc:</b> {fail_desc}<br><b>Actuator:</b> {actuator_name}",
                group="failure"
            )

            if hazard_ref:
                matched_hazard = self._find_node_by_group(hazard_ref, "hazard")
                if matched_hazard:
                    self.G.add_edge(fail_id, matched_hazard, title="Causes Hazard")

            if actuator_name:
                matched_actuator = self._find_node_by_group(actuator_name, "component")
                if matched_actuator:
                    self.G.add_edge(matched_actuator, fail_id, title="Has Failure Mode")

    def load_safety_rating(self, rating_data):
        """
        Load safety rating from multi-domain safety rating determination.
        Supports: ASIL, SIL, DAL, PL, Medical classification, RAC.

        Expected data format from SafetyRatingDetermination:
        - standard: Standard name (e.g., "ISO 26262")
        - standard_code: Short code (e.g., "ASIL", "SIL")
        - assessment_key: Key for assessments list (e.g., "asil_assessment")
        - rating_field: Field name for rating value (e.g., "asil", "sil")
        - [assessment_key]: List of assessments with hazard_description, rating, reasoning

        High criticality ratings are colored red.
        """
        if isinstance(rating_data, list):
            # Legacy format: direct list of assessments (assume SIL)
            items = rating_data
            standard_code = "SIL"
            rating_field = "sil"
        else:
            # New multi-domain format
            standard_code = rating_data.get("standard_code", "SIL")
            assessment_key = rating_data.get("assessment_key", "sil_assessment")
            rating_field = rating_data.get("rating_field", "sil")
            items = rating_data.get("assessments") or rating_data.get(assessment_key, [])

        for i, item in enumerate(items):
            hazard_ref = self._extract_single_from_field(item, "hazard_description")
            rating_val = item.get("rating") or item.get(rating_field)
            reasoning = item.get("reasoning")

            rating_id = f"{standard_code}_{i}_{rating_val}"
            label = f"{standard_code} {rating_val}"

            is_high_risk = SafetyRatingFactory.is_high_criticality(str(rating_val), standard_code)
            node_color = "#e74c3c" if is_high_risk else self.colors.get("safety_rating", "#20c997")

            if not self.G.has_node(rating_id):
                self.G.add_node(
                    rating_id,
                    label=label,
                    title=f"<b>Rating:</b> {label}<br><b>High Risk:</b> {'Yes' if is_high_risk else 'No'}<br><b>Reasoning:</b> {reasoning}",
                    color=node_color,
                    group="safety_rating",
                    shape="circle"
                )

            if hazard_ref:
                matched_hazard = self._find_node_by_group(hazard_ref, "hazard")
                if matched_hazard:
                    edge_color = "#e74c3c" if is_high_risk else "#888888"
                    self.G.add_edge(
                        matched_hazard,
                        rating_id,
                        title="Rated as" + (" (HIGH RISK)" if is_high_risk else ""),
                        color=edge_color,
                        width=3 if is_high_risk else 1
                    )

    def load_safety_goals(self, goals_data):
        """
        Load Safety Goals.
        Spec:
        - goal_description: Single
        - hazard: Single
        """
        items = goals_data.get("safety_goals", [])

        for i, goal in enumerate(items):
            desc = goal.get("goal_description")
            # Single
            hazard_ref = self._extract_single_from_field(goal, "hazard", key_if_dict="description")

            goal_id = f"SG_{i}"
            short_label = (desc[:30] + '..') if len(desc) > 30 else desc

            self._add_node(
                node_id=goal_id,
                label=short_label,
                title=f"<b>Safety Goal:</b> {desc}",
                group="safety_goal",
                shape="hexagon",
                goal_description_raw=desc
            )

            if hazard_ref:
                matched_hazard = self._find_node_by_group(hazard_ref, "hazard")
                if matched_hazard:
                    self.G.add_edge(goal_id, matched_hazard, title="Mitigates")

    def load_safety_requirements(self, reqs_data):
        """
        Load Safety Requirements.
        Updated Spec (JSON Schema):
        - description: Single (string)
        - safety_goal: Array of strings
        - allocation: Array of strings
        """
        items = reqs_data.get("safety_requirements", [])

        sg_lookup = {
            data['goal_description_raw']: node_id
            for node_id, data in self.G.nodes(data=True)
            if data.get('group') == 'safety_goal' and 'goal_description_raw' in data
        }

        for i, req in enumerate(items):
            desc = req.get("description")
            
            # --- UPDATED LOGIC START ---
            # Extract lists directly. The new schema guarantees these are arrays of strings.
            # We avoid _extract_list_from_field because it splits strings by commas, 
            # which breaks atomic strings in the new list format.
            target_goals = req.get("safety_goal", [])
            # Fallback for safety: if it happens to be a single string, wrap it.
            if isinstance(target_goals, str): 
                target_goals = [target_goals]
            
            allocations = req.get("allocation", [])
            if isinstance(allocations, str):
                allocations = [allocations]
            # --- UPDATED LOGIC END ---

            req_id = f"SR_{i}"
            short_label = (desc[:30] + '..') if len(desc) > 30 else desc

            self._add_node(
                node_id=req_id,
                label=short_label,
                title=f"<b>Requirement:</b> {desc}",
                group="safety_req",
                shape="box"
            )

            # Link to Safety Goals
            for target_goal in target_goals:
                matched_goal_id = None
                
                # 1. Exact lookup in our pre-built map
                if target_goal in sg_lookup:
                    matched_goal_id = sg_lookup[target_goal]
                
                # 2. Heuristic Matching (Normalized/Partial)
                if not matched_goal_id:
                    goal_descriptions = list(sg_lookup.keys())
                    normalized_goal = self._normalize_string(target_goal)
                    normalized_goal_lower = normalized_goal.lower()
                    
                    matched_desc = None
                    
                    # 2a. Normalized Match
                    for gd in goal_descriptions:
                        if self._normalize_string(gd) == normalized_goal:
                            matched_desc = gd
                            break
                    
                    # 2b. Case-insensitive Match
                    if not matched_desc:
                        for gd in goal_descriptions:
                            if self._normalize_string(gd).lower() == normalized_goal_lower:
                                matched_desc = gd
                                break
                    
                    # 2c. Partial Match
                    if not matched_desc:
                        partial_matches = []
                        for gd in goal_descriptions:
                            if normalized_goal_lower in self._normalize_string(gd).lower():
                                partial_matches.append(gd)
                        
                        if len(partial_matches) == 1:
                            matched_desc = partial_matches[0]
                        elif len(partial_matches) > 1:
                            print(f"Ambiguous partial match for requirement goal '{target_goal}': found {len(partial_matches)}.")

                    if matched_desc:
                        matched_goal_id = sg_lookup[matched_desc]

                if matched_goal_id:
                    self.G.add_edge(req_id, matched_goal_id, title="Derives from")
                else:
                    print(f"Warning: Could not link Requirement '{req_id}' to Goal: '{target_goal[:20]}...' (No match found)")

            # Link to Allocations
            for component_name in allocations:
                matched_component = self._find_node_by_group(component_name, "component")
                if matched_component:
                    self.G.add_edge(req_id, matched_component, title="Allocated to")
                else:
                     print(f"Warning: Could not link Requirement '{req_id}' to Component: '{component_name[:50]}...' (No match found)")

    def generate_html(self, output_path):
        """
        Generate the HTML visualization.
        """
        net = Network(height="900px", width="100%", bgcolor="#222222", font_color="white", select_menu=True, cdn_resources='remote')
        net.from_nx(self.G)

        net.set_options("""
                var options = {
                  "physics": {
                    "enabled": true,
                    "stabilization": {
                      "enabled": true,
                      "iterations": 1000,
                      "updateInterval": 25,
                      "onlyDynamicEdges": false,
                      "fit": true
                    },
                    "barnesHut": {
                      "gravitationalConstant": -8000,
                      "centralGravity": 0.3,
                      "springLength": 95,
                      "springConstant": 0.04,
                      "damping": 0.9,
                      "avoidOverlap": 0.2
                    },
                     "minVelocity": 0.75
                  }
                }
                """)

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        net.save_graph(output_path)
        print(f"Successfully saved graph to: {output_path}")

    def run_pipeline_visualization(self, outputs_dir="../../outputs"):
        """
        Run the full pipeline visualization.
        """
        current_script_dir = os.path.dirname(os.path.abspath(__file__))

        src_dir = os.path.dirname(current_script_dir)

        project_root = os.path.dirname(src_dir)

        outputs_dir = os.path.join(project_root, "rcs-llm-1/outputs")

        if not os.path.exists(outputs_dir):
            print(f"ERROR: Outputs directory not found at: {outputs_dir}")
            return

        def safe_load(filename):
            path = os.path.join(outputs_dir, filename)
            if os.path.exists(path):
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            print(f"Warning: {filename} not found.")
            return {}

        self.load_system_components(safe_load("step1_system.json"))

        self.load_persons_at_risk(safe_load("step2_persons.json"))

        self.load_hazards(safe_load("step3_hazards.json"))

        self.load_physical_hazards(safe_load("step4_physical_impacts.json"))
        self.load_failure_modes(safe_load("step5_failure_modes.json"))
        self.load_safety_rating(safe_load("step3_safety_rating.json"))


        self.load_safety_goals(safe_load("step7_safety_goals.json"))
        self.load_safety_requirements(safe_load("step7_safety_requirements.json"))

        outputs_dir = os.path.join(project_root, "rcs-llm-1/outputs")
        print(f"DEBUG: Output dir target: {outputs_dir}")

        if not os.path.exists(outputs_dir):
            print(f"ERROR: 'outputs' directory not found at {outputs_dir}")
            return
        output_path = os.path.join(outputs_dir, "safety_pipeline_graph.html")

        self.generate_html(output_path)

if __name__ == "__main__":

    viz = SafetyGraphVisualizer()
    viz.run_pipeline_visualization()