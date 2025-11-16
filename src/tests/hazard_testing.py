import src.aisuite_client as ai
from src.hazards import Hazards
import src.config.JSON_schemas as js

hazard_tester = Hazards("A cargo drone that moves packages in a warehouse",  "cleaning personnel, maintenance workers")
generate_output = hazard_tester.generate()
ai.check_json_validity(generate_output, js.HAZARD_LIST_SCHEMA)
print("ORIGINAL\n--------\n", generate_output, "\n")

improve_output = hazard_tester.improve("I want to delete the last one, because it is not correct")
ai.check_json_validity(improve_output, js.HAZARD_LIST_SCHEMA)
print("IMPROVED\n--------\n", improve_output)
