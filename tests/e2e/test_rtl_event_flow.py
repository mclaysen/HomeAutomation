"""End-to-end flow for an rtl_433 event, with only the MQTT network edges faked.

Path under test (set a breakpoint at any step to follow an event):

    rtl_433 JSON on MQTT
      -> MessageHandlerFactory.on_message         (parse + choose model class)
      -> LeakSensor / TempSensor .from_dict       (models/)
      -> MessageHandlerFactory.__create_message_handler
      -> LeakSensorHandler / GenericRtlMessageHandler .on_message
      -> publisher.publish                        (what Home Assistant would receive)

Watch the trace live:
    .venv/bin/python -m pytest tests/e2e -s -o log_cli=true -o log_cli_level=DEBUG
"""

import json
import logging

import pytest
from assertpy import assert_that
from paho.mqtt.client import MQTTMessage

from models.device_type import DeviceType
from models.sensor_mappings import Config
from mqtt_handlers.message_handlers import message_handler_factory
from mqtt_handlers.message_handlers.message_handler_factory import MessageHandlerFactory
from mqtt_handlers.subscriber_model import SubscriberModel
from tests.fake_mqttsubscriber import FakeMqttPublisher

RTL_TOPIC = "rtl_433/+/events/#"

APP_SETTINGS = {
    "DTE_IP": "127.0.0.1",
    "RTL_IP": "127.0.0.1",
    "HOME_ASSISTANT_IP": "127.0.0.1",
    "ModelMappings": [
        {
            "Model": "Govee-Water",
            "SensorType": "LEAK_SENSOR",
            "Sensors": [{"name": "kitchen_sink", "id": 7347}],
        },
        {
            "Model": "Acurite-Tower",
            "SensorType": "TEMP_SENSOR",
            "Sensors": [{"name": "basement", "id": 5161}],
        },
        {
            "Model": "Generic-Remote",
            "SensorType": "DOOR_SENSOR",
            "Sensors": [{"name": "guest_closet", "id": 23112}],
        },
        {
            "Model": "Custom-Door-Sensor",
            "SensorType": "DOOR_SENSOR",
            "Sensors": [{"name": "master_closet", "id": 30409}],
        },
    ],
}


class StubSubscriber:
    """Stands in for MqttSubscriber: keeps the callback instead of opening a socket."""

    def __init__(self, subscriber_data, logger):
        self.callback = None

    def connect(self, callback=None):
        self.callback = callback

    def quit(self):
        pass


@pytest.fixture
def logger(caplog):
    caplog.set_level(logging.DEBUG)
    return logging.getLogger("e2e")


@pytest.fixture
def publisher(logger):
    return FakeMqttPublisher(logger)


@pytest.fixture
def factory(monkeypatch, publisher, logger):
    monkeypatch.setattr(message_handler_factory, "MqttSubscriber", StubSubscriber)
    subscriber_data = SubscriberModel(
        DeviceType.GENERIC_RF_433, "127.0.0.1", 1883, RTL_TOPIC
    )
    return MessageHandlerFactory(
        subscriber_data, publisher, Config.from_dict(APP_SETTINGS), logger
    )


def receive(factory: MessageHandlerFactory, topic: str, event: dict) -> None:
    """Deliver an event the way paho does when the broker pushes a message."""
    message = MQTTMessage(topic=topic.encode())
    message.payload = json.dumps(event).encode()
    factory.subscriber.callback(None, None, message)


def published(publisher: FakeMqttPublisher) -> dict[str, dict]:
    return {
        topic: json.loads(payload)
        for topic, payload, _, _ in publisher.published_messages
    }


def test_water_leak_event_is_published_for_home_assistant(factory, publisher):
    receive(
        factory,
        "rtl_433/rtl/events/Govee-Water/7347",
        {
            "time": "2026-09-02T22:48:25-04:00",
            "model": "Govee-Water",
            "id": 7347,
            "event": "Water Leak",
            "code": "0x01",
            "mic": "CRC",
            "detect_wet": 1,
            "leak_num": 3,
        },
    )

    messages = published(publisher)
    assert_that(messages.keys()).contains_only(
        "rtl_433/leak_sensor/kitchen_sink",
        "rtl_433/leak_sensor/kitchen_sink/state/leak",
    )
    assert_that(messages["rtl_433/leak_sensor/kitchen_sink"]).is_equal_to(
        {"time": "2026-09-02T22:48:25-04:00"}
    )
    assert_that(messages["rtl_433/leak_sensor/kitchen_sink/state/leak"]).is_equal_to(
        {
            "id": 7347,
            "model": "Govee-Water",
            "time": "2026-09-02T22:48:25-04:00",
            "event": "Water Leak",
            "detect_wet": True,
            "leak_num": 3,
        }
    )


def test_temperature_event_is_published_under_sensor_name(factory, publisher):
    receive(
        factory,
        "rtl_433/rtl/events/Acurite-Tower/5161",
        {
            "time": "2026-09-02T22:48:25-04:00",
            "model": "Acurite-Tower",
            "id": 5161,
            "channel": "A",
            "battery_ok": 1,
            "temperature_C": 18.5,
            "humidity": 45,
            "mic": "CHECKSUM",
        },
    )

    messages = published(publisher)
    assert_that(messages.keys()).contains_only("rtl_433/basement")
    assert_that(messages["rtl_433/basement"]).contains_entry(
        {"temperature_C": 18.5}, {"humidity": 45}
    )


def door_event(sensor_id: int, cmd: int) -> dict:
    return {
        "time": "2026-09-02T22:48:25-04:00",
        "model": "Generic-Remote",
        "id": sensor_id,
        "cmd": cmd,
        "tristate": "Z1ZX10XZ001X",
    }


def assert_door_command(factory, publisher, sensor_id, name, model, cmd, topic_suffix):
    receive(
        factory,
        f"rtl_433/rtl/events/Generic-Remote/{sensor_id}",
        door_event(sensor_id, cmd),
    )

    messages = published(publisher)
    assert_that(messages.keys()).contains_only(
        f"rtl_433/{name}", f"rtl_433/{name}/{topic_suffix}"
    )
    assert_that(messages[f"rtl_433/{name}"]).is_equal_to(
        {"time": "2026-09-02T22:48:25-04:00"}
    )
    assert_that(messages[f"rtl_433/{name}/{topic_suffix}"]).is_equal_to(
        {
            "id": sensor_id,
            "model": model,
            "time": "2026-09-02T22:48:25-04:00",
            "cmd": cmd,
        }
    )


@pytest.mark.parametrize(
    "cmd, topic_suffix",
    [
        (10, "state/door"),
        (14, "state/door"),
        (6, "event/battery"),
        (7, "event/cover"),
    ],
)
def test_standard_door_command_is_published_to_its_topic(
    factory, publisher, cmd, topic_suffix
):
    assert_door_command(
        factory, publisher, 23112, "guest_closet", "Generic-Remote", cmd, topic_suffix
    )


@pytest.mark.parametrize("cmd", [8, 9, 99])
def test_standard_door_ignores_commands_original_firmware_never_sends(
    factory, publisher, cmd
):
    receive(factory, "rtl_433/rtl/events/Generic-Remote/23112", door_event(23112, cmd))

    assert_that(published(publisher).keys()).contains_only("rtl_433/guest_closet")


# DoorSensor renames id 30409 to "Custom-Door-Sensor" so it matches that mapping.
@pytest.mark.parametrize(
    "cmd, topic_suffix",
    [
        (10, "state/door"),
        (14, "state/door"),
        (6, "state/battery"),
        (9, "state/battery"),
        (7, "state/cover"),
        (8, "state/cover"),
    ],
)
def test_custom_door_command_is_published_to_its_topic(
    factory, publisher, cmd, topic_suffix
):
    assert_door_command(
        factory,
        publisher,
        30409,
        "master_closet",
        "Custom-Door-Sensor",
        cmd,
        topic_suffix,
    )


def test_event_from_unmapped_door_sensor_is_not_published(factory, publisher):
    receive(factory, "rtl_433/rtl/events/Generic-Remote/1", door_event(1, 10))

    assert_that(publisher.published_messages).is_empty()


def test_event_from_unmapped_sensor_is_not_published(factory, publisher):
    receive(
        factory,
        "rtl_433/rtl/events/Acurite-Tower/9999",
        {
            "time": "2026-09-02T22:48:25-04:00",
            "model": "Acurite-Tower",
            "id": 9999,
            "channel": "A",
            "battery_ok": 1,
            "temperature_C": 18.5,
            "humidity": 45,
            "mic": "CHECKSUM",
        },
    )

    assert_that(publisher.published_messages).is_empty()


def test_event_from_unknown_model_is_not_published(factory, publisher):
    receive(
        factory,
        "rtl_433/rtl/events/Mystery/1",
        {"time": "2026-09-02T22:48:25-04:00", "model": "Mystery", "id": 1},
    )

    assert_that(publisher.published_messages).is_empty()
