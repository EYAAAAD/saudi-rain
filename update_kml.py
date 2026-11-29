import json
import urllib.parse
import urllib.request
from datetime import datetime
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Riyadh")
OUT = "saudi_rain_live.kml"

CITIES = [
    ("الرياض", 24.7136, 46.6753),
    ("جدة", 21.4858, 39.1925),
    ("مكة المكرمة", 21.3891, 39.8579),
    ("المدينة المنورة", 24.4672, 39.6024),
    ("الدمام", 26.4207, 50.0888),
    ("الأحساء (الهفوف)", 25.3648, 49.5875),
    ("بريدة", 26.3260, 43.9750),
    ("حائل", 27.5114, 41.7208),
    ("تبوك", 28.3838, 36.5662),
    ("سكاكا", 29.9697, 40.2064),
    ("عرعر", 30.9753, 41.0381),
    ("الطائف", 21.2703, 40.4158),
    ("الباحة", 20.0129, 41.4677),
    ("أبها", 18.2164, 42.5053),
    ("جازان", 16.8892, 42.5511),
    ("نجران", 17.4917, 44.1277),
    ("ينبع", 24.0895, 38.0618),
]

LEVELS = [
    (10, "heavy", "غزير", "⚠️ أمطار غزيرة محتملة، خطر سيول"),
    (5, "moderate", "متوسط", "أمطار متوسطة محتملة"),
    (1, "light", "خفيف", "أمطار خفيفة محتملة"),
]
NONE_TEXT = "لا مطر متوقع خلال 24 ساعة"

STYLE_COLORS = {
    "heavy": "ff0000ff",
    "moderate": "ff0099ff",
    "light": "ff00e0ff",
    "none": "ff50b000",
}

OVERLAY_URL = (
    "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS"
    "&REQUEST=GetMap&VERSION=1.1.1&LAYERS=IMERG_Precipitation_Rate"
    "&SRS=EPSG:4326&BBOX=34,12,60,33&WIDTH=1040&HEIGHT=840"
    "&FORMAT=image/png&TRANSPARENT=TRUE&STYLES="
)


def fetch():
    params = {
        "latitude": ",".join(str(c[1]) for c in CITIES),
        "longitude": ",".join(str(c[2]) for c in CITIES),
        "hourly": "precipitation",
        "forecast_days": "3",
        "timezone": "Asia/Riyadh",
    }
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=60) as r:
        data = json.load(r)
    return data if isinstance(data, list) else [data]


def classify(max_rate):
    for threshold, key, label, text in LEVELS:
        if max_rate >= threshold:
            return key, label, text
    return "none", "لا مطر", NONE_TEXT


def build_placemark(city, result, now_local):
    name, lat, lon = city
    times = result["hourly"]["time"]
    vals = result["hourly"]["precipitation"]
    now_key = now_local.strftime("%Y-%m-%