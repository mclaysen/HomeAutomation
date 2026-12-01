from discovery_handlers.abstract_discovery_handler import AbstractDiscoveryHandler
from models.sensor_types import SensorType


class DoorSensorDiscovery(AbstractDiscoveryHandler):
    def __init__(self, sensorName: str, sensorId: str, sensorModel: str | None) -> None:
        super().__init__(SensorType.DOOR_SENSOR, sensorName, sensorId, sensorModel)
        self.sensorName = sensorName.upper()

    def __getDeviceSoftware(self) -> str:
        if self.sensorModel is not None:
            return self.sensorModel
        else:
            return "Unknown Door Sensor"

    # Original firmware never reports battery ok or tamper closed, so battery
    # low and tamper open are one-off events.
    def _getBatteryComponent(self) -> dict:
        return {
            "p": "event",
            "name": self.sensorName + " Battery Status",
            "value_template": '{"event_type": "battery_low"}',
            "event_types": ["battery_low"],
            "unique_id": self.getUniquePrefix("battery"),
        }

    def _getCoverComponent(self) -> dict:
        return {
            "p": "event",
            "name": self.sensorName + " Cover Status",
            "value_template": '{"event_type": "cover_open"}',
            "event_types": ["cover_open"],
            "unique_id": self.getUniquePrefix("coverstate"),
        }

    def getComponentTopicMap(self, defaultTopic: str) -> dict[str, str]:
        return {
            "doorStatus": defaultTopic + "/state/door",
            "batteryStatus": defaultTopic + "/event/battery",
            "coverStatus": defaultTopic + "/event/cover",
        }

    def getDiscoveryPayload(self, stateTopic: str) -> dict:
        payload = {
            "dev": {
                "ids": self.sensorId,
                "name": self.sensorName + " Door Sensor",
                "mf": "Golden Security",
                "mdl": "GS-WDS07",
                "sw": self.__getDeviceSoftware(),
            },
            "o": self.getOriginInfo(),
            "cmps": {
                "doorStatus": {
                    "p": "binary_sensor",
                    "name": self.sensorName + " Door Status",
                    "device_class": "door",
                    "value_template": "{{ value_json.cmd | int(0) }}",
                    "payload_on": 10,
                    "payload_off": 14,
                    "unique_id": self.getUniquePrefix("openstate"),
                },
                "batteryStatus": self._getBatteryComponent(),
                "coverStatus": self._getCoverComponent(),
                "readReceived": {
                    "p": "sensor",
                    "device_class": "timestamp",
                    "value_template": "{{ as_datetime(value_json.time) }}",
                    "unique_id": self.getUniquePrefix("readreceived"),
                    "name": self.sensorName + " Read Received",
                },
            },
            "qos": 0,
        }
        return self.applyComponentTopicMap(payload, stateTopic)
