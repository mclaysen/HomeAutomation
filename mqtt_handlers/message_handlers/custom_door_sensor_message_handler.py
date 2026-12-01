from models.door_sensor import DoorCommand
from mqtt_handlers.message_handlers.door_sensor_message_handler import (
    DoorSensorMessageHandler,
)


class CustomDoorSensorMessageHandler(DoorSensorMessageHandler):
    """Custom firmware also reports battery ok and tamper closed, so battery and
    cover are published as states instead of one-off events."""

    def _publish_command(self, topic_prefix: str, command: int, report: dict) -> None:
        if command in (DoorCommand.REED_OPEN.value, DoorCommand.REED_CLOSE.value):
            self._publish(f"{topic_prefix}/state/door", report)
        elif command in (DoorCommand.BATTERY_LOW.value, DoorCommand.BATTERY_OK.value):
            self._publish(f"{topic_prefix}/state/battery", report)
        elif command in (DoorCommand.TAMPER_OPEN.value, DoorCommand.TAMPER_CLOSE.value):
            self._publish(f"{topic_prefix}/state/cover", report)
        else:
            self.logger.warning("Unknown door sensor command: %s", command)
