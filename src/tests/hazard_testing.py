import src.aisuite_client as ai
from src.hazards import Hazards
import src.config.JSON_schemas as js

hazard_tester = Hazards("A cargo drone that moves packages in a warehouse",  "cleaning personnel, maintenance workers", categories=["mechanical", "electrical"])

generate_output = hazard_tester.generate()
print("ORIGINAL\n--------\n", generate_output, "\n")

improve_output = hazard_tester.improve("I want to delete the last one, because it is not correct")
print("IMPROVED\n--------\n", improve_output)
