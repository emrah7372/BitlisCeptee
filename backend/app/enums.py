from enum import Enum


class UserRole(str, Enum):
    admin = "admin"
    user = "user"


class LineType(str, Enum):
    city = "city"
    inter_district = "inter_district"


class Direction(str, Enum):
    forward = "forward"
    backward = "backward"


class DayType(str, Enum):
    weekday = "weekday"
    saturday = "saturday"
    sunday = "sunday"
    all = "all"


class TripStatus(str, Enum):
    active = "active"
    completed = "completed"
    cancelled = "cancelled"


class AnnouncementType(str, Enum):
    general = "general"
    disruption = "disruption"
    info = "info"


class Platform(str, Enum):
    ios = "ios"
    android = "android"
    # Flutter Web targets register as "web" so the admin device list can
    # show browser sessions alongside native installs. Real push delivery
    # to the web uses VAPID keys once Firebase is wired; until then the
    # token acts as a synthetic session identifier.
    web = "web"
