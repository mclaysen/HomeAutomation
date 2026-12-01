import enum


class DeviceType(enum.Enum):
    GENERIC_RF_433 = 1
    ENERGY_METER = 2
    HOME_ASSISTANT = 3
    LEAK_SENSOR = 4
    DOOR_SENSOR = 5
    CUSTOM_DOOR_SENSOR = 6
