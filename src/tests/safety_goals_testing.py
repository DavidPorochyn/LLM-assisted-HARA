import src.aisuite_client as ai
from src.safety_goals import SafetyGoals
import src.config.JSON_schemas as js

hazards = '{"hazard_list": [{"description": "Electrically energized external surfaces or accessible conductive parts presenting an electric shock or electrocution hazard to cleaning personnel during proximate work", "person_affected": "cleaning personnel", "hazard_category": "electrical"}]}'

safety_goals_tester = SafetyGoals("A cargo drone that moves packages in a warehouse", hazards)

generate_output = safety_goals_tester.generate()
print("ORIGINAL\n--------\n", generate_output, "\n")

improve_output = safety_goals_tester.improve("I don't like the last one, change it so that it sounds better")
print("IMPROVED\n--------\n", improve_output)