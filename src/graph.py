import json
import os
import unicodedata
import networkx as nx
from pyvis.network import Network
from src.vector_merge import VectorMerger

class ASILGraphVisualizer:

    def __init__(self, output_file= "system_visualization.html", similarity_threshold=0.9, model="openai:gpt-4o-mini"):
        self.output_file = output_file
        self.similarity_threshold = similarity_threshold
        self._vector_merger = VectorMerger(model)

        self.G = nx.DiGraph()

        self.colors = {
            "component": "#4dabf7",
            "person": "#ffd43b",
            "hazard": "#ff6b6b",
            "failure": "#ffa94d",
            "physical": "#cc5de8",
            "asil": "#20c997",
            "safety_goal": "#339af0",
            "safety_req": "#f06595"
        }

    def _add_node(self, node_id, label, title, group, shape="dot", **kwargs):
        """
        Helper to add a node if it doesn't already exist.
        :param self:
        :param node_id:
        :param label:
        :param title:
        :param group:
        :param shape:
        :return:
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
        Handles non-breaking hyphens, special quotes, etc.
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

    def _find_semantic_match(self, search_term: str, candidates: list, threshold: float = None) -> str:
        """
        Find the best semantically matching candidate using VectorMerger's cluster function.

        :param search_term: The term to search for
        :param candidates: List of candidate strings to match against
        :param threshold: Similarity threshold (0-1), defaults to self.similarity_threshold
        :return: Best matching candidate or None if no match above threshold
        """
        if not candidates or not search_term:
            return None

        if threshold is None:
            threshold = self.similarity_threshold

        all_items = [search_term] + candidates
        clusters = self._vector_merger.cluster(all_items, threshold)

        for cluster in clusters:
            if 0 in cluster:
                for idx in cluster:
                    if idx > 0:
                        return candidates[idx - 1]
                break

        return None

    def _find_node_by_group(self, search_term: str, group: str, threshold: float = None) -> str:
        """
        Find a node ID by searching within a specific group.
        First tries exact match, then normalized match, then falls back to semantic matching.

        :param search_term: The term to search for
        :param group: The node group to search within (e.g., 'hazard', 'person', 'component')
        :param threshold: Similarity threshold for semantic matching
        :return: node ID or None
        """
        if not search_term:
            return None

        if self.G.has_node(search_term):
            return search_term

        candidates = [
            node_id for node_id, data in self.G.nodes(data=True)
            if data.get('group') == group
        ]

        if not candidates:
            return None

        normalized_search = self._normalize_string(search_term)
        for candidate in candidates:
            if self._normalize_string(candidate) == normalized_search:
                return candidate

        match = self._find_semantic_match(search_term, candidates, threshold)
        if match:
            print(f"Semantic match: '{search_term[:45]}...' -> '{match[:45]}...'")
        return match

    def load_system_components(self, system_definition_json):
        """
        Load system components from the system definition JSON.
        :param self:
        :param system_definition_json: The system definition as a JSON object.
        :return: None
        """
        for comp in system_definition_json.get("components", []):
            self._add_node(
                node_id=comp,
                label=comp,
                title=f"Component: {comp}",
                group="component",
                shape="box"
            )

    def load_persons_at_risk(self, persons_data):
        """
        Load persons at risk from the persons data JSON.
        :param persons_data: The persons data as a JSON object.
        :return: None
        """
        for person in persons_data.get("persons_at_risk", []):
            self._add_node(
                node_id=person,
                label=person,
                title=f"Person at Risk: {person}",
                group="person",
                shape="ellipse"
            )

    def load_hazards(self, hazards_data):
        """
        Load hazards from the hazards data JSON and link to affected persons.
        :param hazards_data: The hazards data as a JSON object.
        :return: None
        """
        hazard_list = hazards_data.get("hazard_list", [])

        for i, hazard in enumerate(hazard_list):
            desc = hazard.get("description", "Unknown Hazard")
            category = hazard.get("hazard_category", "General")
            person_affected = hazard.get("person_affected")

            hazard_id = desc
            short_label = (desc[:40] + '..') if len(desc) > 40 else desc

            self._add_node(
                node_id=hazard_id,
                label=short_label,
                title=f"<b>Hazard:</b> {desc}<br><b>Category:</b> {category}",
                group="hazard",
                shape="triangle"
            )

            if person_affected:
                matched_person = self._find_node_by_group(person_affected, "person")
                if matched_person:
                    self.G.add_edge(hazard_id, matched_person, title="Affects")

    def load_physical_hazards(self, physical_data):
        """
        Load physical hazards from the physical data JSON and link to hazards.
        :param physical_data: The physical hazards data as a JSON object.
        :return: None
        """
        items = physical_data.get("physical_hazards", [])

        for i, item in enumerate(items):
            hazard_ref = item.get("hazard")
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
        Load failure modes from the failure data JSON and link to hazards and actuators.
        :param failure_data: The failure modes data as a JSON object.
        :return: None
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
            actuator = failure.get("actuator")

            hazard_obj = failure.get("hazard", {})
            hazard_ref = hazard_obj.get("description")

            fail_id = f"FM_{i}_{mode}"

            self._add_node(
                node_id=fail_id,
                label=mode,
                title=f"<b>Failure Mode:</b> {mode}<br><b>Desc:</b> {fail_desc}<br><b>Actuator:</b> {actuator}",
                group="failure"
            )

            if hazard_ref:
                matched_hazard = self._find_node_by_group(hazard_ref, "hazard")
                if matched_hazard:
                    self.G.add_edge(fail_id, matched_hazard, title="Causes Hazard")

            if actuator:
                matched_actuator = self._find_node_by_group(actuator, "component")
                if matched_actuator:
                    self.G.add_edge(matched_actuator, fail_id, title="Has Failure Mode")

    def load_asil_assessment(self, asil_data):
        """
        Load ASIL assessments from the ASIL data JSON and link to hazards.
        :param asil_data: The ASIL assessment data as a JSON object.
        :return: None
        """
        if isinstance(asil_data, list):
            items = asil_data
        else:
            items = asil_data.get("asil_assessment", [])

        for i, item in enumerate(items):
            hazard_ref = item.get("hazard_description")
            asil_val = item.get("asil")
            reasoning = item.get("reasoning")

            asil_id = f"ASIL_{i}_{asil_val}"
            label = f"ASIL {asil_val}"

            self._add_node(
                node_id=asil_id,
                label=label,
                title=f"<b>Rating:</b> {label}<br><b>Reasoning:</b> {reasoning}",
                group="asil",
                shape="circle"
            )

            if hazard_ref:
                matched_hazard = self._find_node_by_group(hazard_ref, "hazard")
                if matched_hazard:
                    self.G.add_edge(matched_hazard, asil_id, title="Rated as")

    def load_safety_goals(self, goals_data):
        """
        Load safety goals from the goals data JSON and link to hazards.
        :param goals_data: The safety goals data as a JSON object.
        :return: None
        """
        items = goals_data.get("safety_goals", [])

        for i, goal in enumerate(items):
            desc = goal.get("goal_description")
            hazard_obj = goal.get("hazard", {})
            hazard_ref = hazard_obj.get("description")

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
        Load safety requirements from the requirements data JSON and link to safety goals and components.
        :param reqs_data: The safety requirements data as a JSON object.
        :return: None
        """

        items = reqs_data.get("safety_requirements", [])


        sg_lookup = {
            data['goal_description_raw']: node_id
            for node_id, data in self.G.nodes(data=True)
            if data.get('group') == 'safety_goal' and 'goal_description_raw' in data
        }

        for i, req in enumerate(items):
            desc = req.get("description")
            target_goals = req.get("safety_goal", [])
            allocations = req.get("allocation", [])

            req_id = f"SR_{i}"
            short_label = (desc[:30] + '..') if len(desc) > 30 else desc

            self._add_node(
                node_id=req_id,
                label=short_label,
                title=f"<b>Requirement:</b> {desc}",
                group="safety_req",
                shape="box"
            )

            for goal_text in target_goals:
                print(f"Linking Requirement '{req_id}' to Goal: '{goal_text[:20]}...'")
                if goal_text in sg_lookup:
                    target_id = sg_lookup[goal_text]
                    self.G.add_edge(req_id, target_id, title="Derives from")
                else:
                    goal_descriptions = list(sg_lookup.keys())
                    normalized_goal = self._normalize_string(goal_text)
                    matched_goal_desc = None
                    for gd in goal_descriptions:
                        if self._normalize_string(gd) == normalized_goal:
                            matched_goal_desc = gd
                            break

                    if not matched_goal_desc:
                        matched_goal_desc = self._find_semantic_match(goal_text, goal_descriptions)
                        if matched_goal_desc:
                            print(f"Semantic match: '{goal_text[:30]}...' -> '{matched_goal_desc[:30]}...'")

                    if matched_goal_desc and matched_goal_desc in sg_lookup:
                        target_id = sg_lookup[matched_goal_desc]
                        self.G.add_edge(req_id, target_id, title="Derives from")
                    else:
                        print(
                            f"Warning: Could not link Requirement '{req_id}' to Goal: '{goal_text[:20]}...' (No match found)")

            for component_name in allocations:
                component_lookup = {
                    node_id: node_id
                    for node_id, data in self.G.nodes(data=True)
                    if data.get('group') == 'component'
                }

                if component_name in component_lookup:
                    self.G.add_edge(req_id, component_name, title="Allocated to")
                else:
                    normalized_comp = self._normalize_string(component_name)
                    matched_component = None
                    for comp_id in component_lookup.keys():
                        normalized_existing = self._normalize_string(comp_id)
                        if normalized_existing == normalized_comp or normalized_comp in normalized_existing:
                            matched_component = comp_id
                            break

                    if matched_component:
                        self.G.add_edge(req_id, matched_component, title="Allocated to")
                    else:
                        print(f"Warning: Could not link Requirement '{req_id}' to Component: '{component_name[:50]}...' (No match found)")

    def generate_html(self, output_path):
        """
        Generate the HTML visualization.
        :return: None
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
        Run the full pipeline visualization from the outputs directory.
        :param outputs_dir: The directory where the output JSON files are located.
        :return:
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
        self.load_failure_modes(safe_load("step5_actuator_failures.json"))
        self.load_asil_assessment(safe_load("step3_asil.json"))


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

    viz = ASILGraphVisualizer()
    viz.run_pipeline_visualization()