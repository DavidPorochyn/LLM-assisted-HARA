import src.vector_merge as vm

merger = vm.VectorMerger("openai:gpt-5-mini")

str = [
    "The car is red",
    "The automobile is red",
    "The chassis should be red",
    "The chassis should not be red",
    "The chassis might be red",
    "There are only two colors = {red, blue}. The car is not blue",
    "The car is blue",
    "The car is not red"
]

merged = merger.merge(str, threshold=0.6)

print("\n".join(merged))

print("\nScenario 2 --------------------------------\n")

str = [
    "The system shall halt the vehicle if the distance to the object is less than 2 meters.",
    "The function must stop the car when the gap to the obstacle is under 2 meters.",
    "The Battery Management System (BMS) shall disconnect the high-voltage contactors in the event of a crash.",
    "In the event of a crash, the high-voltage contactors shall be disconnected by the BMS.",
    "The system shall transition to Safe State within 200 ms after fault detection.",
    "The system shall transition to Safe State within 0.2 seconds of detecting a fault.",
    "The Lane Keep Assist shall only activate when vehicle speed is above 60 kph.",
    "The Lane Keep Assist shall be inhibited when vehicle speed is 60 kph or less.",
    "The system must prevent unintended acceleration greater than 0.2g.",
    "The system must prevent unintended acceleration that exceeds the safe threshold (0.2g).",
    "If door is open AND speed > 0, the parking brake shall engage.",
    "The parking brake shall engage if the vehicle is moving and the door is not closed.",
]

merged = merger.merge(str, threshold=0.6)
print("\n".join(merged))

print("\nScenario 3 --------------------------------\n")

str = [
    "The parking brake shall engage if the vehicle is moving and the door is not closed.",
]

merged = merger.merge(str, threshold=0.6)
print("\n".join(merged))
