from __future__ import annotations

"""
    * SPDX-FileCopyrightText: Copyright 2024 LG Electronics Inc.
    * SPDX-License-Identifier: Apache-2.0
"""
from dataclasses import dataclass
from typing import Any

from .connect_device import ConnectDeviceProfile, ConnectMainDevice, ConnectSubDevice, ConnectSubDeviceProfile
from .const import Location, Property, Resource

CABINET_RESOURCE_KEYS: dict[str, list[str]] = {
    "runState": ["currentState"],
    "course": ["courseName", "stopCourse"],
    "timer": [
        "remainHour",
        "remainMinute",
        "totalHour",
        "totalMinute",
        "relativeHourToStop",
        "relativeMinuteToStop",
    ],
}


class ShoeCareSubProfile(ConnectSubDeviceProfile):
    def __init__(self, profile: dict[str, Any], location_name: Location):
        super().__init__(
            profile=profile,
            location_name=location_name,
            resource_map={
                "runState": Resource.RUN_STATE,
                "course": Resource.COURSE,
                "timer": Resource.TIMER,
            },
            profile_map={
                "runState": {"currentState": Property.CURRENT_STATE},
                "course": {
                    "courseName": Property.COURSE_NAME,
                    "stopCourse": Property.STOP_COURSE,
                },
                "timer": {
                    "remainHour": Property.REMAIN_HOUR,
                    "remainMinute": Property.REMAIN_MINUTE,
                    "totalHour": Property.TOTAL_HOUR,
                    "totalMinute": Property.TOTAL_MINUTE,
                    "relativeHourToStop": Property.RELATIVE_HOUR_TO_STOP,
                    "relativeMinuteToStop": Property.RELATIVE_MINUTE_TO_STOP,
                },
            },
        )

    def generate_properties(self, property: dict[str, Any]) -> None:
        """Get properties."""
        for location_property in property.get("cabinet", []):
            if location_property.get("locationName") != self._location_name:
                continue
            refine_location_property = {
                "course": {
                    "courseName": location_property.get("courseName"),
                    "stopCourse": location_property.get("stopCourse"),
                },
                "runState": {"currentState": location_property.get("currentState")},
                "timer": {
                    "remainHour": location_property.get("remainHour"),
                    "remainMinute": location_property.get("remainMinute"),
                    "totalHour": location_property.get("totalHour"),
                    "totalMinute": location_property.get("totalMinute"),
                    "relativeHourToStop": location_property.get("relativeHourToStop"),
                    "relativeMinuteToStop": location_property.get("relativeMinuteToStop"),
                },
            }
            super().generate_properties(refine_location_property)


class ShoeCareProfile(ConnectDeviceProfile):
    def __init__(self, profile: dict[str, Any]):
        super().__init__(
            profile=profile,
            resource_map={
                "runState": Resource.RUN_STATE,
                "operation": Resource.OPERATION,
                "dualCareEnable": Resource.DUAL_CARE_ENABLE,
                "reservation": Resource.RESERVATION,
                "mode": Resource.MODE,
            },
            profile_map={
                "runState": {"currentState": Property.CURRENT_STATE},
                "operation": {"operationMode": Property.OPERATION_MODE},
                "dualCareEnable": {"dualCareEnabled": Property.DUAL_CARE_ENABLED},
                "reservation": {
                    "relativeHourToStop": Property.RELATIVE_HOUR_TO_STOP,
                    "reserveEnabled": Property.RESERVE_ENABLED,
                },
                "mode": {"keepingMode": Property.KEEPING_MODE},
            },
            location_map={
                "TOP": Location.TOP,
                "BOTTOM": Location.BOTTOM,
            },
        )

        for profile_property in profile.get("property", {}).get("cabinet", []):
            location_name = profile_property.get("locationName")
            if location_name in self._LOCATION_MAP.keys():
                attr_key = self._LOCATION_MAP[location_name]
                _sub_profile = ShoeCareSubProfile(profile, location_name)
                self._set_sub_profile(attr_key, _sub_profile)
                self._set_location_properties(attr_key, _sub_profile.properties)


@dataclass
class ShoeCareSubDevice(ConnectSubDevice):
    """ShoeCare Device Sub."""

    is_single_resource: bool = True

    @property
    def profiles(self) -> ShoeCareSubProfile:
        return self._profiles

    @profiles.setter
    def profiles(self, profiles: ShoeCareSubProfile):
        self._profiles = profiles

    def _set_status(self, status: list | dict, is_updated: bool = False) -> None:
        """Set status."""
        cabinets = []
        for cabinet_status in status.get(Resource.CABINET, []):
            cabinets.append(self._refine_cabinet_status(cabinet_status))

        super()._set_status(status=cabinets, is_updated=is_updated)

    def _refine_cabinet_status(self, cabinet_status: dict) -> dict[str, Any]:
        """Refine cabinet status.

        Only keys included in the cabinet status are refined,
        so that a partial update(event) does not overwrite other properties with None.
        """
        refined_status: dict[str, Any] = {"locationName": cabinet_status.get("locationName")}
        for resource, keys in CABINET_RESOURCE_KEYS.items():
            if resource_status := {key: cabinet_status[key] for key in keys if key in cabinet_status}:
                refined_status[resource] = resource_status
        return refined_status

    def _get_command_payload(self) -> dict[str, dict[str, int | str]]:
        return {
            "cabinet": {
                "locationName": self.location_name,
            }
        }

    async def _do_custom_attribute_command(self, payload: dict) -> dict | None:
        full_payload = self._get_command_payload()
        full_payload["cabinet"].update(payload.get(Resource.COURSE, {}))
        return await self._do_attribute_command(full_payload)

    async def set_course_name(self, course_name: str) -> dict | None:
        payload = self.profiles.get_enum_attribute_payload(Property.COURSE_NAME, course_name)
        return await self._do_custom_attribute_command(payload)

    async def set_stop_course(self, enable: bool) -> dict | None:
        payload = self.profiles.get_attribute_payload(Property.STOP_COURSE, enable)
        return await self._do_custom_attribute_command(payload)


@dataclass
class ShoeCareDevice(ConnectMainDevice):
    """ShoeCare Device."""

    PROFILE_TYPE = ShoeCareProfile
    SUB_DEVICE_TYPE: type = ShoeCareSubDevice

    @property
    def profiles(self) -> ShoeCareProfile:
        return self._profiles

    @profiles.setter
    def profiles(self, profiles: ShoeCareProfile):
        self._profiles = profiles

    def get_sub_device(self, location_name: Location) -> ShoeCareSubDevice:
        return super().get_sub_device(location_name)

    async def set_operation_mode(self, operation_mode: str) -> dict | None:
        return await self.do_enum_attribute_command(Property.OPERATION_MODE, operation_mode)

    async def set_dual_care_enabled(self, enable: bool) -> dict | None:
        return await self.do_attribute_command(Property.DUAL_CARE_ENABLED, enable)

    async def set_keeping_mode(self, enable: bool) -> dict | None:
        return await self.do_attribute_command(Property.KEEPING_MODE, enable)

    async def set_relative_hour_to_stop(self, hour: int) -> dict | None:
        return await self.do_attribute_command(Property.RELATIVE_HOUR_TO_STOP, hour)

    async def set_course_name(self, location_name: Location, value: str) -> dict | None:
        if sub_device := self._sub_devices.get(location_name):
            return await sub_device.set_course_name(value)
        else:
            raise ValueError(f"Invalid location : {location_name}")

    async def set_stop_course(self, location_name: Location, enable: bool) -> dict | None:
        if sub_device := self._sub_devices.get(location_name):
            return await sub_device.set_stop_course(enable)
        else:
            raise ValueError(f"Invalid location : {location_name}")
