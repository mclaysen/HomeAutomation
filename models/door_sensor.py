import logging
from enum import Enum

from utilities import normalize_timestamp


class DoorCommand(Enum):
    # TAMPER_CLOSE and BATTERY_OK are only sent by the custom firmware.
    BATTERY_LOW = 0x06
    TAMPER_OPEN = 0x07
    TAMPER_CLOSE = 0x08
    BATTERY_OK = 0x09
    REED_OPEN = 0x0A
    REED_CLOSE = 0x0E


class DoorSensor:
    def __init__(self, time: str, model: str, id: int, cmd: int, tristate: str) -> None:
        self.time = time
        # rtl_433 reports every one of these sensors as "Generic-Remote"; the id tells them apart.
        self.model = "Custom-Door-Sensor" if id == 30409 else model
        self.id = id
        self.command = cmd
        self.tri_state = tristate

    @property
    def time(self) -> str:
        return self._time

    @time.setter
    def time(self, value: str) -> None:
        try:
            self._time = normalize_timestamp(value)
        except ValueError as value_error:
            logging.error("Error normalizing timestamp: %s", value_error)
            raise ValueError(f"Invalid timestamp format: {value}") from value_error

    @classmethod
    def from_dict(cls, data: dict) -> "DoorSensor":
        # Convert keys with spaces to keys with underscores
        data = {key.replace(" ", "_"): value for key, value in data.items()}
        return cls(**data)

    def to_dict(self) -> dict:
        return {
            "time": self.time,
            "model": self.model,
            "id": self.id,
            "cmd": self.command,
            "tristate": self.tri_state,
        }
