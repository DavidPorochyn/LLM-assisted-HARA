import unittest
import fakeredis 
from src.database import SafetyDataManager
from src.config.JSON_schemas import (
    SystemDescription, 
    SingleHazard, 
    HazardListOutput,
    FailureItem, 
    FailureListOutput,
    SingleSafetyGoal, 
    SafetyGoalsListOutput,
    SingleSafetyRequirement, 
    SafetyRequirementsOutput,
    PhysicalHazardItem, 
    PhysicalHazardsOutput,
    AsilAssessmentItem,
    AsilDeterminationOutput,
    SeverityEnum, ExposureEnum, ControllabilityEnum, AsilLevelEnum
)

class TestSafetyDataModel(unittest.TestCase):
    def setUp(self):
        # Use FakeRedis to mock the database in memory
        self.redis = fakeredis.FakeRedis(decode_responses=True)
        self.manager = SafetyDataManager(self.redis)

    def tearDown(self):
        self.redis.flushall()

    # ------------------------------------------------------------------------
    # Helper: Data Generators
    # ------------------------------------------------------------------------
    def _get_sample_hazard(self, desc="Loss of braking"):
        return SingleHazard(
            description=desc,
            person_affected=["driver"],
            hazard_category="T1",
            importance_score=8.5
        )

    def _get_sample_failure(self, hazard):
        return FailureItem(
            actuator="brake_pump",
            hazard=hazard,
            failure_description="Pump fails to activate",
            failure_mode="stuck_closed"
        )

    def _get_sample_goal(self, hazard):
        return SingleSafetyGoal(
            hazard=hazard,
            goal_description="Brakes must engage within 200ms"
        )

    # ------------------------------------------------------------------------
    # 1. System Description Tests (Model Only)
    # ------------------------------------------------------------------------
    def test_system_model_crud(self):
        # Data
        sys_data = SystemDescription(
            name="Braking System",
            components=["sensor", "ecu"],
            description="Main braking unit",
            actuators=["pump"],
            environment=["highway"],
            people=["driver"]
        )
        json_input = sys_data.model_dump_json()

        # Create
        self.manager.model_save_system(json_input)
        
        # Read (Model)
        loaded_json = self.manager.model_load_system()
        loaded_obj = SystemDescription.model_validate_json(loaded_json)
        self.assertEqual(loaded_obj.name, "Braking System")

        # Read (Get Object)
        get_obj = self.manager.get_system()
        self.assertEqual(get_obj['name'], "Braking System")

    # ------------------------------------------------------------------------
    # 2. Hazard Tests (Model Only)
    # ------------------------------------------------------------------------
    def test_hazard_model_crud(self):
        hazard = self._get_sample_hazard("Steering Lock")
        json_input = hazard.model_dump_json()

        # Create
        h_id = self.manager.model_save_hazard(json_input)
        self.assertIsNotNone(h_id)

        # Read
        loaded_json = self.manager.model_load_hazard(h_id)
        loaded_obj = SingleHazard.model_validate_json(loaded_json)
        self.assertEqual(loaded_obj.description, "Steering Lock")

        # Get Object
        raw_obj = self.manager.get_hazard(h_id)
        self.assertEqual(raw_obj['description'], "Steering Lock")

        # Delete
        self.manager.delete_hazard(h_id)
        self.assertIsNone(self.redis.json().get(f"hazard:{h_id}"))

    def test_hazards_list_model_save_load(self):
        h1 = self._get_sample_hazard("H1")
        h2 = self._get_sample_hazard("H2")
        h_list = HazardListOutput(hazard_list=[h1, h2])
        
        # Save List
        ids = self.manager.model_save_hazards(h_list.model_dump_json())
        self.assertEqual(len(ids), 2)

        # Load List
        full_list_json = self.manager.model_load_hazards()
        loaded_list = HazardListOutput.model_validate_json(full_list_json)
        self.assertEqual(len(loaded_list.hazard_list), 2)
        descriptions = [h.description for h in loaded_list.hazard_list]
        self.assertIn("H1", descriptions)
        self.assertIn("H2", descriptions)

    # ------------------------------------------------------------------------
    # 3. Assessment Tests (Model Only)
    # ------------------------------------------------------------------------
    def test_assessment_model_crud(self):
        hazard_desc = "Battery Fire"
        
        # DEPENDENCY: Must save the Hazard first
        h = self._get_sample_hazard(hazard_desc)
        self.manager.model_save_hazard(h.model_dump_json())

        assessment = AsilAssessmentItem(
            hazard_description=hazard_desc,
            severity=SeverityEnum.S3,
            exposure=ExposureEnum.E4,
            controllability=ControllabilityEnum.C3,
            asil=AsilLevelEnum.D,
            reasoning="Very dangerous"
        )
        
        # Save and capture ID (Likely links to Hazard ID under the hood)
        a_id = self.manager.model_save_assessment(assessment.model_dump_json())

        # Read
        loaded_json = self.manager.model_load_assessment(a_id)
        loaded_obj = AsilAssessmentItem.model_validate_json(loaded_json)
        self.assertEqual(loaded_obj.asil, AsilLevelEnum.D)

        # Get
        raw_obj = self.manager.get_assessment(a_id)
        self.assertEqual(raw_obj['reasoning'], "Very dangerous")

        # Delete
        self.manager.delete_assessment(a_id)
        self.assertIsNone(self.redis.json().get(f"assessment:{a_id}"))

    def test_assessments_list_model(self):
        # DEPENDENCY: Must save Hazard "H1" first
        h1 = self._get_sample_hazard("H1")
        self.manager.model_save_hazard(h1.model_dump_json())

        a1 = AsilAssessmentItem(
            hazard_description="H1", severity="S1", exposure="E1", controllability="C1", asil="A", reasoning="r1"
        )
        a_list = AsilDeterminationOutput(asil_assessment=[a1])
        
        ids = self.manager.model_save_assessments(a_list.model_dump_json())
        self.assertEqual(len(ids), 1)
        
        # Verify persistence using the returned ID
        self.assertIsNotNone(self.manager.get_assessment(ids[0]))

    # ------------------------------------------------------------------------
    # 4. Failure Tests (Model Only)
    # ------------------------------------------------------------------------
    def test_failure_model_crud(self):
        # DEPENDENCY: Save Hazard
        hazard = self._get_sample_hazard("Brake Loss")
        self.manager.model_save_hazard(hazard.model_dump_json())
        
        failure = self._get_sample_failure(hazard)
        json_input = failure.model_dump_json()

        # Save
        f_id = self.manager.model_save_failure(json_input)
        
        # Load
        loaded_json = self.manager.model_load_failure(f_id)
        loaded_obj = FailureItem.model_validate_json(loaded_json)
        
        # Check integrity
        self.assertEqual(loaded_obj.failure_mode, "stuck_closed")
        self.assertEqual(loaded_obj.hazard.description, "Brake Loss")

        # Delete
        self.manager.delete_failure(f_id)
        self.assertIsNone(self.redis.json().get(f"failure:{f_id}"))

    def test_failures_list_model(self):
        # DEPENDENCY: Save Hazard
        h1 = self._get_sample_hazard("H1")
        self.manager.model_save_hazard(h1.model_dump_json())

        f1 = self._get_sample_failure(h1)
        f_list = FailureListOutput(failures=[f1])

        ids = self.manager.model_save_failures(f_list.model_dump_json())
        self.assertEqual(len(ids), 1)

        loaded_json = self.manager.model_load_failures()
        self.assertIn("H1", loaded_json)

    # ------------------------------------------------------------------------
    # 5. Safety Goal Tests (Model Only)
    # ------------------------------------------------------------------------
    def test_goal_model_crud(self):
        # DEPENDENCY: Save Hazard
        hazard = self._get_sample_hazard("Unintended Acceleration")
        self.manager.model_save_hazard(hazard.model_dump_json())
        
        goal = self._get_sample_goal(hazard)
        json_input = goal.model_dump_json()

        # Save
        g_id = self.manager.model_save_goal(json_input)

        # Load
        loaded_json = self.manager.model_load_goal(g_id)
        loaded_obj = SingleSafetyGoal.model_validate_json(loaded_json)
        self.assertEqual(loaded_obj.goal_description, "Brakes must engage within 200ms")
        self.assertEqual(loaded_obj.hazard.description, "Unintended Acceleration")

        # Delete
        self.manager.delete_goal(g_id)
        self.assertIsNone(self.redis.json().get(f"goal:{g_id}"))

    def test_goals_list_model(self):
        # DEPENDENCY: Save Hazard
        h = self._get_sample_hazard("H_G")
        self.manager.model_save_hazard(h.model_dump_json())

        g = self._get_sample_goal(h)
        g_list = SafetyGoalsListOutput(safety_goals=[g])

        ids = self.manager.model_save_goals(g_list.model_dump_json())
        self.assertEqual(len(ids), 1)
        
        loaded = self.manager.model_load_goals()
        self.assertIn("H_G", loaded)

    # ------------------------------------------------------------------------
    # 6. Safety Requirement Tests (Model Only)
    # ------------------------------------------------------------------------
    def test_requirement_model_crud(self):
        # 1. DEPENDENCY: Save Hazard
        h_desc = "Req Hazard"
        h = self._get_sample_hazard(h_desc)
        self.manager.model_save_hazard(h.model_dump_json())

        # 2. DEPENDENCY: Save Goal
        # Requirement references the goal description strings
        g_desc = "Brakes must engage within 200ms"
        goal = SingleSafetyGoal(hazard=h, goal_description=g_desc)
        self.manager.model_save_goal(goal.model_dump_json())

        # 3. Create Requirement
        req = SingleSafetyRequirement(
            description="Watchdog timer",
            safety_goal=[g_desc], # Must match the goal_description saved above
            allocation=["Software"]
        )
        json_input = req.model_dump_json()

        # Save
        r_id = self.manager.model_save_requirement(json_input)

        # Load
        loaded_json = self.manager.model_load_requirement(r_id)
        loaded_obj = SingleSafetyRequirement.model_validate_json(loaded_json)
        self.assertEqual(loaded_obj.description, "Watchdog timer")
        self.assertEqual(loaded_obj.safety_goal[0], g_desc)

        # Delete
        self.manager.delete_requirement(r_id)
        self.assertIsNone(self.redis.json().get(f"requirement:{r_id}"))

    def test_requirements_list_model(self):
        # 1. DEPENDENCY: Save Hazard
        h_desc = "H_Req_List"
        h = self._get_sample_hazard(h_desc)
        self.manager.model_save_hazard(h.model_dump_json())

        # 2. DEPENDENCY: Save Goal
        g_desc = "G1"
        g = SingleSafetyGoal(hazard=h, goal_description=g_desc)
        self.manager.model_save_goal(g.model_dump_json())

        # 3. Save Requirement List
        r = SingleSafetyRequirement(description="R1", safety_goal=[g_desc], allocation=["HW"])
        r_list = SafetyRequirementsOutput(safety_requirements=[r])

        ids = self.manager.model_save_requirements(r_list.model_dump_json())
        self.assertEqual(len(ids), 1)
        
        loaded = self.manager.model_load_requirements()
        self.assertIn("R1", loaded)

    # ------------------------------------------------------------------------
    # 7. Physical Hazard Tests (Model Only)
    # ------------------------------------------------------------------------
    def test_physical_model_crud(self):
        h_desc = "Leaking Battery"
        
        # DEPENDENCY: Save Hazard
        h = self._get_sample_hazard(h_desc)
        self.manager.model_save_hazard(h.model_dump_json())

        p_item = PhysicalHazardItem(
            hazard=h_desc, # Matches the saved hazard description
            physical_value="100C",
            impact_class="High",
            harm_description="Burn"
        )
        json_input = p_item.model_dump_json()

        # Save
        p_id = self.manager.model_save_physical(json_input)

        # Load
        loaded_json = self.manager.model_load_physical(p_id)
        loaded_obj = PhysicalHazardItem.model_validate_json(loaded_json)
        self.assertEqual(loaded_obj.physical_value, "100C")

        # Delete
        self.manager.delete_physical(p_id)
        self.assertIsNone(self.redis.json().get(f"physical:{p_id}"))

    def test_physicals_list_model(self):
        h_desc = "H_P"
        # DEPENDENCY: Save Hazard
        h = self._get_sample_hazard(h_desc)
        self.manager.model_save_hazard(h.model_dump_json())

        p = PhysicalHazardItem(hazard=h_desc, physical_value="50kg", impact_class="M", harm_description="Bump")
        p_list = PhysicalHazardsOutput(physical_hazards=[p])

        ids = self.manager.model_save_physicals(p_list.model_dump_json())
        self.assertEqual(len(ids), 1)

        loaded = self.manager.model_load_physicals()
        self.assertIn("50kg", loaded)


class TestSafetyDataView(unittest.TestCase):
    def setUp(self):
        self.redis = fakeredis.FakeRedis(decode_responses=True)
        self.manager = SafetyDataManager(self.redis)

    def tearDown(self):
        self.redis.flushall()

    # ------------------------------------------------------------------------
    # Helper: Sample Data for View Tests
    # ------------------------------------------------------------------------
    def _get_sample_system_dict(self):
        return {
            "name": "Test System",
            "description": "A test system description",
            "components": ["Component A", "Component B"],
            "actuators": ["Actuator 1", "Actuator 2"],
            "environment": ["Environment 1"],
            "people": ["Person A", "Person B"]
        }

    def _get_sample_hazard_dict(self, desc="Test Hazard"):
        return {
            "description": desc,
            "hazard_category": "Category A",
            "person_affected": "Person A, Person B",  # UI format: comma-separated
            "importance_score": 0.8
        }

    def _get_sample_hazards_raw(self):
        return {
            "hazard_list": [
                {
                    "description": "Hazard 1",
                    "hazard_category": "Cat A",
                    "person_affected": ["Person A", "Person B"],
                    "importance_score": 0.8
                },
                {
                    "description": "Hazard 2",
                    "hazard_category": "Cat B",
                    "person_affected": ["Person C"],
                    "importance_score": 0.5
                }
            ]
        }

    # ------------------------------------------------------------------------
    # 1. System View Tests
    # ------------------------------------------------------------------------
    def test_view_system_save_and_load(self):
        """Test saving and loading system via view functions."""
        system_data = self._get_sample_system_dict()

        # Save
        success, err = self.manager.view_save_system(system_data)
        self.assertTrue(success)
        self.assertEqual(err, "")

        # Load
        loaded, err = self.manager.view_load_system()
        self.assertIsNotNone(loaded)
        self.assertEqual(err, "")
        self.assertEqual(loaded["name"], "Test System")
        self.assertEqual(len(loaded["components"]), 2)

    def test_view_system_save_json_string(self):
        """Test saving system as JSON string."""
        import json
        system_data = self._get_sample_system_dict()
        system_json = json.dumps(system_data)

        success, err = self.manager.view_save_system(system_json)
        self.assertTrue(success)

        loaded = self.manager.view_get_system_or_default()
        self.assertEqual(loaded["name"], "Test System")

    def test_view_system_get_or_default_empty(self):
        """Test get_or_default returns default when no system exists."""
        default = {"name": "Default"}
        result = self.manager.view_get_system_or_default(default)
        self.assertEqual(result["name"], "Default")

    def test_view_system_get_or_default_existing(self):
        """Test get_or_default returns existing data."""
        self.manager.view_save_system(self._get_sample_system_dict())

        default = {"name": "Default"}
        result = self.manager.view_get_system_or_default(default)
        self.assertEqual(result["name"], "Test System")

    # ------------------------------------------------------------------------
    # 2. Hazards View Tests
    # ------------------------------------------------------------------------
    def test_view_hazards_save_raw_and_load(self):
        """Test saving hazards in raw format and loading."""
        hazards_raw = self._get_sample_hazards_raw()

        # Save raw
        success, err, ids = self.manager.view_save_hazards_raw(hazards_raw)
        self.assertTrue(success)
        self.assertEqual(len(ids), 2)

        # Load raw
        loaded_raw = self.manager.view_get_hazards_raw()
        self.assertEqual(len(loaded_raw["hazard_list"]), 2)

    def test_view_hazards_ui_format_conversion(self):
        """Test that hazards are converted to UI format (comma-separated person_affected)."""
        hazards_raw = self._get_sample_hazards_raw()
        self.manager.view_save_hazards_raw(hazards_raw)

        # Load in UI format
        ui_hazards, err = self.manager.view_load_hazards()
        self.assertIsNotNone(ui_hazards)
        self.assertEqual(len(ui_hazards), 2)

        # Create a lookup by description since order is not guaranteed
        hazards_by_desc = {h["description"]: h for h in ui_hazards}

        # Check person_affected is comma-separated string
        self.assertEqual(hazards_by_desc["Hazard 1"]["person_affected"], "Person A, Person B")
        self.assertEqual(hazards_by_desc["Hazard 2"]["person_affected"], "Person C")

        # Check hazard_id is present
        self.assertIn("hazard_id", ui_hazards[0])

    def test_view_hazards_save_ui_format(self):
        """Test saving hazards from UI format (comma-separated person_affected)."""
        ui_hazards = [
            {
                "description": "UI Hazard",
                "hazard_category": "Cat X",
                "person_affected": "Alice, Bob",
                "importance_score": 0.7
            }
        ]

        success, err, ids = self.manager.view_save_hazards(ui_hazards)
        self.assertTrue(success)
        self.assertEqual(len(ids), 1)

        # Verify conversion to list format in DB
        raw = self.manager.view_get_hazards_raw()
        self.assertEqual(raw["hazard_list"][0]["person_affected"], ["Alice", "Bob"])

    def test_view_hazards_get_or_default(self):
        """Test get_or_default for hazards."""
        # Empty case
        default = [{"description": "Default Hazard"}]
        result = self.manager.view_get_hazards_or_default(default)
        self.assertEqual(result[0]["description"], "Default Hazard")

        # With data
        self.manager.view_save_hazards_raw(self._get_sample_hazards_raw())
        result = self.manager.view_get_hazards_or_default(default)
        self.assertEqual(len(result), 2)

    # ------------------------------------------------------------------------
    # 3. Assessments View Tests
    # ------------------------------------------------------------------------
    def test_view_assessments_save_and_load(self):
        """Test saving and loading safety rating assessments."""
        rating_data = {
            "standard": "ISO 26262",
            "standard_code": "ASIL",
            "domain": "automotive",
            "assessment_key": "asil_assessment",
            "rating_field": "asil",
            "assessments": [
                {
                    "hazard_description": "Test Hazard",
                    "severity": "S3",
                    "exposure": "E4",
                    "controllability": "C3",
                    "rating": "D",
                    "reasoning": "High risk scenario"
                }
            ]
        }

        # Save
        success, err, ids = self.manager.view_save_assessments_raw(rating_data)
        self.assertTrue(success)

        # Load assessments
        assessments, err = self.manager.view_load_assessments()
        self.assertIsNotNone(assessments)
        self.assertEqual(len(assessments), 1)
        self.assertEqual(assessments[0]["rating"], "D")

        # Load metadata
        meta = self.manager.view_load_safety_rating_meta()
        self.assertEqual(meta["standard"], "ISO 26262")
        self.assertEqual(meta["standard_code"], "ASIL")
        self.assertEqual(meta["domain"], "automotive")

    def test_view_assessments_empty(self):
        """Test loading assessments when none exist."""
        assessments, err = self.manager.view_load_assessments()
        self.assertEqual(assessments, [])
        self.assertEqual(err, "")

        meta = self.manager.view_load_safety_rating_meta()
        self.assertEqual(meta, {})

    def test_view_assessments_save_via_wrapper(self):
        """Test view_save_assessments wrapper."""
        rating_data = {
            "standard": "IEC 61508",
            "standard_code": "SIL",
            "assessments": [{"hazard_description": "H1", "rating": "SIL 3"}]
        }

        success, err, ids = self.manager.view_save_assessments(rating_data)
        self.assertTrue(success)

        assessments, _ = self.manager.view_load_assessments()
        self.assertEqual(assessments[0]["rating"], "SIL 3")

    def test_view_assessments_domain_specific_key(self):
        """Test that domain-specific keys (e.g., asil_assessment) are normalized to 'assessments'."""
        # This is the format that SafetyRatingDetermination generates
        rating_data = {
            "standard": "ISO 26262 (ASIL)",
            "standard_code": "ASIL",
            "domain": "automotive",
            "assessment_key": "asil_assessment",
            "rating_field": "asil",
            "asil_assessment": [
                {
                    "hazard_description": "Test Hazard",
                    "severity": "S3",
                    "exposure": "E4",
                    "controllability": "C3",
                    "asil": "D",
                    "reasoning": "High risk scenario"
                }
            ]
        }

        # Save with domain-specific key
        success, err, ids = self.manager.view_save_assessments_raw(rating_data)
        self.assertTrue(success)

        # Load should find the assessments
        assessments, err = self.manager.view_load_assessments()
        self.assertEqual(len(assessments), 1)
        self.assertEqual(assessments[0]["hazard_description"], "Test Hazard")
        self.assertEqual(assessments[0]["asil"], "D")

        # Metadata should also be correct
        meta = self.manager.view_load_safety_rating_meta()
        self.assertEqual(meta["standard_code"], "ASIL")
        self.assertEqual(meta["assessment_key"], "asil_assessment")

    # ------------------------------------------------------------------------
    # 4. Physical Impacts View Tests
    # ------------------------------------------------------------------------
    def test_view_physical_save_raw_and_load(self):
        """Test saving and loading physical impacts in raw format."""
        # First save a hazard (dependency)
        hazards = self._get_sample_hazards_raw()
        self.manager.view_save_hazards_raw(hazards)

        physical_data = {
            "physical_hazards": [
                {
                    "hazard": "Hazard 1",
                    "physical_value": "100C",
                    "impact_class": "High",
                    "harm_description": "Thermal burn"
                }
            ]
        }

        # Save
        success, err, ids = self.manager.view_save_physical_impacts_raw(physical_data)
        self.assertTrue(success)
        self.assertEqual(len(ids), 1)

        # Load
        loaded, err = self.manager.view_load_physical_impacts()
        self.assertIsNotNone(loaded)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["physical_value"], "100C")

    def test_view_physical_save_ui_format(self):
        """Test saving physical impacts from UI format."""
        # First save a hazard (dependency)
        hazards = self._get_sample_hazards_raw()
        self.manager.view_save_hazards_raw(hazards)

        ui_physical = [
            {
                "hazard": "Hazard 1",
                "physical_value": "50kg",
                "impact_class": "Medium",
                "harm_description": "Impact injury"
            }
        ]

        success, err, ids = self.manager.view_save_physical_impacts(ui_physical)
        self.assertTrue(success)

        raw = self.manager.view_get_physical_raw()
        self.assertEqual(len(raw["physical_hazards"]), 1)

    def test_view_physical_get_or_default(self):
        """Test get_or_default for physical impacts."""
        default = [{"hazard": "Default", "physical_value": "0"}]
        result = self.manager.view_get_physical_or_default(default)
        self.assertEqual(result[0]["hazard"], "Default")

    def test_view_physical_get_raw_empty(self):
        """Test get_raw returns empty structure when no data."""
        raw = self.manager.view_get_physical_raw()
        self.assertEqual(raw, {"physical_hazards": []})

    # ------------------------------------------------------------------------
    # 5. Failures View Tests
    # ------------------------------------------------------------------------
    def test_view_failures_save_raw_and_load(self):
        """Test saving and loading failures in raw format."""
        # First save a hazard (dependency)
        hazards = self._get_sample_hazards_raw()
        self.manager.view_save_hazards_raw(hazards)

        failures_data = {
            "failures": [
                {
                    "actuator": "Brake Pump",
                    "failure_mode": "stuck_closed",
                    "failure_description": "Pump fails to activate",
                    "hazard": {
                        "description": "Hazard 1",
                        "hazard_category": "Cat A",
                        "person_affected": ["Person A"],
                        "importance_score": 0.8
                    }
                }
            ]
        }

        # Save
        success, err, ids = self.manager.view_save_failures_raw(failures_data)
        self.assertTrue(success)
        self.assertEqual(len(ids), 1)

        # Load
        loaded, err = self.manager.view_load_failures()
        self.assertIsNotNone(loaded)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["actuator"], "Brake Pump")
        self.assertEqual(loaded[0]["failure_mode"], "stuck_closed")

    def test_view_failures_save_ui_format(self):
        """Test saving failures from UI format."""
        # First save a hazard (dependency)
        hazards = self._get_sample_hazards_raw()
        self.manager.view_save_hazards_raw(hazards)

        ui_failures = [
            {
                "actuator": "Motor",
                "failure_mode": "overheat",
                "failure_description": "Motor overheats",
                "hazard_description": "Hazard 1",
                "hazard_category": "Cat A",
                "person_affected": "Person A, Person B"
            }
        ]

        success, err, ids = self.manager.view_save_failures(ui_failures)
        self.assertTrue(success)

        raw = self.manager.view_get_failures_raw()
        self.assertEqual(len(raw["failures"]), 1)

    def test_view_failures_get_or_default(self):
        """Test get_or_default for failures."""
        default = [{"actuator": "Default Actuator"}]
        result = self.manager.view_get_failures_or_default(default)
        self.assertEqual(result[0]["actuator"], "Default Actuator")

    def test_view_failures_get_raw_empty(self):
        """Test get_raw returns empty structure when no data."""
        raw = self.manager.view_get_failures_raw()
        self.assertEqual(raw, {"failures": []})

    # ------------------------------------------------------------------------
    # 6. Safety Goals View Tests
    # ------------------------------------------------------------------------
    def test_view_goals_save_and_load(self):
        """Test saving and loading safety goals."""
        # First save a hazard (dependency)
        hazards = self._get_sample_hazards_raw()
        self.manager.view_save_hazards_raw(hazards)

        goals_data = {
            "safety_goals": [
                {
                    "hazard": {
                        "description": "Hazard 1",
                        "hazard_category": "Cat A",
                        "person_affected": ["Person A"],
                        "importance_score": 0.8
                    },
                    "goal_description": "Prevent unintended acceleration"
                }
            ]
        }

        # Save
        success, err, ids = self.manager.view_save_goals(goals_data)
        self.assertTrue(success)
        self.assertEqual(len(ids), 1)

        # Load
        loaded, err = self.manager.view_load_goals()
        self.assertIsNotNone(loaded)
        self.assertIn("safety_goals", loaded)
        self.assertEqual(len(loaded["safety_goals"]), 1)

    def test_view_goals_save_json_string(self):
        """Test saving goals as JSON string."""
        import json
        # First save a hazard (dependency)
        hazards = self._get_sample_hazards_raw()
        self.manager.view_save_hazards_raw(hazards)

        goals_data = {
            "safety_goals": [
                {
                    "hazard": {
                        "description": "Hazard 1",
                        "hazard_category": "Cat A",
                        "person_affected": ["Person A"],
                        "importance_score": 0.8
                    },
                    "goal_description": "Test Goal"
                }
            ]
        }

        success, err, ids = self.manager.view_save_goals(json.dumps(goals_data))
        self.assertTrue(success)

    def test_view_goals_get_or_default(self):
        """Test get_or_default for goals."""
        default = {"safety_goals": []}
        result = self.manager.view_get_goals_or_default(default)
        self.assertEqual(result, default)

    def test_view_goals_get_raw_empty(self):
        """Test get_raw returns empty structure when no data."""
        raw = self.manager.view_get_goals_raw()
        self.assertEqual(raw, {"safety_goals": []})

    # ------------------------------------------------------------------------
    # 7. Safety Requirements View Tests
    # ------------------------------------------------------------------------
    def test_view_requirements_save_and_load(self):
        """Test saving and loading safety requirements."""
        # First save dependencies: hazard and goal
        hazards = self._get_sample_hazards_raw()
        self.manager.view_save_hazards_raw(hazards)

        goals_data = {
            "safety_goals": [
                {
                    "hazard": {
                        "description": "Hazard 1",
                        "hazard_category": "Cat A",
                        "person_affected": ["Person A"],
                        "importance_score": 0.8
                    },
                    "goal_description": "Goal 1"
                }
            ]
        }
        self.manager.view_save_goals(goals_data)

        reqs_data = {
            "safety_requirements": [
                {
                    "description": "Implement watchdog timer",
                    "safety_goal": ["Goal 1"],
                    "allocation": ["Software", "Hardware"]
                }
            ]
        }

        # Save
        success, err, ids = self.manager.view_save_requirements(reqs_data)
        self.assertTrue(success)
        self.assertEqual(len(ids), 1)

        # Load
        loaded, err = self.manager.view_load_requirements()
        self.assertIsNotNone(loaded)
        self.assertIn("safety_requirements", loaded)
        self.assertEqual(len(loaded["safety_requirements"]), 1)

    def test_view_requirements_save_json_string(self):
        """Test saving requirements as JSON string."""
        import json
        # First save dependencies
        hazards = self._get_sample_hazards_raw()
        self.manager.view_save_hazards_raw(hazards)

        goals_data = {
            "safety_goals": [
                {
                    "hazard": {
                        "description": "Hazard 1",
                        "hazard_category": "Cat A",
                        "person_affected": ["Person A"],
                        "importance_score": 0.8
                    },
                    "goal_description": "Goal 1"
                }
            ]
        }
        self.manager.view_save_goals(goals_data)

        reqs_data = {
            "safety_requirements": [
                {
                    "description": "Test Requirement",
                    "safety_goal": ["Goal 1"],
                    "allocation": ["SW"]
                }
            ]
        }

        success, err, ids = self.manager.view_save_requirements(json.dumps(reqs_data))
        self.assertTrue(success)

    def test_view_requirements_get_or_default(self):
        """Test get_or_default for requirements."""
        default = {"safety_requirements": []}
        result = self.manager.view_get_requirements_or_default(default)
        self.assertEqual(result, default)

    def test_view_requirements_get_raw_empty(self):
        """Test get_raw returns empty structure when no data."""
        raw = self.manager.view_get_requirements_raw()
        self.assertEqual(raw, {"safety_requirements": []})

    # ------------------------------------------------------------------------
    # 8. Clear and Export Tests
    # ------------------------------------------------------------------------
    def test_view_clear_all_data(self):
        """Test clearing all data from database."""
        # Add some data
        self.manager.view_save_system(self._get_sample_system_dict())
        self.manager.view_save_hazards_raw(self._get_sample_hazards_raw())

        # Verify data exists
        self.assertIsNotNone(self.manager.view_get_system_or_default())
        self.assertEqual(len(self.manager.view_get_hazards_or_default()), 2)

        # Clear
        success, err = self.manager.view_clear_all_data()
        self.assertTrue(success)

        # Verify cleared
        self.assertEqual(self.manager.view_get_system_or_default(), {})
        self.assertEqual(self.manager.view_get_hazards_or_default(), [])

    def test_view_export_all_to_files(self):
        """Test exporting all data to files."""
        import os
        import tempfile
        import shutil

        # Add some data
        self.manager.view_save_system(self._get_sample_system_dict())
        self.manager.view_save_hazards_raw(self._get_sample_hazards_raw())

        # Export to temp directory
        temp_dir = tempfile.mkdtemp()
        try:
            success, err = self.manager.view_export_all_to_files(temp_dir)
            self.assertTrue(success)

            # Verify files created
            self.assertTrue(os.path.exists(os.path.join(temp_dir, "step1_system.json")))
            self.assertTrue(os.path.exists(os.path.join(temp_dir, "step2_hazards.json")))
        finally:
            shutil.rmtree(temp_dir)


if __name__ == '__main__':
    unittest.main()