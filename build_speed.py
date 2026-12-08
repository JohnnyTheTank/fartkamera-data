#!/usr/bin/env python3
"""Hämtar alla hastighetsgränser (NVDB) från Trafikverkets öppna API och
skriver dem som små kartrutor som appen laddar ner efter behov.

    python build_speed.py UTMAPP        hämtar från Trafikverket (kräver TRAFIKVERKET_KEY)

Rutor: 0,1 grad i latitud x 0,2 grad i longitud (ca 11 x 11 km).
Filnamn: <floor(lat*10)>_<floor(lon*5)>.bin

Filformat (rå deflate-komprimerat, little-endian):
    "FKS1", u32 antal sträckor, sedan per sträcka:
    u8 gräns (km/h), u8 riktning (1 med, 2 mot, 3 båda), u16 antal punkter,
    i32 lat, i32 lon för första punkten (1e-5 grader),
    sedan (i16 dlat, i16 dlon) för varje följande punkt.
"""
import json
import math
import os
import re
import struct
import sys
import time
import urllib.error
import urllib.request
import zlib
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from xml.sax.saxutils import quoteattr

ENDPOINT = "https://api.trafikinfo.trafikverket.se/v2/data.json"
QUERY = 'objecttype="Hastighetsgräns" namespace="Vägdata.NVDB_DK_O" schemaversion="1.4"'
PAGE = 20000
MIN_ROWS = 1_000_000          # färre än så betyder att något gått fel
SCALE = 100_000               # 1e-5 grader, ungefär 1 meter
LAT_TILES, LON_TILES = 10, 5  # rutor per grad
MARGIN_LAT, MARGIN_LON = 60, 120   # ca 60 m: sträckor nära kanten läggs i båda rutorna
SIMPLIFY = 1.5                # meter

LINE = re.compile(r"\(([^()]+)\)")


def ask(key: str, after_gid: int) -> dict:
    body = f"""<REQUEST><LOGIN authenticationkey={quoteattr(key)} />
<QUERY {QUERY} limit="{PAGE}" orderby="GID">
<FILTER><EQ name="Deleted" value="false" /><GT name="GID" value="{after_gid}" /></FILTER>
<INCLUDE>GID</INCLUDE><INCLUDE>Högsta_tillåtna_hastighet</INCLUDE><INCLUDE>Direction</INCLUDE>
<INCLUDE>Fordon</INCLUDE><INCLUDE>Valid_From</INCLUDE><INCLUDE>Valid_To</INCLUDE>
<INCLUDE>Geometry.WKT-WGS84-3D</INCLUDE>
</QUERY></REQUEST>"""
    req = urllib.request.Request(ENDPOINT, data=body.encode("utf-8"),
                                 headers={"Content-Type": "text/xml", "User-Agent": "fartkamera-data"},
                                 method="POST")
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                return json.load(resp)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code in (400, 401, 403):
                raise
            print(f"  försök {attempt + 1} misslyckades: {e}", flush=True)
            time.sleep(10 * (attempt + 1))
    raise RuntimeError("Trafikverket svarar inte")


def rows_from_api(key: str):
    last = 0
    while True:
        data = ask(key, last)
        result = data["RESPONSE"]["RESULT"][0]
        rows = result.get("Hastighetsgräns", [])
        if not rows:
            # Ett fel utan rader är ett riktigt fel. (Med rader är det bara
            # "svaret blev för stort", och då fortsätter vi efter sista GID.)
            if result.get("ERROR"):
                raise RuntimeError(f"Trafikverket: {result['ERROR']}")
            return
        yield from rows
        last = rows[-1]["GID"]


def simplify(points, tol_m):
    """Douglas-Peucker. points är [(lat, lon)] i 1e-5 grader."""
    if len(points) < 3:
        return points
    kx = math.cos(math.radians(points[0][0] / SCALE)) * 1.1132
    ky = 1.1132
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        ay, ax = points[a][0] * ky, points[a][1] * kx
        by, bx = points[b][0] * ky, points[b][1] * kx
        dx, dy = bx - ax, by - ay
        length2 = dx * dx + dy * dy
        worst, index = 0.0, -1
        for i in range(a + 1, b):
            py, px = points[i][0] * ky, points[i][1] * kx
            if length2 == 0:
                d = math.hypot(px - ax, py - ay)
            else:
                t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length2))
                d = math.hypot(px - (ax + t * dx), py - (ay + t * dy))
            if d > worst:
                worst, index = d, i
        if worst > tol_m:
            keep[index] = True
            stack.append((a, index))
            stack.append((index, b))
    return [p for p, k in zip(points, keep) if k]


def parse_lines(wkt: str):
    """WKT (LINESTRING eller MULTILINESTRING, lon lat [z]) -> listor av (lat, lon)."""
    for group in LINE.findall(wkt):
        points = []
        for part in group.split(","):
            nums = part.split()
            if len(nums) < 2:
                continue
            p = (round(float(nums[1]) * SCALE), round(float(nums[0]) * SCALE))
            if not points or points[-1] != p:
                points.append(p)
        if len(points) >= 2:
            yield simplify(points, SIMPLIFY)


def encode(speed: int, direction: int, points) -> bytes:
    out = []
    start = 0
    # Dela om ett steg inte får plats i 16 bitar (händer i praktiken aldrig).
    for i in range(1, len(points) + 1):
        end = i == len(points)
        too_far = not end and (abs(points[i][0] - points[i - 1][0]) > 32767
                               or abs(points[i][1] - points[i - 1][1]) > 32767)
        full = i - start >= 65535
        if end or too_far or full:
            chunk = points[start:i]
            if len(chunk) >= 2:
                buf = bytearray(struct.pack("<BBHii", speed, direction, len(chunk), chunk[0][0], chunk[0][1]))
                for a, b in zip(chunk, chunk[1:]):
                    buf += struct.pack("<hh", b[0] - a[0], b[1] - a[1])
                out.append(bytes(buf))
            start = i if too_far else i - 1
    return b"".join(out), len(out)


def build(rows, out_dir: Path, min_rows: int = MIN_ROWS, source: str = "Trafikverket NVDB") -> dict:
    today = date.today().isoformat()
    tiles = defaultdict(list)       # (latIdx, lonIdx) -> [(gid, bytes, antal)]
    stats = Counter()
    directions, vehicles, speeds = Counter(), Counter(), Counter()

    for row in rows:
        stats["rader"] += 1
        if stats["rader"] % 250000 == 0:
            print(f"  {stats['rader']} rader…", flush=True)
        directions[row.get("Direction")] += 1
        vehicle = (row.get("Fordon") or "").strip()
        if vehicle:
            # Gäller bara vissa fordon (t.ex. tung lastbil), inte personbil.
            vehicles[vehicle] += 1
            stats["bara vissa fordon"] += 1
            continue
        if not (row.get("Valid_From", "0") <= today <= row.get("Valid_To", "9999")):
            stats["inte giltig i dag"] += 1
            continue
        try:
            speed = int(str(row.get("Högsta_tillåtna_hastighet")).strip())
        except ValueError:
            stats["ingen siffra"] += 1
            continue
        if not 5 <= speed <= 130:
            stats["orimlig gräns"] += 1
            continue
        direction = row.get("Direction")
        if direction not in (1, 2, 3):
            direction = 3
        wkt = (row.get("Geometry") or {}).get("WKT-WGS84-3D") or ""
        used = False
        for points in parse_lines(wkt):
            data, count = encode(speed, direction, points)
            if not count:
                continue
            used = True
            lats = [p[0] for p in points]
            lons = [p[1] for p in points]
            lat0 = (min(lats) - MARGIN_LAT) * LAT_TILES // SCALE
            lat1 = (max(lats) + MARGIN_LAT) * LAT_TILES // SCALE
            lon0 = (min(lons) - MARGIN_LON) * LON_TILES // SCALE
            lon1 = (max(lons) + MARGIN_LON) * LON_TILES // SCALE
            for la in range(lat0, lat1 + 1):
                for lo in range(lon0, lon1 + 1):
                    tiles[(la, lo)].append((row["GID"], data, count))
        if used:
            stats["sträckor"] += 1
            speeds[speed] += 1
        else:
            stats["utan geometri"] += 1

    print("Statistik:", dict(stats))
    print("Riktning:", dict(directions))
    print("Gränser:", dict(sorted(speeds.items())))
    print("Fordon (vanligaste):", vehicles.most_common(8))

    if stats["sträckor"] < min_rows:
        raise RuntimeError(f"Bara {stats['sträckor']} sträckor, publicerar inte")

    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.bin"):
        old.unlink()
    total = 0
    for (la, lo), items in tiles.items():
        items.sort(key=lambda item: item[0])
        raw = b"FKS1" + struct.pack("<I", sum(i[2] for i in items)) + b"".join(i[1] for i in items)
        packer = zlib.compressobj(9, zlib.DEFLATED, -15)
        packed = packer.compress(raw) + packer.flush()
        (out_dir / f"{la}_{lo}.bin").write_bytes(packed)
        total += len(packed)

    index = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": source,
        "segments": stats["sträckor"],
        "tiles": len(tiles),
        "bytes": total,
    }
    (out_dir / "index.json").write_text(json.dumps(index), encoding="utf-8")
    print(f"Skrev {len(tiles)} rutor, {total / 1e6:.1f} MB")
    return index


def main() -> int:
    out_dir = Path(sys.argv[1])
    key = os.environ.get("TRAFIKVERKET_KEY", "").strip()
    if not key:
        print("TRAFIKVERKET_KEY saknas", file=sys.stderr)
        return 1
    build(rows_from_api(key), out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
