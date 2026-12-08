#!/usr/bin/env python3
"""Hämtar Norges fartkameror (ATK-punkt, objekttyp 162) från Statens vegvesens
vägdatabas och skriver docs/cameras_no.json, i samma form som cameras.json.

Kameror som mäter snittfart mellan två punkter (streknings-ATK) finns med
som två vanliga kameror, en i varje ände.

Data: © Statens vegvesen, licens NLOD.
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import nvdb_no

OUT = Path(__file__).parent / "docs" / "cameras_no.json"
# Norge har drygt 400 kameror. Färre än så här betyder att något gått fel.
MIN_CAMERAS = 200
POINT = re.compile(r"POINT\s*(?:Z\s*)?\(\s*([-\d.]+)\s+([-\d.]+)")
NAME = 9522


def fetch() -> list[dict]:
    cameras = []
    for row in nvdb_no.objects(162, include="egenskaper,geometri"):
        m = POINT.search((row.get("geometri") or {}).get("wkt") or "")
        if not m:
            continue
        lat, lon = float(m.group(1)), float(m.group(2))   # API:et ger lat först
        if not (57 < lat < 72 and 4 < lon < 32):
            continue
        cameras.append({
            "id": f"no-{row['id']}",
            "name": (nvdb_no.prop(row, NAME) or "Fotoboks").strip(),
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
        })
    cameras.sort(key=lambda c: c["id"])
    return cameras


def main() -> int:
    cameras = fetch()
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
        "source": "Statens vegvesen (NLOD)",
        "count": len(cameras),
        "cameras": cameras,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Skrev {len(cameras)} kameror")
    return 0


if __name__ == "__main__":
    sys.exit(main())
