#!/usr/bin/env python3
"""Hämtar Norges hastighetsgränser (Fartsgrense, objekttyp 105) från Statens
vegvesens vägdatabas och skriver dem som kartrutor i samma format som de
svenska (se build_speed.py).

    python build_speed_no.py UTMAPP [högst-antal-objekt]

Data: © Statens vegvesen, licens NLOD.
"""
import re
import sys
from collections import Counter
from pathlib import Path

import build_speed
import nvdb_no

SPEED = 2021
MIN_ROWS = 500_000
COORD = re.compile(r"([-\d.]+) ([-\d.]+)( [-\d.]+)?")


def direction(row: dict) -> int:
    """1 = gäller i geometrins riktning, 2 = mot den, 3 = båda.

    De flesta gränser gäller hela vägen. När en gräns bara gäller vissa
    körfält visar numret riktningen: udda nummer går med vägens
    mätriktning, jämna mot."""
    with_road = against = False
    for place in (row.get("lokasjon") or {}).get("stedfestinger", []):
        lanes = place.get("kjørefelt") or []
        if not lanes:
            return 3
        for lane in lanes:
            digits = re.match(r"\d+", str(lane))
            if not digits:
                return 3
            if int(digits.group()) % 2:
                with_road = True
            else:
                against = True
    if with_road and not against:
        return 1
    if against and not with_road:
        return 2
    return 3


def rows(limit: int = 0):
    """Gör om de norska objekten till samma form som de svenska raderna."""
    seen = Counter()
    for row in nvdb_no.objects(105, limit=limit):
        wkt = (row.get("geometri") or {}).get("wkt") or ""
        d = direction(row)
        seen[d] += 1
        yield {
            "GID": row["id"],
            "Högsta_tillåtna_hastighet": nvdb_no.prop(row, SPEED),
            "Direction": d,
            # API:et ger "lat lon", rutbyggaren vill ha "lon lat".
            "Geometry": {"WKT-WGS84-3D": COORD.sub(r"\2 \1", wkt)},
        }
    print("Riktning från körfält:", dict(seen))


def main() -> int:
    out_dir = Path(sys.argv[1])
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    build_speed.build(rows(limit), out_dir,
                      min_rows=1 if limit else MIN_ROWS,
                      source="Statens vegvesen NVDB (NLOD)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
