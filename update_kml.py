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
    ("الأحساء", 25.3648, 49.5875),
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
    (10, "heavy", "غزير", "أمطار غزيرة محتملة، خطر سيول"),
    (5, "moderate", "متوسط", "أمطار متوسطة محتملة"),
    (1, "light", "خفيف", "أمطار خفيفة محتملة"),
]
NONE_TEXT = "لا مطر متوقع خلال 24 ساعة"

COLORS = {
    "heavy": "ff0000ff",
    "moderate": "ff0099ff",
    "light": "ff00e0ff",
    "none": "ff50b000",
}
TITLES = {
    "heavy": "غزير 10+ ملم/ساعة",
    "moderate": "متوسط 5-9 ملم/ساعة",
    "light": "خفيف 1-4 ملم/ساعة",
    "none": "لا مطر متوقع",
}

OVERLAY = (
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


def classify(rate):
    for threshold, key, label, text in LEVELS:
        if rate >= threshold:
            return key, label, text
    return "none", "لا مطر", NONE_TEXT


def placemark(city, res, now_local):
    name, lat, lon = city
    times = res["hourly"]["time"]
    vals = res["hourly"]["precipitation"]
    hour = now_local.replace(minute=0, second=0, microsecond=0, tzinfo=None)
    now_key = hour.isoformat(timespec="minutes")
    start = next((i for i, t in enumerate(times) if t >= now_key), 0)
    nt = times[start:start + 24]
    nv = [v or 0.0 for v in vals[start:start + 24]]

    top = max(nv) if nv else 0.0
    total = round(sum(nv), 1)
    key, label, text = classify(top)
    peak = nt[nv.index(top)][11:16] if top > 0 else "-"

    rainy = [t[5:10] + " " + t[11:16] + "  <-  " + str(v) + " ملم" for t, v in zip(nt, nv) if v >= 0.1]
    block = "\n".join(rainy) if rainy else "لا ساعات ممطرة خلال 24 ساعة"

    desc = (
        text + "\n"
        "أعلى شدة: " + str(top) + " ملم/ساعة (الذروة " + peak + ")\n"
        "مجموع 24 ساعة: " + str(total) + " ملم\n\n"
        "الساعات الممطرة:\n" + block + "\n\n"
        "المصدر: نموذج توقع آلي (Open-Meteo)، وليس إنذارا رسميا. "
        "للإنذارات الرسمية: تطبيق أنواء. الطوارئ 911 - الدفاع المدني 998."
    )
    xml = (
        "\n      <Placemark>\n"
        "        <name>" + escape(name) + " - " + label + "</name>\n"
        "        <description>" + escape(desc) + "</description>\n"
        "        <styleUrl>#" + key + "</styleUrl>\n"
        "        <Point><coordinates>" + str(lon) + "," + str(lat) + ",0</coordinates></Point>\n"
        "      </Placemark>"
    )
    return key, xml


def main():
    results = fetch()
    now_local = datetime.now(TZ)

    groups = {"heavy": [], "moderate": [], "light": [], "none": []}
    for city, res in zip(CITIES, results):
        key, xml = placemark(city, res, now_local)
        groups[key].append(xml)

    styles = ""
    for k, c in COLORS.items():
        styles += (
            '\n    <Style id="' + k + '"><IconStyle><color>' + c + "</color><scale>1.3</scale>"
            "<Icon><href>http://maps.google.com/mapfiles/kml/shapes/rainy.png</href></Icon>"
            "</IconStyle></Style>"
        )

    body = ""
    for k in ("heavy", "moderate", "light", "none"):
        if groups[k]:
            body += "\n    <Folder>\n      <name>" + TITLES[k] + "</name>" + "".join(groups[k]) + "\n    </Folder>"

    stamp = now_local.isoformat(timespec="minutes").replace("T", " ")
    kml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<kml xmlns="http://www.opengis.net/kml/2.2">\n'
        "  <Document>\n"
        "    <name>مطر السعودية - تحديث تلقائي</name>\n"
        "    <description>آخر تحديث: " + stamp + " (الرياض)</description>"
        + styles + body +
        "\n    <Folder>\n      <name>المطر الحي (ناسا)</name>\n"
        "      <GroundOverlay>\n        <name>معدل هطول المطر الحالي</name>\n"
        "        <Icon>\n          <href>" + escape(OVERLAY) + "</href>\n"
        "          <refreshMode>onInterval</refreshMode>\n"
        "          <refreshInterval>1800</refreshInterval>\n        </Icon>\n"
        "        <LatLonBox><north>33</north><south>12</south><east>60</east><west>34</west></LatLonBox>\n"
        "      </GroundOverlay>\n    </Folder>\n"
        "  </Document>\n</kml>\n"
    )
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(kml)
    print("wrote", OUT, stamp)


main()