import src.actuators as ac

system = "A cargo drone that moves packages in a warehouse"
persons = "general Person, maintainance Worker, Bystander, Cleaning Personell"
hazards = """
- Lacerations/cuts from direct contact with rotating blades — General Person  
- Lacerations/cuts from direct contact with rotating blades — Bystander  
- Lacerations/cuts from direct contact with rotating blades — Maintenance Worker  
- Lacerations/cuts from direct contact with rotating blades — Cleaning Personnel

- Amputation/severing of fingers or limbs from blade strike — Maintenance Worker  
- Amputation/severing of fingers or limbs from blade strike — General Person  
- Amputation/severing of fingers or limbs from blade strike — Bystander

- Penetrating wounds from high‑velocity blade fragments after catastrophic prop/rotor failure — Bystander  
- Penetrating wounds from high‑velocity blade fragments after catastrophic prop/rotor failure — Maintenance Worker  
- Penetrating wounds from high‑velocity blade fragments after catastrophic prop/rotor failure — Cleaning Personnel

- Blunt‑force trauma from impact with whole rotorcraft or large rotor component during loss of control or collision — General Person  
- Blunt‑force trauma from impact with whole rotorcraft or large rotor component — Maintenance Worker

- Skull/brain injuries from falling debris dislodged by rotor downwash (ceiling panels, shelving, cargo) — Bystander  
- Skull/brain injuries from falling debris dislodged by rotor downwash — Cleaning Personnel

- Eye trauma from propelled fragments, fast dust, or debris in propwash — General Person  
- Eye trauma from propelled fragments, fast dust, or debris in propwash — Cleaning Personnel

- Pulmonary irritation, inhalation of dust/particulates aerosolized by propwash (respiratory distress, asthma exacerbation) — Cleaning Personnel  
- Pulmonary irritation, inhalation of dust/particulates aerosolized by propwash — Maintenance Worker

- Ingestion/choking on small fragments or debris accelerated by rotor wash — General Person  
- Ingestion/choking on small fragments or debris accelerated by rotor wash — Bystander

- Secondary impact injuries from unsecured items/stock blown off shelves by downwash striking people — Bystander  
- Secondary impact injuries from unsecured items/stock blown off shelves by downwash — Maintenance Worker

- Falls from ladders/scaffolding caused by sudden rotor downwash or gusts during indoor flight — Maintenance Worker  
- Falls from ladders/scaffolding caused by sudden rotor downwash — Cleaning Personnel

- Loss of balance/knockdown from strong rotor downwash leading to fractures or other trauma — General Person  
- Loss of balance/knockdown from strong rotor downwash — Bystander

- Eye/skin/airway exposure to aerosolized chemicals or powders stirred up by propwash — Cleaning Personnel  
- Eye/skin/airway exposure to aerosolized chemicals or powders stirred up by propwash — Maintenance Worker

- Hearing damage (acute or temporary threshold shift, tinnitus) from high rotor noise in confined indoor space — General Person  
- Hearing damage from high rotor noise — Maintenance Worker

- Clothing/hair entanglement in rotors causing strangulation, severe laceration, or dragging injuries — Cleaning Personnel  
- Clothing/hair entanglement in rotors causing strangulation or severe injury — Maintenance Worker

- Impact/crush injuries from dropped battery or propulsion component after blade/bearing failure — Maintenance Worker  
- Impact/crush injuries from dropped battery or propulsion component — Bystander

- Thermal burns from hot propulsion components or from fire after propeller/battery puncture caused by blade fragments — Maintenance Worker  
- Thermal burns from fire triggered by punctured energy storage after rotor/prop failure — General Person

- Projectile impact from tools or loose hardware thrown by rotor wash causing punctures or blunt trauma — Maintenance Worker  
- Projectile impact from tools or loose hardware thrown by rotor wash — Bystander

- Structural collapse or local collapse of shelving triggered by downwash or collision, causing crush injuries — General Person  
- Structural collapse of shelving causing crush injuries — Maintenance Worker

- Electrocution or electrical burns if rotorcraft causes conductive debris to contact live electrical installations — Maintenance Worker  
- Electrocution risk from rotor‑induced contact with power lines/fixtures — Bystander

- Abrasions and contusions from being brushed by spinning blade tips or unsteady aircraft surfaces — Cleaning Personnel  
- Abrasions and contusions from being brushed by spinning blade tips — Bystander

- Eye injuries from glare/reflections or sudden bright flashes if prop damage exposes battery cells or ignites — General Person  
- Eye injuries from flashes/sparks after propulsion system failure — Maintenance Worker

- Psychological trauma (panic, shock) from sudden close‑range rotorcraft failure or blade fragmentation event — Bystander  
- Psychological trauma from near‑miss or witnessing severe injuries — Cleaning Personnel
"""

fail = ac.FailureModeGenerator(system, persons, hazards)

print(fail.generate())