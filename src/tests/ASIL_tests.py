import json
import os
import queue as q

from src.safety_rating import SafetyRatingDetermination


def test_generate_asil_determinations_from_saved_outputs():


    # Parse hazards to extract the hazard list that the ASIL generation expects
    hazards_string = """
    {
  "hazard_list": [
    {
      "description": "Contact with energized conductors, terminals, cable harnesses or exposed power electronics producing electric shock or electrocution risk to a person touching the robot or its interfaces",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "electrical"
    },
    {
      "description": "Chassis, protective covers, end effector or tooling becoming electrically energized such that a person contacting the robot experiences hazardous touch or step potentials",
      "person_affected": "Contractors, Visitors and External Service Personnel",
      "hazard_category": "electrical"
    },
    {
      "description": "Arc flash or electrical blast originating in drives, inverters, DC bus or distribution hardware creating thermal and overpressure hazard to personnel in the workcell",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "electrical"
    },
    {
      "description": "Unexpected re\u2011energization or automatic restart of actuators, drives, or safety\u2011related circuitry when personnel are in contact with the robot or tooling",
      "person_affected": "Cell Operators / Machine Operators",
      "hazard_category": "electrical"
    },
    {
      "description": "Residual stored electrical energy in capacitors, DC link, or backup power sources presenting a shock hazard during servicing after isolation",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "electrical"
    },
    {
      "description": "Leakage currents or insulation degradation producing sustained low\u2011level current flow through tooling, grippers or EOAT that can cause electric shock or muscle incapacitation during human contact",
      "person_affected": "Cell Operators / Machine Operators",
      "hazard_category": "electrical"
    },
    {
      "description": "Failure or degradation of protective earthing/grounding resulting in dangerous potential differences between robot, fixtures and nearby conductive objects that can expose personnel to electric shock",
      "person_affected": "Nearby Workers and Adjacent Process Operators",
      "hazard_category": "electrical"
    },
    {
      "description": "Electrically initiated fire or smoldering of cables, drives, power supplies or connectors producing burns, smoke inhalation and rapid hazard escalation in the cell",
      "person_affected": "Nearby Workers and Adjacent Process Operators",
      "hazard_category": "electrical"
    },
    {
      "description": "EMC/EMI or transient electrical disturbances causing unintended states of safety\u2011related control circuits, indicators or HMI leading to unsafe electrical system behavior affecting people present",
      "person_affected": "Safety Officers / EHS Personnel",
      "hazard_category": "electrical"
    },
    {
      "description": "Voltage or current appearing on teach pendant, local control panel or handheld devices creating an electrical shock hazard to the operator or programmer using the interface",
      "person_affected": "Robot Programmers and Application Engineers",
      "hazard_category": "electrical"
    },
    {
      "description": "Overvoltage, surge or malfunction of auxiliary power (UPS, battery backup, regenerative braking circuits) creating hazardous voltages or currents during maintenance or normal operation",
      "person_affected": "Supervisors and Shift Leads",
      "hazard_category": "electrical"
    },
    {
      "description": "Smoke, fumes or toxic byproducts released by electrically overheated electronic components or cabling that expose personnel to inhalation and thermal hazards",
      "person_affected": "Nearby Workers and Adjacent Process Operators",
      "hazard_category": "electrical"
    },
    {
      "description": "Impact from uncontrolled or unexpected robot motion where a moving link, wrist or EOAT strikes a person causing blunt trauma, fractures or contusions.",
      "person_affected": "Cell Operators / Machine Operators (primary users)",
      "hazard_category": "mechanical"
    },
    {
      "description": "Crushing or compression of a person caught between a moving robot link and a fixed structure or workpiece.",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "mechanical"
    },
    {
      "description": "Pinch or entrapment of fingers, hands or limbs in joint clearances, between EOAT and workpiece, or within cable carriers leading to crush injury or amputation.",
      "person_affected": "Nearby Workers and Adjacent Process Operators",
      "hazard_category": "mechanical"
    },
    {
      "description": "Falling payloads, end-effectors or tooling that detach from the robot and impact personnel beneath.",
      "person_affected": "Contractors, Visitors and External Service Personnel",
      "hazard_category": "mechanical"
    },
    {
      "description": "Sudden structural collapse or drop of an arm segment or mounting hardware causing the robot to collapse onto or strike nearby personnel.",
      "person_affected": "Supervisors and Shift Leads",
      "hazard_category": "mechanical"
    },
    {
      "description": "Entanglement of clothing, hair or loose PPE in rotating or reciprocating elements or cable carriers resulting in pulling, strangulation or dragging injuries.",
      "person_affected": "Trainees and Apprentices",
      "hazard_category": "mechanical"
    },
    {
      "description": "Shear injuries where adjacent moving parts or robot-to-machine interfaces create a cutting or shearing action against a person.",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "mechanical"
    },
    {
      "description": "Projectile hazard from sudden release of fixtured parts, fractured tooling, or ejected workpieces striking personnel in the workcell.",
      "person_affected": "Nearby Workers and Adjacent Process Operators",
      "hazard_category": "mechanical"
    },
    {
      "description": "Abrasion, scraping or laceration from contact with moving edges, exposed gears, fractured components or unguarded surfaces.",
      "person_affected": "Cell Operators / Machine Operators (primary users)",
      "hazard_category": "mechanical"
    },
    {
      "description": "Robot tipping or toppling during installation, maintenance or collision, producing impact or crushing of nearby personnel.",
      "person_affected": "Contractors, Visitors and External Service Personnel",
      "hazard_category": "mechanical"
    },
    {
      "description": "Unexpected motion during teach-in, manual guiding or programming that causes the robot to strike or trap the operator.",
      "person_affected": "Robot Programmers and Application Engineers",
      "hazard_category": "mechanical"
    },
    {
      "description": "Abrupt release of stored mechanical energy (springs, preloaded brakes, compressed elements) causing sudden movement that strikes personnel.",
      "person_affected": "Emergency Responders (fire/medical)",
      "hazard_category": "mechanical"
    },
    {
      "description": "Sudden loss of payload retention or gripper release causing handled parts to shift or fall and strike or crush personnel.",
      "person_affected": "Cell Operators / Machine Operators (primary users)",
      "hazard_category": "mechanical"
    },
    {
      "description": "Collision between the robot and other moving plant equipment (e.g., forklifts, conveyors) producing sudden impacts to people in the area.",
      "person_affected": "Automation / Controls Engineers and System Integrators",
      "hazard_category": "mechanical"
    },
    {
      "description": "Trapping and crushing hazards at protective guards, safety fence openings or interlock points when a person is within the safeguarded perimeter.",
      "person_affected": "Safety Officers / EHS Personnel",
      "hazard_category": "mechanical"
    },
    {
      "description": "Sharp fragments or broken component edges from mechanical failure penetrating or lacerating personnel during fracture events.",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "mechanical"
    },
    {
      "description": "High-acceleration starts or stops causing inertial throwing of carried parts, tools or unsecured fixtures that strike personnel or cause secondary impacts.",
      "person_affected": "Supervisors and Shift Leads",
      "hazard_category": "mechanical"
    },
    {
      "description": "Release or presence of hydraulic and gearbox fluids (mineral/synthetic oils, antiwear additives) within the workcell (liquid pooling or film)",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "chemical"
    },
    {
      "description": "Aerosolization or misting of lubricants and compressor/oil carryover (oil mist and aerosols) from pneumatic lines, seals, or high-speed joints",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "chemical"
    },
    {
      "description": "Welding process emissions from EOATs (metal fumes, ozone, nitrogen oxides, metal oxides, flux residues) generated by robot-performed welding tasks",
      "person_affected": "Cell Operators / Machine Operators (primary users)",
      "hazard_category": "chemical"
    },
    {
      "description": "Painting and coating vapours and solvent emissions (VOCs, ketones, aromatic solvents, isocyanates) from automated painting or spraying operations performed by the robot",
      "person_affected": "Nearby Workers and Adjacent Process Operators",
      "hazard_category": "chemical"
    },
    {
      "description": "Release of adhesive, epoxy, or curing-agent vapours and unreacted monomers from end\u2011effector dispensing or fixture bonding operations",
      "person_affected": "Contractors, Visitors and External Service Personnel",
      "hazard_category": "chemical"
    },
    {
      "description": "Use and release of cleaning agents, degreasers, and maintenance solvents (chlorinated solvents, alcohols, alkalines) during service, cleaning or component replacement",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "chemical"
    },
    {
      "description": "Leak or release of coolant, refrigerant or heat-transfer fluids from cooling/ventilation components (fluorinated refrigerants, glycols) into the workcell atmosphere",
      "person_affected": "Automation / Controls Engineers and System Integrators",
      "hazard_category": "chemical"
    },
    {
      "description": "Battery or capacitor electrolyte leakage from power supply or backup units (acidic, alkaline or organic electrolytes) within the controller/power modules",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "chemical"
    },
    {
      "description": "Generation and release of metal particulates and dust (e.g., iron, chromium, nickel) from grinding, wear, abrasion or maintenance operations on links, gears or welds",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "chemical"
    },
    {
      "description": "Residual process chemicals on end effector tooling (welding flux, paint residues, adhesives, lubricants) that remain on parts or tooling and can transfer to operators or workpieces",
      "person_affected": "Cell Operators / Machine Operators (primary users)",
      "hazard_category": "chemical"
    },
    {
      "description": "Release of toxic combustion or thermal decomposition products (gases and particulates from burning insulation, cable jacketing, lubricants or coatings) during thermal events or fires",
      "person_affected": "Emergency Responders (fire/medical)",
      "hazard_category": "chemical"
    },
    {
      "description": "Uncontrolled discharge of compressed gas or utilities that aerosolizes contaminants (oil, solvent residues, particulates) creating airborne chemical exposure in the cell",
      "person_affected": "Trainees and Apprentices",
      "hazard_category": "chemical"
    },
    {
      "description": "Elevated external surface temperatures on servo motors, harmonic drives and joint housings presenting a contact-burn hazard to personnel who touch or service those components.",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "thermal"
    },
    {
      "description": "Hot end effector tools (welding torches, heated grippers, soldering irons) and their immediate tooling interfaces presenting direct burn and radiative-heat exposure to operators and nearby staff.",
      "person_affected": "Cell Operators / Machine Operators (primary users)",
      "hazard_category": "thermal"
    },
    {
      "description": "Radiant heat and hot particles emitted during welding, cutting or thermal-process tasks that expose nearby workers to burns or eye/skin thermal injury.",
      "person_affected": "Nearby Workers and Adjacent Process Operators",
      "hazard_category": "thermal"
    },
    {
      "description": "High-temperature surfaces inside controller, drive and power supply enclosures that can cause contact burns to electricians, programmers or integrators when accessing equipment for diagnostics or service.",
      "person_affected": "Automation / Controls Engineers and System Integrators",
      "hazard_category": "thermal"
    },
    {
      "description": "Hot hydraulic or pneumatic lines, fittings and actuators presenting scalding or contact-burn risk to maintenance personnel and technicians during inspection, service or incidental contact.",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "thermal"
    },
    {
      "description": "Accumulation of heat in confined workcell or guarding leading to elevated ambient temperatures and heat-stress risk for operators, supervisors and other personnel working in the cell.",
      "person_affected": "Cell Operators / Machine Operators (primary users)",
      "hazard_category": "thermal"
    },
    {
      "description": "Residual heat in recently handled workpieces, tooling or EOAT that can burn operators or maintenance staff during manual handling or setup tasks.",
      "person_affected": "Trainees and Apprentices",
      "hazard_category": "thermal"
    },
    {
      "description": "Ignition or smoldering of cable insulation, covers or combustible materials caused by hot components or surfaces creating fire and burn exposure to anyone in the vicinity.",
      "person_affected": "Contractors, Visitors and External Service Personnel",
      "hazard_category": "thermal"
    },
    {
      "description": "Localized high temperatures on safety-rated brakes, mechanical couplings or friction surfaces creating contact-burn hazards during maintenance or when covers are removed.",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "thermal"
    },
    {
      "description": "Release or ejection of hot fluids, steam or heated process liquids from tooling, cooling or utility ports presenting scald/burn risk to technicians and service personnel.",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "thermal"
    },
    {
      "description": "Thermal radiation and hot debris from process tasks (painting ovens, curing, heat-treating, welding) impacting nearby emergency responders or visiting personnel during an incident or intervention.",
      "person_affected": "Emergency Responders (fire/medical)",
      "hazard_category": "thermal"
    },
    {
      "description": "Hot smoke, fumes or combustion byproducts from overheated components or process materials creating inhalation-thermal exposure and secondary burn risk to safety officers, supervisors and adjacent workers.",
      "person_affected": "Safety Officers / EHS Personnel",
      "hazard_category": "thermal"
    },
    {
      "description": "Contaminated end effector (EOAT) surfaces acting as fomites transferring biological agents (bacteria, viruses, fungi) between workpieces, tooling and personnel",
      "person_affected": "Cell Operators / Machine Operators (primary users)",
      "hazard_category": "biological"
    },
    {
      "description": "Teach pendant, HMI and local control surfaces becoming contaminated and serving as touch-transfer vectors for pathogens between operators and maintenance staff",
      "person_affected": "Robot Programmers and Application Engineers",
      "hazard_category": "biological"
    },
    {
      "description": "Cooling, ventilation or condensate systems within the robot enclosure supporting microbial growth (mold, Legionella) with potential aerosolization into the workcell air",
      "person_affected": "Nearby Workers and Adjacent Process Operators",
      "hazard_category": "biological"
    },
    {
      "description": "Biofilm formation and microbial contamination in pneumatic/hydraulic lines, vacuum hoses or gripper suction systems leading to release of contaminated fluids or aerosols during operation or maintenance",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "biological"
    },
    {
      "description": "Accumulation of lubricants, oils and organic residues on links, cable carriers and covers promoting bacterial/fungal proliferation and subsequent transfer to personnel or products",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "biological"
    },
    {
      "description": "Robot acting as a mechanical vector that transfers biological contamination between distinct production zones (e.g., from \u201cdirty\u201d to \u201cclean\u201d areas) causing cross-contamination of products and surfaces",
      "person_affected": "Nearby Workers and Adjacent Process Operators",
      "hazard_category": "biological"
    },
    {
      "description": "Aerosolization of biological contaminants (dust, spores, dried bodily fluids, contaminated process residues) by high-speed joint movements or vibration dispersing infectious material within the cell",
      "person_affected": "Cell Operators / Machine Operators (primary users)",
      "hazard_category": "biological"
    },
    {
      "description": "Protective guards, light curtains and interlocks becoming contaminated and subsequently transmitting pathogens to technicians during inspection, bypassing safe separation and increasing exposure risk",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "biological"
    },
    {
      "description": "Contaminated waste or spill reservoirs (coolant traps, drip trays, filtrate collection) within or under the robot accumulating biological hazards that expose cleaners and service personnel during routine cleaning",
      "person_affected": "Contractors, Visitors and External Service Personnel",
      "hazard_category": "biological"
    },
    {
      "description": "Exposure of emergency responders to biological hazards on robot surfaces or in the workcell following a worker injury (bloodborne pathogens or other bodily-fluid contamination) during rescue or first aid",
      "person_affected": "Emergency Responders (fire/medical)",
      "hazard_category": "biological"
    },
    {
      "description": "Inadequate materials and surface finishes on manipulators and covers that impede effective disinfection, allowing persistent microbial reservoirs and recurring contamination events",
      "person_affected": "Supervisors and Shift Leads",
      "hazard_category": "biological"
    },
    {
      "description": "Contaminated vision cameras, force/torque sensors or end-of-arm tooling that introduce or redistribute biological agents when touched or adjusted by programmers, integrators or operators",
      "person_affected": "Automation / Controls Engineers and System Integrators",
      "hazard_category": "biological"
    },
    {
      "description": "Provision of incorrect or corrupted joint state and motion-command information (joint positions, velocities, torques) presented on the teach pendant/HMI or consumed by the motion controller",
      "person_affected": "Cell Operators / Machine Operators (primary users)",
      "hazard_category": "information"
    },
    {
      "description": "Missing, delayed, suppressed or ambiguous diagnostic and fault information (error codes, fault history, maintenance warnings) on service interfaces, logs or diagnostic tools",
      "person_affected": "Maintenance Technicians and Electricians",
      "hazard_category": "information"
    },
    {
      "description": "Inaccurate or inconsistent configuration and parameter information exposed by controller or documentation (payload, inertia, joint limits, safety function settings, firmware versions, IO mapping)",
      "person_affected": "Automation / Controls Engineers and System Integrators",
      "hazard_category": "information"
    },
    {
      "description": "Corrupted, stale or delayed perception and proximity information (vision/camera, structured light, proximity/collision sensors, wrist force/torque) provided to application software, motion planner or simulation",
      "person_affected": "Robot Programmers and Application Engineers",
      "hazard_category": "information"
    },
    {
      "description": "False, misleading or mismatched safety-state information communicated among controller, safety PLC, and HMIs (EMO/stop status, protective stop vs monitored stop, safe-limited speed indication)",
      "person_affected": "Safety Officers / EHS Personnel",
      "hazard_category": "information"
    },
    {
      "description": "Lack of auditable, traceable change history or ambiguous firmware/documentation version information that prevents verification of safety-relevant updates and configuration changes",
      "person_affected": "Supervisors and Shift Leads",
      "hazard_category": "information"
    },
    {
      "description": "Unauthorized, spoofed or forged network and fieldbus messages or UI prompts that misrepresent robot operating mode, intent or movement status to nearby personnel and systems",
      "person_affected": "Nearby Workers and Adjacent Process Operators",
      "hazard_category": "information"
    },
    {
      "description": "Confusing, inconsistent or incomplete instructional information and mode labels on the teach pendant, local HMI and training materials (operation modes, interlock behavior, emergency procedures)",
      "person_affected": "Trainees and Apprentices",
      "hazard_category": "information"
    },
    {
      "description": "Insufficient or incorrect access-control and authorization information presented by system interfaces (user roles, login status, privilege levels, remote-service access indicators)",
      "person_affected": "Contractors, Visitors and External Service Personnel",
      "hazard_category": "information"
    },
    {
      "description": "Unavailable, incomplete or misleading emergency-state and site-safety information on local and remote interfaces (EMO activation state, safe-power down progress, presence of hazardous tooling or media)",
      "person_affected": "Emergency Responders (fire/medical)",
      "hazard_category": "information"
    }
  ]
}"""
    system_str = """
    {
  "name": "Articulated Robot Arm",
  "components": [
    "Rotary joints (4\u20137 DOF typical)",
    "Links and structural members (steel/aluminum/composite)",
    "Base / mounting flange",
    "Servo motors and servo drives (brushless DC/AC)",
    "Harmonic drive / planetary gearboxes",
    "Encoders (absolute/relative, joint-level)",
    "Wrist force/torque sensor",
    "Vision cameras (2D/3D/structured light)",
    "Proximity and collision sensors",
    "Temperature and current sensors",
    "Controller (real-time motion controller / industrial PC)",
    "Controller software (motion planner, safety and diagnostics)",
    "Power supply and DC bus / cabling harness",
    "Emergency stop (EMO) circuit and E-stop switches",
    "Safety PLC / safety relay module",
    "Safety-rated brakes (spring-applied)",
    "Light curtains, safety fences, interlocks and protective guards",
    "Teach pendant / HMI and local control panel",
    "End effector / interchangeable EOAT (electric, pneumatic, hydraulic grippers, welding torches, weld guns)",
    "Pneumatic and/or hydraulic utility ports (optional)",
    "Mounting hardware and mechanical interfaces",
    "Protective covers and cable carriers",
    "Cooling / ventilation components",
    "Grounding and fault-protection components",
    "Optional collaborative sensors and torque-limited joints",
    "Documentation and firmware (version-controlled)"
  ],
  "description": "Multi-jointed articulated manipulator (typically 4\u20137 degrees of freedom) designed for industrial tasks such as pick-and-place, assembly, welding, painting, machine tending and material handling. Typical industrial size classes have payloads in the ~1\u201350 kg range and reaches from ~0.5\u20133 m (varies by model). Joints have configurable position/velocity limits, encoders for closed-loop control, and force/torque sensing at the wrist for compliance and contact tasks. Motion control is implemented on a real-time controller supporting industrial fieldbuses and protocols (EtherCAT, PROFINET, CANopen, Modbus) with safety functions (EMO, protective stop, safety-rated monitored stop, safe limited speed) designed to meet common safety integrity targets (e.g., PL d / SIL 2 as a baseline, configurable by design). Mechanical and electrical interfaces include mounting flange, power and signal cabling, pneumatic/hydraulic ports as applicable, and IP ratings typically in the IP54\u2013IP65 range for industrial environments. Design considerations for HARA include joint limits, max joint speeds (up to several hundred \u00b0/s depending on model), accelerations suitable for cycle-time requirements, braking and holdability, collision detection and limiting, functional safety architecture, control/communication protocols, grounding and EMC, and maintainability (access to lubrications, serviceable covers, spare parts and diagnostics).",
  "actuators": [
    "Servo motors (primary; brushless DC/AC)",
    "Safety-rated spring-applied brakes (joint brakes)",
    "Pneumatic actuators (grippers/EOAT)",
    "Hydraulic actuators (heavy-payload variants, optional)",
    "Electric linear actuators (telescopic or Cartesian EOATs, optional)",
    "Stepper motors (rare/smaller/low-cost variants)",
    "Gripper actuators (electric or pneumatic end-effector actuators)"
  ],
  "environment": [
    "Industrial factory / manufacturing cell / assembly line",
    "Shared workcell with human operators (collaborative or safeguarded cell)",
    "Machine-tending cell / CNC workshop",
    "Research laboratory / test lab",
    "Prototyping workshop",
    "Warehouse / logistics area (robotic picking)",
    "Cleanroom or controlled environment (when specifically designed)",
    "Installation / field service sites"
  ],
  "people": [
    "Cell Operators / Machine Operators (primary users)",
    "Maintenance Technicians and Electricians",
    "Automation / Controls Engineers and System Integrators",
    "Robot Programmers and Application Engineers",
    "Safety Officers / EHS Personnel",
    "Supervisors and Shift Leads",
    "Nearby Workers and Adjacent Process Operators",
    "Trainees and Apprentices",
    "Contractors, Visitors and External Service Personnel",
    "Emergency Responders (fire/medical)"
  ]
}"""
    hazards_json = json.loads(hazards_string)


    # Create SafetyRatingDetermination instance with automotive domain (ASIL).
    # Provide hazards as a JSON string (list) so __init__ can json.loads it.
    safety_rating = SafetyRatingDetermination(
        system_description=system_str,
        hazards=json.dumps(hazards_json),
        domain="automotive"  # Use ASIL (ISO 26262)
    )
    asil_output = safety_rating.generate(batch_size=10)
    print("ASIL Determination Output:")
    print(asil_output)
if __name__ == "__main__":
    # Run the test function directly so this file can be executed as a script.
    test_generate_asil_determinations_from_saved_outputs()

