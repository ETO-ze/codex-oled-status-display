from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass


HTTP_TIMEOUT = 12


def fetch_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "HoloCubic-Location/1.0"})
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


@dataclass
class Location:
    city: str
    latitude: float
    longitude: float
    timezone: str
    utc_offset_seconds: int = 0
    detail: str = ""


class IpWhoIsProvider:
    """Replaceable coarse-location provider."""

    def locate(self) -> Location:
        data = fetch_json("https://ipwho.is/?lang=zh")
        if not data.get("success"):
            raise RuntimeError(data.get("message", "IP 定位失败"))
        timezone = data.get("timezone") or {}
        return Location(
            city=data.get("city") or "当前位置",
            latitude=float(data["latitude"]),
            longitude=float(data["longitude"]),
            timezone=timezone.get("id") or "Etc/UTC",
            utc_offset_seconds=int(timezone.get("offset") or 0),
            detail=f"{data.get('region', '')} {data.get('country', '')}".strip(),
        )


class OpenMeteoProvider:
    """Replaceable city-search and weather provider."""

    def search_city(self, city: str) -> Location:
        url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
            {"name": city, "count": 1, "language": "zh", "format": "json"}
        )
        results = fetch_json(url).get("results") or []
        if not results:
            raise RuntimeError("没有找到该城市，请换一个名称")
        item = results[0]
        return Location(
            city=item["name"],
            latitude=float(item["latitude"]),
            longitude=float(item["longitude"]),
            timezone=item.get("timezone") or "Etc/UTC",
            detail=f"{item.get('admin1', '')} {item.get('country', '')}".strip(),
        )

    def forecast(self, latitude: float, longitude: float) -> dict:
        query = urllib.parse.urlencode(
            {
                "latitude": latitude,
                "longitude": longitude,
                "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
                "daily": "temperature_2m_max,temperature_2m_min",
                "timezone": "auto",
                "forecast_days": 4,
            }
        )
        return fetch_json("https://api.open-meteo.com/v1/forecast?" + query)


def weather_name(code: int) -> str:
    if code == 0:
        return "晴"
    if code <= 2:
        return "多云"
    if code == 3:
        return "阴"
    if code in (45, 48):
        return "雾"
    if 51 <= code <= 67:
        return "雨"
    if 71 <= code <= 77:
        return "雪"
    if 80 <= code <= 82:
        return "阵雨"
    if 85 <= code <= 86:
        return "阵雪"
    if code >= 95:
        return "雷雨"
    return "未知"
