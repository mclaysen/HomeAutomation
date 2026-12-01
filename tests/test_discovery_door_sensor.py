from assertpy import assert_that


def test_door_sensor_model_discovery_payload_device_data():
    from discovery_handlers.door_sensor_discovery import DoorSensorDiscovery

    discovery = DoorSensorDiscovery("TestSensor", "1234", "GS-WDS07")
    payload = discovery.getDiscoveryPayload("rtl_433/TestSensor")
    assert_that(payload).contains_key("dev")
    assert_that(payload["dev"]).contains_key("ids")
    assert_that(payload["dev"]["ids"]).is_equal_to("1234")
    assert_that(payload["dev"]).contains_key("name")
    assert_that(payload["dev"]["name"]).is_equal_to("TESTSENSOR Door Sensor")
    assert_that(payload["dev"]).contains_key("mdl")
    assert_that(payload["dev"]["mdl"]).is_equal_to("GS-WDS07")
    assert_that(payload["dev"]).contains_key("sw")
    assert_that(payload["dev"]["sw"]).is_equal_to("GS-WDS07")


def test_door_sensor_discovery_payload_components():
    from discovery_handlers.door_sensor_discovery import DoorSensorDiscovery

    discovery = DoorSensorDiscovery("TestSensor", "1234", "Generic-Remote")
    payload = discovery.getDiscoveryPayload("rtl_433/TestSensor")
    assert_that(payload).contains_key("cmps")
    assert_that(payload["cmps"]).contains_key("doorStatus")
    assert_that(payload["cmps"]["doorStatus"]).contains_key("value_template")
    assert_that(payload["cmps"]["doorStatus"]["value_template"]).is_equal_to(
        "{{ value_json.cmd | int(0) }}"
    )
    assert_that(payload["cmps"]["doorStatus"]).contains_key("payload_on")
    assert_that(payload["cmps"]["doorStatus"]["payload_on"]).is_equal_to(10)
    assert_that(payload["cmps"]["doorStatus"]).contains_key("payload_off")
    assert_that(payload["cmps"]["doorStatus"]["payload_off"]).is_equal_to(14)
    assert_that(payload["cmps"]["doorStatus"]).contains_key("state_topic")
    assert_that(payload["cmps"]["doorStatus"]["state_topic"]).is_equal_to(
        "rtl_433/TestSensor/state/door"
    )
    cover = payload["cmps"]["coverStatus"]
    assert_that(cover["p"]).is_equal_to("event")
    assert_that(cover["event_types"]).is_equal_to(["cover_open"])
    assert_that(cover["state_topic"]).is_equal_to("rtl_433/TestSensor/event/cover")
    battery = payload["cmps"]["batteryStatus"]
    assert_that(battery["p"]).is_equal_to("event")
    assert_that(battery["event_types"]).is_equal_to(["battery_low"])
    assert_that(battery["state_topic"]).is_equal_to("rtl_433/TestSensor/event/battery")


def test_custom_door_sensor_discovery_uses_binary_sensors_for_battery_and_cover():
    from discovery_handlers.custom_door_sensor_discovery import (
        CustomDoorSensorDiscovery,
    )

    discovery = CustomDoorSensorDiscovery("TestSensor", "1234", "Custom-Door-Sensor")
    payload = discovery.getDiscoveryPayload("rtl_433/TestSensor")
    cover = payload["cmps"]["coverStatus"]
    assert_that(cover["p"]).is_equal_to("binary_sensor")
    assert_that(cover["device_class"]).is_equal_to("tamper")
    assert_that(cover["payload_on"]).is_equal_to(7)
    assert_that(cover["payload_off"]).is_equal_to(8)
    assert_that(cover["state_topic"]).is_equal_to("rtl_433/TestSensor/state/cover")
    battery = payload["cmps"]["batteryStatus"]
    assert_that(battery["p"]).is_equal_to("binary_sensor")
    assert_that(battery["device_class"]).is_equal_to("battery")
    assert_that(battery["payload_on"]).is_equal_to(6)
    assert_that(battery["payload_off"]).is_equal_to(9)
    assert_that(battery["state_topic"]).is_equal_to("rtl_433/TestSensor/state/battery")


def test_discovery_factory_picks_custom_discovery_for_custom_door_sensor():
    from discovery_handlers.custom_door_sensor_discovery import (
        CustomDoorSensorDiscovery,
    )
    from discovery_handlers.discovery_factory import DiscoveryFactory
    from discovery_handlers.door_sensor_discovery import DoorSensorDiscovery
    from models.sensor_types import SensorType

    factory = DiscoveryFactory()
    custom = factory.get_discovery_object(
        SensorType.DOOR_SENSOR, "master", "1", "Custom-Door-Sensor"
    )
    standard = factory.get_discovery_object(
        SensorType.DOOR_SENSOR, "guest", "2", "Generic-Remote"
    )

    assert_that(custom).is_instance_of(CustomDoorSensorDiscovery)
    assert_that(type(standard)).is_equal_to(DoorSensorDiscovery)
