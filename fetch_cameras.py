#!/usr/bin/env python3
"""Hämtar alla fartkameror från Trafikverkets öppna API och skriver docs/cameras.json.

Nyckeln läses från miljövariabeln TRAFIKVERKET_KEY (en hemlighet i GitHub).
Filen skrivs bara om om kamerorna faktiskt har ändrats, så att appen
inte laddar ner samma data i onödan.
"""
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import quoteattr

ENDPOINT = "https://api.trafikinfo.trafikverket.se/v2/data.json"
OUT = Path(__file__).parent / "docs" / "cameras.json"
# Sverige har runt 2 000 kameror. Färre än så här betyder att något gått fel,
# och då publiceras ingenting (den gamla filen ligger kvar).
MIN_CAMERAS = 500

POINT = re.compile(r"POINT\s*\(\s*([-\d.]+)\s+([-\d.]+)\s*\)")


def fetch(key: str) -> list[dict]:
    body = f"""<REQUEST>
  <LOGIN authenticationkey={quoteattr(key)} />
  <QUERY objecttype="TrafficSafetyCamera" schemaversion="1">
    <FILTER><EQ name="Deleted" value="false" /></FILTER>
    <INCLUDE>Id</INCLUDE>
    <INCLUDE>Name</INCLUDE>
    <INCLUDE>Bearing</INCLUDE>
    <INCLUDE>Geometry.WGS84</INCLUDE>
  </QUERY>
</REQUEST>"""
    req = urllib.request.Request(
        ENDPOINT,
        data=body.encode("utf-8"),
        headers={"Content-Type": "text/xml", "User-Agent": "fartkamera-data"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)

    results = data["RESPONSE"]["RESULT"]
    for r in results:
        if "ERROR" in r:
            raise RuntimeError(f"Trafikverket: {r['ERROR'].get('MESSAGE')}")

    cameras = []
    for raw in (c for r in results for c in r.get("TrafficSafetyCamera", [])):
        m = POINT.search((raw.get("Geometry") or {}).get("WGS84") or "")
        if not m:
            continue
        lon, lat = float(m.group(1)), float(m.group(2))
        cam = {
            "id": str(raw.get("Id") or f"{lat},{lon}"),
            "name": raw.get("Name") or "Fartkamera",
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
        }
        if raw.get("Bearing") is not None:
            cam["bearing"] = float(raw["Bearing"])
        cameras.append(cam)

    cameras.sort(key=lambda c: c["id"])
    return cameras


def main() -> int:
    key = os.environ.get("TRAFIKVERKET_KEY", "").strip()
    if not key:
        print("TRAFIKVERKET_KEY saknas", file=sys.stderr)
        return 1

    cameras = fetch(key)
    if len(cameras) < MIN_CAMERAS:
        print(f"Bara {len(cameras)} kameror, publicerar inte", file=sys.stderr)
        return 1

    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("cameras") == cameras:
            print(f"Oförändrat ({len(cameras)} kameror)")
            return 0

    OUT.parent.mkdir(exist_ok=True)
    doc = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "Trafikverket",
        "count": len(cameras),
        "cameras": cameras,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Skrev {len(cameras)} kameror")
    return 0


if __name__ == "__main__":
    sys.exit(main())
