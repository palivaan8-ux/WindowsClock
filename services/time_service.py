"""Time-zone helpers and the offline city database for World Clock."""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class City:
    id: str
    name: str
    admin: str
    country: str
    tz: str
    lat: float
    lon: float
    aliases: str = ""

    @property
    def display_name(self) -> str:
        if self.country and self.name == self.country:
            return self.name
        parts = [self.name]
        if self.admin:
            parts.append(self.admin)
        if self.country:
            parts.append(self.country)
        return ", ".join(parts)

    @property
    def search_text(self) -> str:
        return _norm(f"{self.name} {self.admin} {self.country} {self.aliases} {self.tz}")


def _norm(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(stripped.casefold().replace("_", " ").replace("-", " ").split())


def _c(cid: str, name: str, admin: str, country: str, tz: str, lat: float, lon: float, aliases: str = "") -> City:
    return City(cid, name, admin, country, tz, lat, lon, aliases)


_US = "United States US USA America"
_UK = "United Kingdom UK Britain Great Britain England"
_CA = "Canada"
_IN = "India Bharat"
_CN = "China PRC"
_AE = "United Arab Emirates UAE"

CITIES: tuple[City, ...] = (
    # ---------------------------------------------------------- North America
    _c("redmond", "Redmond", "WA", "USA", "America/Los_Angeles", 47.6740, -122.1215, _US + " Seattle Washington Pacific"),
    _c("seattle", "Seattle", "WA", "USA", "America/Los_Angeles", 47.6062, -122.3321, _US),
    _c("new_york", "New York", "NY", "USA", "America/New_York", 40.7128, -74.0060, _US + " NYC Manhattan"),
    _c("los_angeles", "Los Angeles", "CA", "USA", "America/Los_Angeles", 34.0522, -118.2437, _US + " LA"),
    _c("san_francisco", "San Francisco", "CA", "USA", "America/Los_Angeles", 37.7749, -122.4194, _US + " SF"),
    _c("chicago", "Chicago", "IL", "USA", "America/Chicago", 41.8781, -87.6298, _US),
    _c("denver", "Denver", "CO", "USA", "America/Denver", 39.7392, -104.9903, _US),
    _c("phoenix", "Phoenix", "AZ", "USA", "America/Phoenix", 33.4484, -112.0740, _US),
    _c("boston", "Boston", "MA", "USA", "America/New_York", 42.3601, -71.0589, _US),
    _c("washington", "Washington", "DC", "USA", "America/New_York", 38.9072, -77.0369, _US + " Washington DC"),
    _c("miami", "Miami", "FL", "USA", "America/New_York", 25.7617, -80.1918, _US),
    _c("atlanta", "Atlanta", "GA", "USA", "America/New_York", 33.7490, -84.3880, _US),
    _c("dallas", "Dallas", "TX", "USA", "America/Chicago", 32.7767, -96.7970, _US),
    _c("houston", "Houston", "TX", "USA", "America/Chicago", 29.7604, -95.3698, _US),
    _c("detroit", "Detroit", "MI", "USA", "America/Detroit", 42.3314, -83.0458, _US),
    _c("las_vegas", "Las Vegas", "NV", "USA", "America/Los_Angeles", 36.1699, -115.1398, _US),
    _c("salt_lake_city", "Salt Lake City", "UT", "USA", "America/Denver", 40.7608, -111.8910, _US),
    _c("anchorage", "Anchorage", "AK", "USA", "America/Anchorage", 61.2181, -149.9003, _US + " Alaska"),
    _c("honolulu", "Honolulu", "HI", "USA", "Pacific/Honolulu", 21.3069, -157.8583, _US + " Hawaii"),
    _c("toronto", "Toronto", "ON", "Canada", "America/Toronto", 43.6532, -79.3832, _CA),
    _c("vancouver", "Vancouver", "BC", "Canada", "America/Vancouver", 49.2827, -123.1207, _CA),
    _c("montreal", "Montreal", "QC", "Canada", "America/Toronto", 45.5019, -73.5674, _CA),
    _c("calgary", "Calgary", "AB", "Canada", "America/Edmonton", 51.0447, -114.0719, _CA),
    _c("winnipeg", "Winnipeg", "MB", "Canada", "America/Winnipeg", 49.8951, -97.1384, _CA),
    _c("st_johns", "St. John's", "NL", "Canada", "America/St_Johns", 47.5615, -52.7126, _CA + " Newfoundland"),
    _c("mexico_city", "Mexico City", "", "Mexico", "America/Mexico_City", 19.4326, -99.1332, "CDMX"),
    _c("tijuana", "Tijuana", "BC", "Mexico", "America/Tijuana", 32.5149, -117.0382),
    _c("havana", "Havana", "", "Cuba", "America/Havana", 23.1136, -82.3666),
    _c("guatemala_city", "Guatemala City", "", "Guatemala", "America/Guatemala", 14.6349, -90.5069),
    _c("san_jose_cr", "San Jose", "", "Costa Rica", "America/Costa_Rica", 9.9281, -84.0907),
    _c("panama_city", "Panama City", "", "Panama", "America/Panama", 8.9824, -79.5199),
    _c("kingston", "Kingston", "", "Jamaica", "America/Jamaica", 17.9712, -76.7928),
    _c("santo_domingo", "Santo Domingo", "", "Dominican Republic", "America/Santo_Domingo", 18.4861, -69.9312),
    _c("san_juan", "San Juan", "PR", "Puerto Rico", "America/Puerto_Rico", 18.4655, -66.1057),
    # ---------------------------------------------------------- South America
    _c("bogota", "Bogota", "", "Colombia", "America/Bogota", 4.7110, -74.0721),
    _c("caracas", "Caracas", "", "Venezuela", "America/Caracas", 10.4806, -66.9036),
    _c("quito", "Quito", "", "Ecuador", "America/Guayaquil", -0.1807, -78.4678),
    _c("lima", "Lima", "", "Peru", "America/Lima", -12.0464, -77.0428),
    _c("la_paz", "La Paz", "", "Bolivia", "America/La_Paz", -16.4897, -68.1193),
    _c("santiago", "Santiago", "", "Chile", "America/Santiago", -33.4489, -70.6693),
    _c("buenos_aires", "Buenos Aires", "", "Argentina", "America/Argentina/Buenos_Aires", -34.6037, -58.3816),
    _c("montevideo", "Montevideo", "", "Uruguay", "America/Montevideo", -34.9011, -56.1645),
    _c("asuncion", "Asuncion", "", "Paraguay", "America/Asuncion", -25.2637, -57.5759),
    _c("brasilia", "Brasilia", "DF", "Brazil", "America/Sao_Paulo", -15.7939, -47.8828),
    _c("sao_paulo", "Sao Paulo", "SP", "Brazil", "America/Sao_Paulo", -23.5505, -46.6333),
    _c("rio_de_janeiro", "Rio de Janeiro", "RJ", "Brazil", "America/Sao_Paulo", -22.9068, -43.1729, "Rio"),
    _c("manaus", "Manaus", "AM", "Brazil", "America/Manaus", -3.1190, -60.0217),
    # ---------------------------------------------------------------- Europe
    _c("london", "London", "", "UK", "Europe/London", 51.5074, -0.1278, _UK),
    _c("manchester", "Manchester", "", "UK", "Europe/London", 53.4808, -2.2426, _UK),
    _c("edinburgh", "Edinburgh", "", "UK", "Europe/London", 55.9533, -3.1883, _UK + " Scotland"),
    _c("dublin", "Dublin", "", "Ireland", "Europe/Dublin", 53.3498, -6.2603),
    _c("lisbon", "Lisbon", "", "Portugal", "Europe/Lisbon", 38.7223, -9.1393),
    _c("madrid", "Madrid", "", "Spain", "Europe/Madrid", 40.4168, -3.7038),
    _c("barcelona", "Barcelona", "", "Spain", "Europe/Madrid", 41.3874, 2.1686),
    _c("paris", "Paris", "", "France", "Europe/Paris", 48.8566, 2.3522),
    _c("brussels", "Brussels", "", "Belgium", "Europe/Brussels", 50.8503, 4.3517),
    _c("amsterdam", "Amsterdam", "", "Netherlands", "Europe/Amsterdam", 52.3676, 4.9041, "Holland"),
    _c("berlin", "Berlin", "", "Germany", "Europe/Berlin", 52.5200, 13.4050),
    _c("frankfurt", "Frankfurt", "HE", "Germany", "Europe/Berlin", 50.1109, 8.6821),
    _c("munich", "Munich", "BY", "Germany", "Europe/Berlin", 48.1351, 11.5820),
    _c("zurich", "Zurich", "", "Switzerland", "Europe/Zurich", 47.3769, 8.5417),
    _c("geneva", "Geneva", "", "Switzerland", "Europe/Zurich", 46.2044, 6.1432),
    _c("milan", "Milan", "", "Italy", "Europe/Rome", 45.4642, 9.1900),
    _c("rome", "Rome", "", "Italy", "Europe/Rome", 41.9028, 12.4964),
    _c("vienna", "Vienna", "", "Austria", "Europe/Vienna", 48.2082, 16.3738),
    _c("prague", "Prague", "", "Czechia", "Europe/Prague", 50.0755, 14.4378, "Czech Republic"),
    _c("warsaw", "Warsaw", "", "Poland", "Europe/Warsaw", 52.2297, 21.0122),
    _c("budapest", "Budapest", "", "Hungary", "Europe/Budapest", 47.4979, 19.0402),
    _c("stockholm", "Stockholm", "", "Sweden", "Europe/Stockholm", 59.3293, 18.0686),
    _c("oslo", "Oslo", "", "Norway", "Europe/Oslo", 59.9139, 10.7522),
    _c("copenhagen", "Copenhagen", "", "Denmark", "Europe/Copenhagen", 55.6761, 12.5683),
    _c("helsinki", "Helsinki", "", "Finland", "Europe/Helsinki", 60.1699, 24.9384),
    _c("reykjavik", "Reykjavik", "", "Iceland", "Atlantic/Reykjavik", 64.1466, -21.9426),
    _c("athens", "Athens", "", "Greece", "Europe/Athens", 37.9838, 23.7275),
    _c("bucharest", "Bucharest", "", "Romania", "Europe/Bucharest", 44.4268, 26.1025),
    _c("sofia", "Sofia", "", "Bulgaria", "Europe/Sofia", 42.6977, 23.3219),
    _c("belgrade", "Belgrade", "", "Serbia", "Europe/Belgrade", 44.7866, 20.4489),
    _c("zagreb", "Zagreb", "", "Croatia", "Europe/Zagreb", 45.8150, 15.9819),
    _c("kyiv", "Kyiv", "", "Ukraine", "Europe/Kyiv", 50.4501, 30.5234, "Kiev"),
    _c("minsk", "Minsk", "", "Belarus", "Europe/Minsk", 53.9006, 27.5590),
    _c("moscow", "Moscow", "", "Russia", "Europe/Moscow", 55.7558, 37.6173),
    _c("istanbul", "Istanbul", "", "Turkiye", "Europe/Istanbul", 41.0082, 28.9784, "Turkey"),
    # ----------------------------------------------------- Middle East / Africa
    _c("dubai", "Dubai", "", "UAE", "Asia/Dubai", 25.2048, 55.2708, _AE),
    _c("abu_dhabi", "Abu Dhabi", "", "UAE", "Asia/Dubai", 24.4539, 54.3773, _AE),
    _c("doha", "Doha", "", "Qatar", "Asia/Qatar", 25.2854, 51.5310),
    _c("kuwait_city", "Kuwait City", "", "Kuwait", "Asia/Kuwait", 29.3759, 47.9774),
    _c("riyadh", "Riyadh", "", "Saudi Arabia", "Asia/Riyadh", 24.7136, 46.6753),
    _c("jeddah", "Jeddah", "", "Saudi Arabia", "Asia/Riyadh", 21.4858, 39.1925),
    _c("jerusalem", "Jerusalem", "", "Israel", "Asia/Jerusalem", 31.7683, 35.2137),
    _c("tel_aviv", "Tel Aviv", "", "Israel", "Asia/Jerusalem", 32.0853, 34.7818),
    _c("beirut", "Beirut", "", "Lebanon", "Asia/Beirut", 33.8938, 35.5018),
    _c("amman", "Amman", "", "Jordan", "Asia/Amman", 31.9454, 35.9284),
    _c("baghdad", "Baghdad", "", "Iraq", "Asia/Baghdad", 33.3152, 44.3661),
    _c("tehran", "Tehran", "", "Iran", "Asia/Tehran", 35.6892, 51.3890),
    _c("baku", "Baku", "", "Azerbaijan", "Asia/Baku", 40.4093, 49.8671),
    _c("tbilisi", "Tbilisi", "", "Georgia", "Asia/Tbilisi", 41.7151, 44.8271),
    _c("yerevan", "Yerevan", "", "Armenia", "Asia/Yerevan", 40.1792, 44.4991),
    _c("cairo", "Cairo", "", "Egypt", "Africa/Cairo", 30.0444, 31.2357),
    _c("alexandria", "Alexandria", "", "Egypt", "Africa/Cairo", 31.2001, 29.9187),
    _c("casablanca", "Casablanca", "", "Morocco", "Africa/Casablanca", 33.5731, -7.5898),
    _c("tunis", "Tunis", "", "Tunisia", "Africa/Tunis", 36.8065, 10.1815),
    _c("algiers", "Algiers", "", "Algeria", "Africa/Algiers", 36.7538, 3.0588),
    _c("tripoli", "Tripoli", "", "Libya", "Africa/Tripoli", 32.8872, 13.1913),
    _c("khartoum", "Khartoum", "", "Sudan", "Africa/Khartoum", 15.5007, 32.5599),
    _c("addis_ababa", "Addis Ababa", "", "Ethiopia", "Africa/Addis_Ababa", 9.0300, 38.7400),
    _c("nairobi", "Nairobi", "", "Kenya", "Africa/Nairobi", -1.2921, 36.8219),
    _c("kampala", "Kampala", "", "Uganda", "Africa/Kampala", 0.3476, 32.5825),
    _c("dar_es_salaam", "Dar es Salaam", "", "Tanzania", "Africa/Dar_es_Salaam", -6.7924, 39.2083),
    _c("lagos", "Lagos", "", "Nigeria", "Africa/Lagos", 6.5244, 3.3792),
    _c("abuja", "Abuja", "", "Nigeria", "Africa/Lagos", 9.0765, 7.3986),
    _c("accra", "Accra", "", "Ghana", "Africa/Accra", 5.6037, -0.1870),
    _c("dakar", "Dakar", "", "Senegal", "Africa/Dakar", 14.7167, -17.4677),
    _c("kinshasa", "Kinshasa", "", "DR Congo", "Africa/Kinshasa", -4.4419, 15.2663),
    _c("luanda", "Luanda", "", "Angola", "Africa/Luanda", -8.8390, 13.2894),
    _c("harare", "Harare", "", "Zimbabwe", "Africa/Harare", -17.8252, 31.0335),
    _c("lusaka", "Lusaka", "", "Zambia", "Africa/Lusaka", -15.3875, 28.3228),
    _c("johannesburg", "Johannesburg", "", "South Africa", "Africa/Johannesburg", -26.2041, 28.0473),
    _c("cape_town", "Cape Town", "", "South Africa", "Africa/Johannesburg", -33.9249, 18.4241),
    _c("antananarivo", "Antananarivo", "", "Madagascar", "Indian/Antananarivo", -18.8792, 47.5079),
    # ------------------------------------------------------------------- Asia
    _c("mumbai", "Mumbai", "MH", "India", "Asia/Kolkata", 19.0760, 72.8777, _IN + " Bombay"),
    _c("delhi", "New Delhi", "DL", "India", "Asia/Kolkata", 28.6139, 77.2090, _IN + " Delhi"),
    _c("bengaluru", "Bengaluru", "KA", "India", "Asia/Kolkata", 12.9716, 77.5946, _IN + " Bangalore"),
    _c("hyderabad", "Hyderabad", "TG", "India", "Asia/Kolkata", 17.3850, 78.4867, _IN),
    _c("chennai", "Chennai", "TN", "India", "Asia/Kolkata", 13.0827, 80.2707, _IN + " Madras"),
    _c("kolkata", "Kolkata", "WB", "India", "Asia/Kolkata", 22.5726, 88.3639, _IN + " Calcutta"),
    _c("pune", "Pune", "MH", "India", "Asia/Kolkata", 18.5204, 73.8567, _IN),
    _c("ahmedabad", "Ahmedabad", "GJ", "India", "Asia/Kolkata", 23.0225, 72.5714, _IN),
    _c("jaipur", "Jaipur", "RJ", "India", "Asia/Kolkata", 26.9124, 75.7873, _IN),
    _c("karachi", "Karachi", "", "Pakistan", "Asia/Karachi", 24.8607, 67.0011),
    _c("lahore", "Lahore", "", "Pakistan", "Asia/Karachi", 31.5204, 74.3587),
    _c("islamabad", "Islamabad", "", "Pakistan", "Asia/Karachi", 33.6844, 73.0479),
    _c("dhaka", "Dhaka", "", "Bangladesh", "Asia/Dhaka", 23.8103, 90.4125),
    _c("colombo", "Colombo", "", "Sri Lanka", "Asia/Colombo", 6.9271, 79.8612),
    _c("kathmandu", "Kathmandu", "", "Nepal", "Asia/Kathmandu", 27.7172, 85.3240),
    _c("bangkok", "Bangkok", "", "Thailand", "Asia/Bangkok", 13.7563, 100.5018),
    _c("hanoi", "Hanoi", "", "Vietnam", "Asia/Ho_Chi_Minh", 21.0278, 105.8342),
    _c("ho_chi_minh_city", "Ho Chi Minh City", "", "Vietnam", "Asia/Ho_Chi_Minh", 10.8231, 106.6297, "Saigon"),
    _c("phnom_penh", "Phnom Penh", "", "Cambodia", "Asia/Phnom_Penh", 11.5564, 104.9282),
    _c("kuala_lumpur", "Kuala Lumpur", "", "Malaysia", "Asia/Kuala_Lumpur", 3.1390, 101.6869, "KL"),
    _c("singapore", "Singapore", "", "Singapore", "Asia/Singapore", 1.3521, 103.8198),
    _c("jakarta", "Jakarta", "", "Indonesia", "Asia/Jakarta", -6.2088, 106.8456),
    _c("bali", "Denpasar", "BA", "Indonesia", "Asia/Makassar", -8.6705, 115.2126, "Bali"),
    _c("manila", "Manila", "", "Philippines", "Asia/Manila", 14.5995, 120.9842),
    _c("hong_kong", "Hong Kong", "", "China", "Asia/Hong_Kong", 22.3193, 114.1694, "HK"),
    _c("beijing", "Beijing", "", "China", "Asia/Shanghai", 39.9042, 116.4074, _CN + " Peking"),
    _c("shanghai", "Shanghai", "", "China", "Asia/Shanghai", 31.2304, 121.4737, _CN),
    _c("shenzhen", "Shenzhen", "", "China", "Asia/Shanghai", 22.5431, 114.0579, _CN),
    _c("taipei", "Taipei", "", "Taiwan", "Asia/Taipei", 25.0330, 121.5654),
    _c("tokyo", "Tokyo", "", "Japan", "Asia/Tokyo", 35.6762, 139.6503),
    _c("osaka", "Osaka", "", "Japan", "Asia/Tokyo", 34.6937, 135.5023),
    _c("seoul", "Seoul", "", "South Korea", "Asia/Seoul", 37.5665, 126.9780, "Korea"),
    _c("pyongyang", "Pyongyang", "", "North Korea", "Asia/Pyongyang", 39.0392, 125.7625),
    _c("ulaanbaatar", "Ulaanbaatar", "", "Mongolia", "Asia/Ulaanbaatar", 47.8864, 106.9057),
    _c("almaty", "Almaty", "", "Kazakhstan", "Asia/Almaty", 43.2220, 76.8512),
    _c("astana", "Astana", "", "Kazakhstan", "Asia/Almaty", 51.1605, 71.4704),
    _c("tashkent", "Tashkent", "", "Uzbekistan", "Asia/Tashkent", 41.2995, 69.2401),
    _c("novosibirsk", "Novosibirsk", "", "Russia", "Asia/Novosibirsk", 55.0084, 82.9357),
    _c("yekaterinburg", "Yekaterinburg", "", "Russia", "Asia/Yekaterinburg", 56.8389, 60.6057),
    _c("vladivostok", "Vladivostok", "", "Russia", "Asia/Vladivostok", 43.1155, 131.8855),
    _c("maldives", "Male", "", "Maldives", "Indian/Maldives", 4.1755, 73.5093),
    # ---------------------------------------------------------------- Oceania
    _c("perth", "Perth", "WA", "Australia", "Australia/Perth", -31.9505, 115.8605),
    _c("darwin", "Darwin", "NT", "Australia", "Australia/Darwin", -12.4634, 130.8456),
    _c("adelaide", "Adelaide", "SA", "Australia", "Australia/Adelaide", -34.9285, 138.6007),
    _c("brisbane", "Brisbane", "QLD", "Australia", "Australia/Brisbane", -27.4698, 153.0251),
    _c("sydney", "Sydney", "NSW", "Australia", "Australia/Sydney", -33.8688, 151.2093),
    _c("canberra", "Canberra", "ACT", "Australia", "Australia/Sydney", -35.2809, 149.1300),
    _c("melbourne", "Melbourne", "VIC", "Australia", "Australia/Melbourne", -37.8136, 144.9631),
    _c("hobart", "Hobart", "TAS", "Australia", "Australia/Hobart", -42.8821, 147.3272),
    _c("auckland", "Auckland", "", "New Zealand", "Pacific/Auckland", -36.8485, 174.7633),
    _c("wellington", "Wellington", "", "New Zealand", "Pacific/Auckland", -41.2866, 174.7756),
    _c("christchurch", "Christchurch", "", "New Zealand", "Pacific/Auckland", -43.5321, 172.6362),
    _c("suva", "Suva", "", "Fiji", "Pacific/Fiji", -18.1416, 178.4419),
    _c("noumea", "Noumea", "", "New Caledonia", "Pacific/Noumea", -22.2758, 166.4580),
    _c("papeete", "Papeete", "", "French Polynesia", "Pacific/Tahiti", -17.5516, -149.5585, "Tahiti"),
    _c("port_moresby", "Port Moresby", "", "Papua New Guinea", "Pacific/Port_Moresby", -9.4438, 147.1803),
    _c("hua_hin", "Apia", "", "Samoa", "Pacific/Apia", -13.8507, -171.7514),
    _c("nukualofa", "Nuku'alofa", "", "Tonga", "Pacific/Tongatapu", -21.1393, -175.2049),
)

CITY_BY_ID: dict[str, City] = {c.id: c for c in CITIES}
DEFAULT_CLOCK_IDS: tuple[str, ...] = ("redmond", "new_york", "london", "tokyo")
LOCAL_CLOCK_ID = "local"
LOCAL_CLOCK_LABEL = "Local time"


# --------------------------------------------------------------- time helpers
def get_city(city_id: str) -> City | None:
    return CITY_BY_ID.get(city_id)


def get_zone(tz_name: str) -> ZoneInfo | None:
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):
        return None


def city_datetime(city: City, now_utc: datetime | None = None) -> datetime | None:
    zone = get_zone(city.tz)
    if zone is None:
        return None
    reference = now_utc or datetime.now(timezone.utc)
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=timezone.utc)
    return reference.astimezone(zone)


def local_datetime(now_utc: datetime | None = None) -> datetime:
    if now_utc is not None:
        if now_utc.tzinfo is None:
            now_utc = now_utc.replace(tzinfo=timezone.utc)
        return now_utc.astimezone()
    return datetime.now().astimezone()


def format_time(dt: datetime) -> str:
    hour = dt.hour % 12 or 12
    return f"{hour}:{dt.minute:02d} {('AM' if dt.hour < 12 else 'PM')}"


def time_parts(dt: datetime) -> tuple[str, str, str]:
    """Return (hour without leading zero, minute, AM/PM)."""
    return (str(dt.hour % 12 or 12), f"{dt.minute:02d}", "AM" if dt.hour < 12 else "PM")


def format_date(dt: datetime) -> str:
    return f"{dt.month}/{dt.day}/{dt.year}"


def is_daytime(dt: datetime) -> bool:
    return 6 <= dt.hour < 18


def _offset_minutes(city_dt: datetime, local_dt: datetime) -> int:
    city_off = city_dt.utcoffset() or timedelta(0)
    local_off = local_dt.utcoffset() or timedelta(0)
    return int(round((city_off - local_off).total_seconds() / 60))


def _duration_words(minutes: int) -> str:
    minutes = abs(int(minutes))
    hours, mins = divmod(minutes, 60)
    parts: list[str] = []
    if hours:
        parts.append(f"{hours} hour" + ("" if hours == 1 else "s"))
    if mins or not hours:
        parts.append(f"{mins} minute" + ("" if mins == 1 else "s"))
    return " ".join(parts)


def describe_difference(city_dt: datetime, local_dt: datetime) -> str:
    diff = _offset_minutes(city_dt, local_dt)
    if diff == 0:
        return "same time"
    word = "ahead" if diff > 0 else "behind"
    return f"{_duration_words(diff)} {word}"


def narrow_difference(city_dt: datetime, local_dt: datetime) -> str:
    """Compact signed difference used on the detail cards, e.g. '-13 hours 30 minutes'."""
    diff = _offset_minutes(city_dt, local_dt)
    if diff == 0:
        return "same time"
    sign = "+" if diff > 0 else "-"
    return f"{sign}{_duration_words(diff)}"


def difference_minutes(city_dt: datetime, local_dt: datetime) -> int:
    return _offset_minutes(city_dt, local_dt)


# ------------------------------------------------------------------ searching
def search_cities(query: str, limit: int = 7) -> list[City]:
    """Offline, accent-insensitive prefix/substring search over the bundled city list."""
    q = _norm(query)
    if not q:
        return []
    tokens = q.split()
    scored: list[tuple[int, int, City]] = []
    for idx, city in enumerate(CITIES):
        name = _norm(city.name)
        hay = city.search_text
        if not all(tok in hay for tok in tokens):
            continue
        if name == q:
            rank = 0
        elif name.startswith(q):
            rank = 1
        elif any(w.startswith(q) for w in name.split()):
            rank = 2
        elif q in name:
            rank = 3
        else:
            rank = 4
        scored.append((rank, idx, city))
    scored.sort(key=lambda item: (item[0], item[1]))
    return [c for _, _, c in scored[:limit]]


def find_city_by_exact_name(text: str) -> City | None:
    """Resolve text typed by the user to a city when it is unambiguous."""
    q = _norm(text)
    if not q:
        return None
    for city in CITIES:
        if q in (_norm(city.display_name), _norm(city.name), _norm(f"{city.name}, {city.country}")):
            return city
    matches = search_cities(text, limit=2)
    if len(matches) == 1 and _norm(matches[0].name).startswith(q):
        return matches[0]
    return None


def validate_city_database() -> list[str]:
    """Return a list of problems (empty when every city resolves to a real zone)."""
    problems: list[str] = []
    seen: set[str] = set()
    for city in CITIES:
        if city.id in seen:
            problems.append(f"duplicate id: {city.id}")
        seen.add(city.id)
        if get_zone(city.tz) is None:
            problems.append(f"unknown time zone {city.tz!r} for {city.id}")
    return problems
