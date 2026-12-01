import json
import logging

from models.door_sensor import DoorCommand, DoorSensor
from models.sensor_mappings import Config
from mqtt_handlers.ports.publisher_port import PublisherPort
from mqtt_handlers.subscriber_model import SubscriberModel


class DoorSensorMessageHandler:
    def __init__(
        self,
        subscriberData: SubscriberModel,
        appSettings: Config,
        publisherPort: PublisherPort,
        logger: logging.Logger,
    ):
        self.appSettings = appSettings
        self.publisherPort = publisherPort
        self.logger = logger
        self.deviceType = subscriberData.deviceType

    def _publish(self, topic: str, payload: dict) -> None:
        self.publisherPort.publish(topic, json.dumps(payload), 0, False)

    def on_message(self, payload: DoorSensor) -> None:
        self.logger.debug(payload)

        door_model = next(
            (
                model
                for model in self.appSettings.ModelMappings
                if model.model == payload.model
            ),
            None,
        )
        if door_model is None:
            self.logger.warning("No matching door model found for %s", payload.model)
            return

        sensor = next(
            (sensor for sensor in door_model.sensors if sensor.id == payload.id),
            None,
        )
        if sensor is None:
            self.logger.warning("No sensor found for %s", payload.id)
            return

        topic_prefix = f"rtl_433/{sensor.name}"
        self._publish(topic_prefix, {"time": payload.time})

        report = {
            "id": payload.id,
            "model": payload.model,
            "time": payload.time,
            "cmd": payload.command,
        }
        self._publish_command(topic_prefix, payload.command, report)

    # Original firmware never reports battery ok or tamper closed, so battery
    # low and tamper open are one-off events.
    def _publish_command(self, topic_prefix: str, command: int, report: dict) -> None:
        if command in (DoorCommand.REED_OPEN.value, DoorCommand.REED_CLOSE.value):
            self._publish(f"{topic_prefix}/state/door", report)
        elif command == DoorCommand.BATTERY_LOW.value:
            self._publish(f"{topic_prefix}/event/battery", report)
        elif command == DoorCommand.TAMPER_OPEN.value:
            self._publish(f"{topic_prefix}/event/cover", report)
        else:
            self.logger.warning("Unknown door sensor command: %s", command)
