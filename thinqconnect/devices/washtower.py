"""
    * SPDX-FileCopyrightText: Copyright 2024 LG Electronics Inc.
    * SPDX-License-Identifier: Apache-2.0
"""
from dataclasses import dataclass
from typing import Any, ClassVar

from .connect_device import ConnectBaseDevice, ConnectDeviceProfile
from .const import Location, Property
from .dryer import DryerDevice, DryerProfile
from .washer import WasherSubDevice, WasherSubProfile


class WashTowerProfile(ConnectDeviceProfile):
    def __init__(self, profile: dict[str, Any]):
        super().__init__(
            profile, location_map={"DRYER": Location.DRYER, "WASHER": Location.WASHER}, use_sub_profile_only=True
        )
        for location_name, attr_key in self._LOCATION_MAP.items():
            _sub_profile = (
                WasherSubProfile(
                    profile=profile.get(attr_key), location_name=Location.WASHER, use_sub_notification=True
                )
                if location_name == "WASHER"
                else DryerProfile(profile=profile.get(attr_key))
            )
            self._set_sub_profile(attr_key, _sub_profile)
            self._set_location_properties(attr_key, _sub_profile.properties)
        self.generate_property_map()


class WasherDeviceSingle(WasherSubDevice):
    """Washtower Washer Single Device."""

    async def set_washer_operation_mode(self, operation: str) -> dict | None:
        payload = self.profiles.get_enum_attribute_payload(Property.WASHER_OPERATION_MODE, operation)
        return await self._do_attribute_command({"washer": {**payload}})

    async def set_relative_hour_to_start(self, hour: int) -> dict | None:
        payload = self.profiles.get_range_attribute_payload(Property.RELATIVE_HOUR_TO_START, hour)
        return await self._do_attribute_command({"washer": {**payload}})

    async def set_relative_hour_to_stop(self, hour: int) -> dict | None:
        payload = self.profiles.get_range_attribute_payload(Property.RELATIVE_HOUR_TO_STOP, hour)
        return await self._do_attribute_command({"washer": {**payload}})


class DryerDeviceSingle(DryerDevice):
    """Washtower Dryer Single Device."""

    _EXTEND_SET_FN_NAME: ClassVar[list] = ["set_relative_time_to_start", "set_relative_time_to_stop"]

    async def set_dryer_operation_mode(self, operation: str) -> dict | None:
        payload = self.profiles.get_enum_attribute_payload(Property.DRYER_OPERATION_MODE, operation)
        return await self._do_attribute_command({"dryer": {**payload}})

    async def set_relative_hour_to_start(self, hour: int) -> dict | None:
        payload = self.profiles.get_range_attribute_payload(Property.RELATIVE_HOUR_TO_START, hour)
        return await self._do_attribute_command({"dryer": {**payload}})

    async def set_relative_hour_to_stop(self, hour: int) -> dict | None:
        payload = self.profiles.get_range_attribute_payload(Property.RELATIVE_HOUR_TO_STOP, hour)
        return await self._do_attribute_command({"dryer": {**payload}})

    async def set_relative_time_to_start(self, hour: int) -> dict | None:
        return await self.set_relative_hour_to_start(hour)

    async def set_relative_time_to_stop(self, hour: int) -> dict | None:
        return await self.set_relative_hour_to_stop(hour)


@dataclass
class WashtowerDevice(ConnectBaseDevice):
    PROFILE_TYPE = WashTowerProfile

    def __post_init__(self, profile):
        super().__post_init__(profile)

        self._sub_devices: dict[str, WasherDeviceSingle | DryerDeviceSingle] = {}
        self.dryer = DryerDeviceSingle(
            thinq_api=self.thinq_api,
            device_id=self.device_id,
            device_type=self.device_type,
            model_name=self.model_name,
            alias=self.alias,
            reportable=self.reportable,
            profile=profile.get("dryer"),
        )
        self.washer = WasherDeviceSingle(
            thinq_api=self.thinq_api,
            device_id=self.device_id,
            device_type=self.device_type,
            model_name=self.model_name,
            alias=self.alias,
            reportable=self.reportable,
            profiles=self.profiles.get_sub_profile("washer"),
            location_name="washer",
        )
        self._sub_devices["dryer"] = self.dryer
        self._sub_devices["washer"] = self.washer

    @property
    def profiles(self) -> WashTowerProfile:
        return self._profiles

    @profiles.setter
    def profiles(self, profiles: WashTowerProfile):
        self._profiles = profiles

    def set_status(self, status: dict) -> None:
        super().set_status(status)
        for device_type, sub_device in self._sub_devices.items():
            sub_device.set_status(status.get(device_type))

    def update_status(self, status: dict) -> None:
        super().update_status(status)
        for device_type, sub_device in self._sub_devices.items():
            sub_device.update_status(status.get(device_type))

    def get_sub_device(self, location_name: Location) -> DryerDeviceSingle | WasherDeviceSingle:
        return super().get_sub_device(location_name)
