"""Offline place lookup: name -> coordinates + IANA timezone (GeoNames cities >= 1000 people)."""

from __future__ import annotations

import functools
import unicodedata
from dataclasses import dataclass

import geonamescache


@dataclass
class Place:
    name: str
    country: str
    country_code: str
    latitude: float
    longitude: float
    timezone: str
    population: int


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.casefold().strip())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s.replace("ё", "е").replace("-", " ")


@functools.lru_cache(maxsize=1)
def _index() -> tuple[dict[str, list[dict]], dict[str, str], dict[str, str]]:
    gc = geonamescache.GeonamesCache(min_city_population=1000)
    by_name: dict[str, list[dict]] = {}
    for city in gc.get_cities().values():
        names = {city["name"], *city.get("alternatenames", [])}
        for n in names:
            if n:
                by_name.setdefault(_norm(n), []).append(city)
    countries = gc.get_countries()
    code_by_country = {}
    country_name = {}
    for code, c in countries.items():
        country_name[code] = c["name"]
        for key in (c["name"], code, c.get("iso3", "")):
            if key:
                code_by_country[_norm(key)] = code
    # A few common Russian country names (GeoNames country data is English only).
    for ru, code in {
        "грузия": "GE", "россия": "RU", "украина": "UA", "беларусь": "BY", "казахстан": "KZ",
        "армения": "AM", "азербайджан": "AZ", "сша": "US", "германия": "DE", "израиль": "IL",
        "турция": "TR", "латвия": "LV", "литва": "LT", "эстония": "EE", "молдова": "MD",
        "узбекистан": "UZ", "кыргызстан": "KG", "киргизия": "KG", "таджикистан": "TJ",
        "франция": "FR", "италия": "IT", "испания": "ES", "великобритания": "GB", "англия": "GB",
        "польша": "PL", "чехия": "CZ", "сербия": "RS", "черногория": "ME", "кипр": "CY",
        "таиланд": "TH", "индонезия": "ID", "оаэ": "AE", "канада": "CA", "португалия": "PT",
        "usa": "US", "uk": "GB", "england": "GB",
    }.items():
        code_by_country[_norm(ru)] = code
    return by_name, code_by_country, country_name


def find_places(query: str, limit: int = 5) -> list[Place]:
    """Find cities matching 'City' or 'City, Country'. Most populous first."""
    by_name, code_by_country, country_name = _index()
    parts = [p.strip() for p in query.split(",") if p.strip()]
    if not parts:
        return []
    city_q = _norm(parts[0])
    country_code = None
    if len(parts) > 1:
        country_code = code_by_country.get(_norm(parts[-1]))
    candidates = by_name.get(city_q, [])
    if country_code:
        filtered = [c for c in candidates if c["countrycode"] == country_code]
        candidates = filtered or candidates
    seen = set()
    result = []
    for c in sorted(candidates, key=lambda c: -c["population"]):
        if c["geonameid"] in seen:
            continue
        seen.add(c["geonameid"])
        result.append(Place(
            name=c["name"],
            country=country_name.get(c["countrycode"], c["countrycode"]),
            country_code=c["countrycode"],
            latitude=c["latitude"],
            longitude=c["longitude"],
            timezone=c["timezone"],
            population=c["population"],
        ))
        if len(result) >= limit:
            break
    return result


def timezone_at(lat: float, lon: float) -> str | None:
    from timezonefinder import TimezoneFinder

    return TimezoneFinder().timezone_at(lat=lat, lng=lon)
