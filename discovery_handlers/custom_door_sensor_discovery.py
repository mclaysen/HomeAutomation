from discovery_handlers.door_sensor_discovery import DoorSensorDiscovery


class CustomDoorSensorDiscovery(DoorSensorDiscovery):
    """Custom firmware also reports battery ok and tamper closed, so battery and
    cover are binary sensors instead of one-off events."""

    def _getBatteryComponent(self) -> dict:
        return {
            "p": "binary_sensor",
            "name": self.sensorName + " Battery Status",
            "device_class": "battery",
            "value_template": "{{ value_json.cmd | int(0) }}",
            "payload_on": 6,
            "payload_off": 9,
            "unique_id": self.getUniquePrefix("battery"),
        }

    def _getCoverComponent(self) -> dict:
        return {
            "p": "binary_sensor",
            "name": self.sensorName + " Cover Status",
            "device_class": "tamper",
            "value_template": "{{ value_json.cmd | int(0) }}",
            "payload_on": 7,
            "payload_off": 8,
            "unique_id": self.getUniquePrefix("coverstate"),
        }

    def getComponentTopicMap(self, defaultTopic: str) -> dict[str, str]:
        return {
            "doorStatus": defaultTopic + "/state/door",
            "batteryStatus": defaultTopic + "/state/battery",
            "coverStatus": defaultTopic + "/state/cover",
        }
