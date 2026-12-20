"""weight_gurus constants."""

from __future__ import annotations

from datetime import timedelta
from logging import Logger, getLogger

DATA_COORDINATOR_UPDATE_INTERVAL: timedelta = timedelta(minutes=5)
# Failed polls in a row that keep the last data before sensors go unavailable.
TOLERATED_UPDATE_FAILURES: int = 3
DOMAIN: str = "weight_gurus"
NAME: str = "Weight Gurus"
VERSION: str = "2.2.3"
LOGGER: Logger = getLogger(__package__)

# Platforms
SENSOR: str = "sensor"
PLATFORMS: list[str] = [SENSOR]

# API
API_LOGIN_URL: str = "https://api.weightgurus.com/v3/account/login"
API_OPERATIONS_URL: str = "https://api.weightgurus.com/v3/operation/"

# Attributes
ATTR_ACTIVITY_LEVEL: str = "activityLevel"
ATTR_BMI: str = "bmi"
ATTR_BODY_FAT: str = "bodyFat"
ATTR_ENTRY_TIMESTAMP: str = "entryTimestamp"
ATTR_FIRST_NAME: str = "firstName"
ATTR_HEIGHT: str = "height"
ATTR_LAST_NAME: str = "lastName"
ATTR_MUSCLE_MASS: str = "muscleMass"
ATTR_WATER: str = "water"
ATTR_WEIGHT: str = "weight"
ATTR_KEYS: list[str] = [ATTR_BMI, ATTR_BODY_FAT, ATTR_MUSCLE_MASS, ATTR_WATER, ATTR_WEIGHT]
