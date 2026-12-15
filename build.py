"""Static site builder for Bombala Forest Fire Danger (GitHub Pages + Actions)."""
import io, json, math, ftplib, datetime as dt
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Australia/Sydney")
STATION = "070328"      # Bombala AWS
STALE_MINUTES = 40
HOME = (-37.00, 149.23)     # Bombala AWS
RADIUS_KM = 100
FEEDS = ("IDN60920.xml", "IDV60920.xml")
ANNUAL_RAIN = 585.4
START_KBDI = 50
ROOT = Path(__file__).parent
LOG = ROOT / "daily_log.json"
OUT = ROOT / "docs"

MONTHS = (
    ("2026-06-01", """12.4 15.2 13.9 10.6 8.4 13.0 13.8 14.1 16.2 14.8
     15.9 15.3 16.1 10.5 14.3 17.2 15.6 15.7 14.0 12.9 8.5 10.3 10.8
     11.5 11.3 10.7 8.9 11.8 12.2 15.4""",
     {2: .6, 3: .2, 5: 2.6, 7: .2, 9: .2, 14: 3.6, 16: .2, 17: .2,
      21: 3.6, 25: .6, 27: .2, 28: .2, 29: .2}),
    ("2026-07-01", """14.1 13.9 10.5 9.7 7.9 10.2 8.2 10.5 10.3 11.5
     12.2 10.2 14.0 13.5 10.3 11.9 13.4 16.4 17.1 16.6 14.1 14.3 9.4
     9.8 14.3 12.4 15.2 13.2 10.2 8.5 10.9""",
     {2: 1.8, 6: 1.2, 8: .2, 12: .6, 15: 1.2, 19: .2, 23: .2, 29: .4}),
    ("2026-08-01", """13.9 16.1 14.4 11.5 9.3 11.4 11.5 13.3 15.4 11.5
     14.0 13.1 13.6 14.3 13.2 10.2 12.7 14.7 18.9 15.4 16.5 16.3 17.6
     19.5 18.3 11.3 15.6 15.8 17.6 19.7 20.7""",
     {1: .2, 2: .2, 6: .6, 8: .2, 10: 2.2, 11: 4.2, 13: .8, 16: .2,
      17: .2, 19: .2, 24: .2, 25: 2.4, 26: 4.4}),
    ("2026-09-01", """19.9 20.1 18.5 17.7 17.9 13.9 13.4 17.6 8.9 12.6
     19.3 21.2 21.8 21.4 12.9 9.0 16.1 22.4 25.4 25.7 9.6 14.3 19.5
     26.6 25.8 25.6 10.8 17.3 21.9 26.4""",
     {3: .8, 5: .4, 6: 2.8, 8: 1.4, 10: .4, 16: 1.2, 17: .4, 27: 3.2, 30: .2}),
    ("2026-10-01", """22.4 12.3 15.5 14.1 18.4 19.6 11.9 18.6 24.1 23.3
     23.3 24.6 13.8 12.1 14.5 16.3 17.8 21.1 23.1 24.3 24.7 22.7 26.3
     25.8 25.4 12.8""",
     {2: 6.0, 3: 26.2, 4: .6, 5: 2.2, 6: 6.8, 7: .2, 8: .2, 10: .4,
      11: .4, 13: 3.8, 14: .2, 20: .2, 22: 1.6, 24: 7.0, 26: 9.6}),
    ("2026-11-01", """20.8 21.4 18.8 22.9 13.6 22.8 9.3 10.9 13.3 22.1
     26.3 24.2 29.0 24.5 14.1 15.2 23.0 22.4 29.3 18.7 26.8 31.6 28.2
     17.3 23.1 23.1 26.8 22.3 19.7 15.9""",
     {2: 6.2, 3: .6, 5: 1.2, 6: .6, 8: 5.6, 9: 2.6, 10: .2, 11: .2,
      14: 1.4, 15: .2, 16: 2.2, 19: .6, 20: 2.2, 21: 9.0, 23: 1.4,
      24: .4, 25: .2, 29: 8.6, 30: 1.2}),
    ("2026-12-01", """25.7 28.0 32.4 31.5 26.6 34.9 16.0 23.1 23.6 25.0
     29.1 31.3 35.7 33.7""", {7: 4.8}),
)
OBSERVED = {}
for first, temps, rain in MONTHS:
    for day, temp in enumerate(temps.split(), 1):
        OBSERVED[first[:8] + f"{day:02d}"] = (float(temp), rain.get(day, 0))

CORE_FIELDS = {
    "air_temperature", "rel-humidity", "wind_spd_kmh", "wind_dir", "rainfall"
}
EXTRA_LABELS = {
    "apparent_temp": ("Feels like", "°C"),
    "dew_point": ("Dew point", "°C"),
    "delta_t": ("Delta-T", "°C"),
    "gust_kmh": ("Wind gust", "km/h"),
    "wind_spd": ("Wind (kt)", "kt"),
    "wind_gust_spd": ("Gust (kt)", "kt"),
    "wind_dir_deg": ("Bearing", "°"),
    "pres": ("Pressure", "hPa"),
    "msl_pres": ("MSL press", "hPa"),
    "qnh_pres": ("QNH press", "hPa"),
    "pres_tend": ("Press trend", ""),
    "rainfall_24hr": ("Rain 24h", "mm"),
    "rain_hour": ("Rain 1h", "mm"),
    "rain_ten": ("Rain 10m", "mm"),
    "maximum_air_temperature": ("Max temp", "°C"),
    "minimum_air_temperature": ("Min temp", "°C"),
    "vis_km": ("Visibility", "km"),
    "cloud": ("Cloud", ""),
    "cloud_oktas": ("Cloud", "oktas"),
    "weather": ("Weather", ""),
    "swell_height": ("Swell", "m"),
    "sea_height": ("Sea height", "m"),
}

def read_log():
    try:
        return json.loads(LOG.read_text())
    except (OSError, ValueError):
        return {}

def record(obs):
    log = read_log()
    when = dt.datetime.strptime(obs["local"], "%Y-%m-%d %H:%M")
    day = log.setdefault(str(when.date()), {})
    day["t"] = max(day.get("t", -99), obs["temp"])
    if 13 <= when.hour <= 16:
        day["afternoon"] = True
    if obs.get("rain") is not None:
        ends = when.date() + dt.timedelta(1 if (when.hour, when.minute) > (9, 0) else 0)
        r = log.setdefault(str(ends), {})
        r["p"] = max(r.get("p", 0), obs["rain"])
        if ends == when.date() and when.hour >= 7:
            r["full"] = True
    LOG.write_text(json.dumps(log, indent=2, sort_keys=True))

def observed_days():
    days = dict(OBSERVED)
    for date, d in read_log().items():
        if date not in days and d.get("afternoon") and d.get("full"):
            days[date] = (d["t"], d.get("p", 0))
    return days

def distance(lat, lon):
    a, b, c, d = map(math.radians, (HOME[0], HOME[1], lat, lon))
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))

def bearing(lat, lon):
    a, b, c, d = map(math.radians, (HOME[0], HOME[1], lat, lon))
    y = math.sin(d - b) * math.cos(c)
    x = math.cos(a) * math.sin(c) - math.sin(a) * math.cos(c) * math.cos(d - b)
    deg = (math.degrees(math.atan2(y, x)) + 360) % 360
    dirs = (
        "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
        "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW",
    )
    return dirs[int((deg + 11.25) // 22.5) % 16]

def nearby(xml):
    found = {}
    for st in ET.fromstring(xml).iter("station"):
        try:
            lat, lon = float(st.get("lat")), float(st.get("lon"))
            km = distance(lat, lon)
            if km > RADIUS_KM:
                continue
            p = max(st.findall("period"), key=lambda x: x.get("time-utc"))
            elems = list(p.iter("element"))
            el = {e.get("type"): e.text for e in elems}
            num = lambda k: float(el[k]) if el.get(k) not in (None, "", "-") else None
            temp = num("air_temperature")
            rh = num("rel-humidity")
            if rh is None and temp is not None:
                dp = num("dew_point")
                if dp is not None:
                    es = math.exp((17.625 * temp) / (243.04 + temp))
                    ed = math.exp((17.625 * dp) / (243.04 + dp))
                    rh = min(100.0, max(0.0, 100.0 * ed / es))
            wind = num("wind_spd_kmh")
            if wind is None:
                kt = num("wind_spd")
                if kt is not None:
                    wind = kt * 1.852
            extra = [
                (e.get("type"), e.text.strip(), e.get("units") or "")
                for e in elems
                if e.get("type") not in CORE_FIELDS and e.text not in (None, "", "-")
            ]
            found[st.get("bom-id")] = {
                "name": st.get("description") or st.get("stn-name"),
                "km": km,
                "lat": lat,
                "lon": lon,
                "bearing": bearing(lat, lon),
                "elev": st.get("stn-height"),
                "time": dt.datetime.fromisoformat(p.get("time-utc")),
                "local": p.get("time-local")[:16].replace("T", " "),
                "temp": temp,
                "rh": rh,
                "wind": wind,
                "rain": num("rainfall"),
                "dir": el.get("wind_dir"),
                "extra": extra,
            }
        except (TypeError, ValueError):
            continue
    return found

def download(name):
    buf = io.BytesIO()
    with ftplib.FTP("ftp.bom.gov.au", timeout=60) as ftp:
        ftp.login()
        ftp.retrbinary("RETR /anon/gen/fwo/" + name, buf.write)
    return buf.getvalue()

def griffiths_df(kbdi, recent_rain):
    best_x = 1.0
    n = len(recent_rain)
    i = 0
    while i < n:
        if recent_rain[i] > 0:
            event_rain = 0.0
            peak_idx = i
            peak_rain = recent_rain[i]
            while i < n and recent_rain[i] > 0:
                event_rain += recent_rain[i]
                if recent_rain[i] >= peak_rain:
                    peak_rain = recent_rain[i]
                    peak_idx = i
                i += 1
            if event_rain > 2.0:
                age = (n - 1) - peak_idx
                age_term = (0.8 if age == 0 else age) ** 1.3
                x = age_term / (age_term + event_rain - 2.0)
                if x < best_x:
                    best_x = x
        else:
            i += 1
    f = (41 * best_x * best_x + best_x) / (40 * best_x * best_x + best_x + 1)
    df = 10.5 * (1 - math.exp(-(kbdi + 30) / 40)) * f
    return min(10.0, max(0.0, df))

def compute_drought():
    today = dt.datetime.now(TZ).date()
    days = observed_days()
    kbdi = float(START_KBDI)
    spell_rain = 0.0
    last_temp = 15.0
    total = filled = 0
    rains = []

    d = dt.date(2026, 6, 1)
    while d < today:
        total += 1
        key = str(d)
        if key in days:
            temp, rain = days[key]
            last_temp = temp
        else:
            temp, rain = last_temp, 0.0
            filled += 1
        rains.append(rain)
        if rain > 0:
            p_eff = max(0.0, spell_rain + rain - 5.0) if spell_rain <= 5.0 else rain
            spell_rain += rain
        else:
            p_eff = 0.0
            spell_rain = 0.0
        kbdi = max(0.0, kbdi - p_eff)
        et_num = (203.2 - kbdi) * (0.968 * math.exp(0.0875 * temp + 1.5552) - 8.30)
        et_den = 10.88 * math.exp(-0.001736 * ANNUAL_RAIN) + 1.0
        et = max(0.0, 1e-3 * et_num / et_den)
        kbdi = min(203.2, kbdi + et)
        d += dt.timedelta(days=1)

    today_rain = read_log().get(str(today), {}).get("p", 0.0)
    if today_rain > 0:
        p_eff = max(0.0, spell_rain + today_rain - 5.0) if spell_rain <= 5.0 else today_rain
        kbdi = max(0.0, kbdi - p_eff)
    recent = (rains + [today_rain])[-20:]
    df = griffiths_df(kbdi, recent)
    return df, kbdi, total, filled, sum(recent)

def ffdi(t, rh, v, df):
    if df <= 0:
        return 0.0
    return 2 * math.exp(-0.45 + 0.987 * math.log(df) - 0.0345 * rh + 0.0338 * t + 0.0234 * v)

def fbi_forest(t, rh, v, df):
    if df <= 0:
        return 0.0
    a = min(1.0, max(0.0, df / 10.0))
    mf = max(2.0, 2.76 + 0.124 * rh - 0.0187 * t)
    phi_m = 18.35 * (mf ** -1.495)
    fhs_s, fhs_ns, h_ns = 3.5 * a, 2.0 * a, 25.0
    if v <= 5:
        ros = 30.0 * phi_m
    else:
        ros = (30.0 + 1.5308 * ((v - 5.0) ** 0.8576) * (fhs_s ** 0.9301) * ((fhs_ns * h_ns) ** 0.6366)) * phi_m
    intensity = 18600.0 * (15.0 * a / 10.0) * (ros / 3600.0)
    pts = ((0, 0), (100, 6), (750, 12), (4000, 24), (10000, 50), (30000, 100))
    for (i0, f0), (i1, f1) in zip(pts, pts[1:]):
        if intensity <= i1:
            return f0 + (f1 - f0) * (intensity - i0) / (i1 - i0)
    return 100.0 + (intensity - 30000.0) / 400.0

BANDS = (
    (0, "Low-moderate", "#3ea85b"), (12, "High", "#3b82d6"),
    (25, "Very high", "#e6b800"), (50, "Severe", "#f07c1f"),
    (75, "Extreme", "#d93a2b"), (100, "Catastrophic", "#8b1020"),
)
FFDI_EDGES = [0, 12, 25, 50, 75, 100, 150]
FBI_BANDS = (
    (0, "Blue (0-11)", "#3b82d6"), (12, "Yellow (12-19)", "#e6b800"),
    (20, "Orange (20-39)", "#f07c1f"), (40, "Red (40-49)", "#d93a2b"),
    (50, "Black (50+)", "#090b0e"),
)
FBI_EDGES = [0, 12, 20, 40, 50, 100]

CSS = """<style>
body{margin:auto;max-width:28em;padding:1em;font-family:sans-serif;background:#12161c;color:#eef1f5}
.card{background:#1d232c;border-radius:18px;padding:1em;margin:.8em 0;text-align:center}
.tiles{display:grid;grid-template-columns:1fr 1fr 1fr;gap:.6em}
.tiles div{background:#1d232c;border-radius:14px;padding:.8em .2em;text-align:center}
b{display:block;font-size:1.5em}small{color:#9aa5b4}
.warn{background:#7a1c14;border-radius:14px;padding:1em}
.station{margin-top:2em;padding-top:1em;border-top:1px solid #2b3441}
h2{margin:.3em 0}svg{width:100%}
</style>"""

def rating(x, bands=BANDS):
    return [b for b in bands if x >= b[0]][-1]

def gauge(x, bands=BANDS, edges=FFDI_EDGES):
    n = len(bands)
    out = ['<svg viewBox="0 0 200 112">']
    for i, (_, _, colour) in enumerate(bands):
        a, b = math.pi * (1 - i / n), math.pi * (1 - (i + 1) / n)
        out.append(
            f'<path d="M{100 + 85 * math.cos(a):.1f} {100 - 85 * math.sin(a):.1f} '
            f'A85 85 0 0 1 {100 + 85 * math.cos(b):.1f} {100 - 85 * math.sin(b):.1f}" '
            f'fill="none" stroke="{colour}" stroke-width="18"/>'
        )
    i = max(k for k in range(n) if x >= edges[k])
    pos = (i + min(1, (x - edges[i]) / (edges[i + 1] - edges[i]))) / n
    a = math.pi * (1 - pos)
    out.append(
        f'<line x1="100" y1="100" x2="{100 + 68 * math.cos(a):.1f}" '
        f'y2="{100 - 68 * math.sin(a):.1f}" stroke="#fff" stroke-width="4" '
        'stroke-linecap="round"/><circle cx="100" cy="100" r="7" fill="#fff"/></svg>'
    )
    return "".join(out)

def age_of(obs):
    return (dt.datetime.now(dt.timezone.utc) - obs["time"]).total_seconds() / 60

def show(value, places=0):
    return "-" if value is None else f"{value:.{places}f}"

def extra_tiles(obs):
    tiles = []
    for key, val, unit in obs.get("extra", ()):
        label, default_unit = EXTRA_LABELS.get(
            key, (key.replace("_", " ").replace("-", " ").title(), unit)
        )
        u = "°C" if (default_unit or unit) == "Celsius" else (default_unit or unit)
        tiles.append(
            f"<div><small>{escape(label)}</small><b>{escape(val)}</b>"
            f"<small>{escape(u)}</small></div>"
        )
    return "".join(tiles)

def location_line(obs, is_home):
    if not obs or "lat" not in obs or "lon" not in obs:
        return ""
    lat, lon = obs["lat"], obs["lon"]
    map_link = (
        f"<a href='https://maps.google.com/?q={lat:.4f},{lon:.4f}' "
        f"target='_blank' style='color:#8ab4ff'>{lat:.3f}, {lon:.3f}</a>"
    )
    parts = [] if is_home else [f"{obs['km']:.0f} km {obs['bearing']} of Bombala"]
    parts.append(map_link)
    if obs.get("elev"):
        parts.append(f"{escape(str(obs['elev']))} m")
    return f"<p style='margin:.2em 0 .6em'><small>{' &middot; '.join(parts)}</small></p>"

def station_dashboard(sid, obs, df, link_prefix="s/", is_home=False):
    name = obs["name"] if obs else "Bombala" if sid == STATION else "Station not available"
    href = f"{link_prefix}{escape(sid)}.html"
    out = [
        f"<h2>&#128293; <a href='{href}' style='color:inherit;text-decoration:none'>"
        f"{escape(name)} forest fire danger</a></h2>",
        location_line(obs, is_home),
    ]
    age = age_of(obs) if obs else None
    stale_note = ""
    if age is not None and age > STALE_MINUTES:
        stale_note = (
            f"<p style='margin:.4em 0 0'><small style='color:#e6b800'>"
            f"Older reading ({age:.0f} min ago)</small></p>"
        )
    if df is None or obs is None or None in (obs["temp"], obs["rh"], obs["wind"]):
        out.append("<div class='card warn'><h2>NO CURRENT RATING</h2>Check the Bureau and RFS.</div>")
    else:
        x = ffdi(obs["temp"], obs["rh"], obs["wind"], df)
        fbi = fbi_forest(obs["temp"], obs["rh"], obs["wind"], df)
        _, label, colour = rating(x, BANDS)
        out.append(
            f"<div class='card' style='border-top:8px solid {colour}'>"
            f"<small>McArthur FFDI</small>{gauge(x, BANDS, FFDI_EDGES)}"
            f"<b style='font-size:3em'>{x:.1f}</b><h2 style='color:{colour}'>{label}</h2>"
            f"{stale_note}</div>"
        )
        _, fbi_label, fbi_colour = rating(fbi, FBI_BANDS)
        text_colour = "#eef1f5" if fbi_colour == "#090b0e" else fbi_colour
        out.append(
            f"<div class='card' style='border-top:8px solid {fbi_colour}'>"
            f"<small>Fire Behaviour Index (Forest)</small>{gauge(fbi, FBI_BANDS, FBI_EDGES)}"
            f"<b style='font-size:3em'>{fbi:.0f}</b>"
            f"<h2 style='color:{text_colour}'>{fbi_label}</h2>{stale_note}</div>"
        )
    if obs:
        out.append(
            f"<div class='tiles'><div><small>Temp</small><b>{show(obs['temp'], 1)}&deg;</b><small>C</small></div>"
            f"<div><small>Humidity</small><b>{show(obs['rh'])}</b><small>%</small></div>"
            f"<div><small>Wind</small><b>{show(obs['wind'])}</b><small>km/h</small></div>"
            f"<div><small>Wind from</small><b>{escape(obs.get('dir') or '-')}</b><small>direction</small></div>"
            f"<div><small>Rain since 9am</small><b>{show(obs.get('rain'), 1)}</b><small>mm</small></div>"
            f"{extra_tiles(obs)}</div>"
            f"<p><small>Observed {escape(obs['local'])} ({age:.0f} min ago)</small></p>"
        )
    return "".join(out)

def render_page(stations, drought_info, errors, built_local, sid=STATION):
    df, kbdi, total, filled, rain20 = drought_info
    obs = stations.get(sid)
    out = [
        '<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">',
        '<script>setInterval(function(){location.reload()},300000)</script>',
        CSS,
    ]
    if sid != STATION:
        out.append(
            "<p><a href='../index.html' style='color:#8ab4ff'>Back to all stations</a><br>"
            "<small>Uses Bombala&#8217;s drought factor, not local rainfall history.</small></p>"
        )
    prefix = "" if sid != STATION else "s/"
    out.append(station_dashboard(sid, obs, df, link_prefix=prefix, is_home=(sid == STATION)))
    out.append(
        f"<div class='card'><small>Drought factor (Bombala)</small><b>{df:.1f} / 10</b></div>"
        f"<div class='card'><small>KBDI (Bombala)</small><b>{kbdi:.0f}</b>"
        f"<small>{total} days from 1 June, {filled} missing and counted as dry"
        f"<br>Rain, last 20 days: {rain20:.1f} mm</small></div>"
    )
    for err in errors:
        out.append(f"<div class='card warn'>Weather: {escape(err)}</div>")
    if sid == STATION:
        others = [(k, v) for k, v in sorted(stations.items(), key=lambda kv: kv[1]["km"]) if k != STATION]
        if others:
            out.append(
                "<div class='station'><h2>Stations within 100 km</h2>"
                "<p><small>All stations below use Bombala&#8217;s drought factor, not local rainfall history.</small></p></div>"
            )
            for other_sid, o in others:
                out.append(f"<div class='station'>{station_dashboard(other_sid, o, df, link_prefix='s/')}</div>")
    out.append(
        f"<p><small>Updated {escape(built_local)} AEDT/AEST. "
        "McArthur FFDI &amp; Vesta-based Forest FBI (standard dry forest fuel), "
        "not official AFDRS. Follow RFS warnings.</small></p>"
    )
    return "".join(out)

if __name__ == "__main__":
    stations, errors = {}, []
    for name in FEEDS:
        try:
            stations.update(nearby(download(name)))
        except Exception as err:
            errors.append(f"{name}: {err}")
    home = stations.get(STATION)
    if home and None not in (home["temp"], home["rh"], home["wind"]):
        record(home)
    drought_info = compute_drought()
    built_local = dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M")

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "s").mkdir(parents=True, exist_ok=True)
    if stations or not (OUT / "index.html").exists():
        (OUT / "index.html").write_text(
            render_page(stations, drought_info, errors, built_local, STATION), encoding="utf-8"
        )
        for sid in stations:
            (OUT / "s" / f"{sid}.html").write_text(
                render_page(stations, drought_info, errors, built_local, sid), encoding="utf-8"
            )
