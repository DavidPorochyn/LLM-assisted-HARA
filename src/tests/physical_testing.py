import src.physical as phis
import os

script_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

with open(f"{script_dir}/outputs/step1_system.json", "r") as f:
  system = f.read()

with open(f"{script_dir}/outputs/step2_persons.json", "r") as f:
  persons = f.read()

with open(f"{script_dir}/outputs/step3_hazards.json", "r") as f:
  hazards = f.read()


ph = phis.PhysicalImpactIdentifier(system, persons, hazards)

with open(f"{script_dir}/outputs/step4_physical_impacts.json", "w") as f:
    physics = ph.generate()
    f.write(physics)