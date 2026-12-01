"""Which clock Groot uses: the time zone of the student's university.

Groot keeps every due date as a plain local date and time, like
"2027-03-12 17:00", and compares it with the clock where the university is.
So the time zone decides what "today", "due soon" and "overdue" mean, and
where each deadline lands when it is exported to Google Calendar.

A university sets its due times on its own clock: 5 PM at UTS is 5 PM in
Sydney, even for a UTS student who is in Singapore for the holidays. So once
a student chooses their university and session, Groot uses that
university's time zone (see tools.place). For "My university is not
listed", the student picks the city their university is in from CITIES.

Before a university is chosen, Groot uses default_place():

    GROOT_TIME_ZONE, a time zone name like "Australia/Perth". The website
    sets it to the device's own time zone.

    Otherwise GROOT_COUNTRY in deadline_agent/.env, which the setup script
    asks for, like this:

        GROOT_COUNTRY=SG

    And Sydney time when neither is set. A country or time zone Groot does
    not know is ignored with a warning, so a typo never stops Groot from
    starting.
"""

import logging
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import dotenv_values

logger = logging.getLogger(__name__)

# The countries the setup script offers. "city" is the place named in messages like "around 7:00 PM
# Sydney time". Singapore has one time zone and no daylight saving. Australia has several time
# zones, and Sydney's is the one its built-in universities use.
# "clock" is how pages name the time every date is shown in. Sydney's offset changes with daylight
# saving (GMT+10 in winter, GMT+11 in summer), so it is named by the city alone.
COUNTRIES = {
    "AU": {"name": "Australia", "time_zone": "Australia/Sydney", "city": "Sydney", "clock": "Sydney time"},
    "SG": {"name": "Singapore", "time_zone": "Asia/Singapore", "city": "Singapore", "clock": "Singapore time (GMT+8)"},
}
DEFAULT_COUNTRY = "AU"

# The settings' names in deadline_agent/.env (or the environment)
SETTING = "GROOT_COUNTRY"
TIME_ZONE_SETTING = "GROOT_TIME_ZONE"

# The same file the keys live in
ENV_FILE = Path(__file__).resolve().parent / ".env"

# The cities a student can choose for a university Groot has no calendar for, as
# (time zone, city, country), grouped by country in the order the picker lists them.
# Each is a well-known city in its time zone: a student picks their university's city, or
# another one on the same clock (Canberra is on Sydney's, Hanoi on Ho Chi Minh City's).
CITIES = [
    ("Australia/Sydney", "Sydney", "Australia"),
    ("Australia/Melbourne", "Melbourne", "Australia"),
    ("Australia/Brisbane", "Brisbane", "Australia"),
    ("Australia/Adelaide", "Adelaide", "Australia"),
    ("Australia/Perth", "Perth", "Australia"),
    ("Australia/Hobart", "Hobart", "Australia"),
    ("Australia/Darwin", "Darwin", "Australia"),
    ("Pacific/Auckland", "Auckland", "New Zealand"),
    ("Asia/Singapore", "Singapore", "Singapore"),
    ("Asia/Kuala_Lumpur", "Kuala Lumpur", "Malaysia"),
    ("Asia/Jakarta", "Jakarta", "Indonesia"),
    ("Asia/Bangkok", "Bangkok", "Thailand"),
    ("Asia/Ho_Chi_Minh", "Ho Chi Minh City", "Vietnam"),
    ("Asia/Manila", "Manila", "Philippines"),
    ("Asia/Hong_Kong", "Hong Kong", "Hong Kong"),
    ("Asia/Shanghai", "Beijing", "China"),
    ("Asia/Taipei", "Taipei", "Taiwan"),
    ("Asia/Seoul", "Seoul", "South Korea"),
    ("Asia/Tokyo", "Tokyo", "Japan"),
    ("Asia/Kolkata", "New Delhi", "India"),
    ("Asia/Kathmandu", "Kathmandu", "Nepal"),
    ("Asia/Dhaka", "Dhaka", "Bangladesh"),
    ("Asia/Karachi", "Karachi", "Pakistan"),
    ("Asia/Colombo", "Colombo", "Sri Lanka"),
    ("Asia/Dubai", "Dubai", "United Arab Emirates"),
    ("Europe/London", "London", "United Kingdom"),
    ("Europe/Dublin", "Dublin", "Ireland"),
    ("Europe/Paris", "Paris", "France"),
    ("Europe/Berlin", "Berlin", "Germany"),
    ("Africa/Johannesburg", "Johannesburg", "South Africa"),
    ("Africa/Lagos", "Lagos", "Nigeria"),
    ("Africa/Nairobi", "Nairobi", "Kenya"),
    ("America/Toronto", "Toronto", "Canada"),
    ("America/Vancouver", "Vancouver", "Canada"),
    ("America/New_York", "New York", "United States"),
    ("America/Chicago", "Chicago", "United States"),
    ("America/Denver", "Denver", "United States"),
    ("America/Los_Angeles", "Los Angeles", "United States"),
    ("America/Mexico_City", "Mexico City", "Mexico"),
    ("America/Sao_Paulo", "São Paulo", "Brazil"),
]

# Names Python accepts that are not a real place's clock
NOT_A_PLACE = {"localtime", "posixrules", "Factory"}


def _setting(name: str) -> str:
    """One setting: from the environment if it is set there, otherwise from deadline_agent/.env.

    Only this one setting is read from the file: nothing else in it, like the
    API key, is loaded.
    """
    value = os.environ.get(name)
    if value is None:
        value = dotenv_values(ENV_FILE).get(name) or ""
    return value.strip()


def chosen_country() -> str:
    """The country code from GROOT_COUNTRY, like "SG", or "AU" if it is not set or not one Groot knows.

    A value already set in the environment wins over the file. Upper or lower
    case does not matter.
    """
    value = _setting(SETTING)
    if not value:
        return DEFAULT_COUNTRY
    if value.upper() in COUNTRIES:
        return value.upper()
    logger.warning(
        "%s is set to %r, which is not a country Groot knows (%s), so Groot is using %s.",
        SETTING, value, ", ".join(COUNTRIES), COUNTRIES[DEFAULT_COUNTRY]["name"],
    )  # fmt: skip
    return DEFAULT_COUNTRY


def country() -> dict:
    """The chosen country's details: its "name", "time_zone", "city" and "clock"."""
    return COUNTRIES[chosen_country()]


def is_time_zone(name) -> bool:
    """True for a time zone name Python knows, like "Australia/Perth" or "UTC"."""
    if not isinstance(name, str) or not name or name != name.strip() or name in NOT_A_PLACE:
        return False
    try:
        ZoneInfo(name)
    except (ValueError, KeyError, OSError):  # ZoneInfoNotFoundError is a KeyError
        return False
    return True


def _offsets(time_zone: str) -> tuple[timedelta, timedelta]:
    """The zone's smaller and larger offset from GMT this year, which differ only where clocks change for daylight saving."""
    zone = ZoneInfo(time_zone)
    year = datetime.now().year
    january = datetime(year, 1, 15, 12, tzinfo=zone).utcoffset()
    july = datetime(year, 7, 15, 12, tzinfo=zone).utcoffset()
    return min(january, july), max(january, july)


def gmt(offset: timedelta) -> str:
    """An offset from GMT in words: "GMT+8", "GMT+5:30", "GMT-5" or "GMT+0"."""
    minutes = round(offset.total_seconds() / 60)
    hours, rest = divmod(abs(minutes), 60)
    return f"GMT{'-' if minutes < 0 else '+'}{hours}" + (f":{rest:02d}" if rest else "")


def gmt_range(time_zone: str) -> str:
    """The zone's offsets from GMT: "GMT+8", or "GMT+10/+11" where clocks change for daylight saving."""
    smaller, larger = _offsets(time_zone)
    if smaller == larger:
        return gmt(smaller)
    return f"{gmt(smaller)}/{gmt(larger)[3:]}"


def place_for(time_zone: str) -> dict:
    """The details of a time zone, in the same shape as COUNTRIES: "name", "time_zone", "city" and "clock".

    "name" is the country, or "" when Groot does not know it. A zone with no
    daylight saving gets its offset in its clock, like "Singapore time (GMT+8)",
    and one with daylight saving is named by its city alone, like "Sydney time".
    """
    for details in COUNTRIES.values():
        if details["time_zone"] == time_zone:
            return dict(details)
    for zone, city, country_name in CITIES:
        if zone == time_zone:
            break
    else:
        city, country_name = time_zone.rsplit("/", 1)[-1].replace("_", " "), ""
    smaller, larger = _offsets(time_zone)
    clock = f"{city} time" if smaller != larger else f"{city} time ({gmt(smaller)})"
    return {"name": country_name, "time_zone": time_zone, "city": city, "clock": clock}


def clock_now(place: dict, moment: datetime) -> str:
    """The place's clock with its offset at that local moment, like "Sydney time (GMT+11 right now)".

    A zone with no daylight saving already has its offset in its clock, like "Singapore time (GMT+8)".
    """
    smaller, larger = _offsets(place["time_zone"])
    if smaller == larger:
        return place["clock"]
    offset = moment.replace(tzinfo=ZoneInfo(place["time_zone"])).utcoffset()
    return f"{place['city']} time ({gmt(offset)} right now)"


def default_place() -> dict:
    """Where Groot's clock is before a university is chosen: GROOT_TIME_ZONE, then GROOT_COUNTRY, then Sydney."""
    zone = _setting(TIME_ZONE_SETTING)
    if zone:
        if is_time_zone(zone):
            return place_for(zone)
        logger.warning(
            "%s is set to %r, which is not a time zone Groot knows, so Groot is using %s.",
            TIME_ZONE_SETTING, zone, country()["clock"],
        )  # fmt: skip
    return country()
