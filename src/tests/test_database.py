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

    def test_view_system_crud(self):
        # TODO: Implement frontend view tests
        pass

    def test_view_hazard_crud(self):
        # TODO: Implement frontend view tests
        pass

    def test_view_assessment_crud(self):
        # TODO: Implement frontend view tests
        pass

    def test_view_failure_crud(self):
        # TODO: Implement frontend view tests
        pass

    def test_view_goal_crud(self):
        # TODO: Implement frontend view tests
        pass

    def test_view_requirement_crud(self):
        # TODO: Implement frontend view tests
        pass

    def test_view_physical_crud(self):
        # TODO: Implement frontend view tests
        pass

if __name__ == '__main__':
    unittest.main()