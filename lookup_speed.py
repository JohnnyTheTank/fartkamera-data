#!/usr/bin/env python3
"""Kontroll: slå upp gränsen i en färdig kartruta, på samma sätt som appen.

    python lookup_speed.py RUTMAPP LAT LON [KURS]
"""
import math
import struct
import sys
import zlib
from pathlib import Path


def load(path: Path):
    raw = zlib.decompress(path.read_bytes(), -15)
    assert raw[:4] == b"FKS1"
    (count,) = struct.unpack_from("<I", raw, 4)
    pos, segments = 8, []
    for _ in range(count):
        speed, direction, n, lat, lon = struct.unpack_from("<BBHii", raw, pos)
        pos += 12
        points = [(lat, lon)]
        for _ in range(n - 1):
            dlat, dlon = struct.unpack_from("<hh", raw, pos)
            pos += 4
            lat, lon = lat + dlat, lon + dlon
            points.append((lat, lon))
        segments.append((speed, direction, points))
    return segments


def lookup(folder: Path, lat: float, lon: float, course=None):
    path = folder / f"{math.floor(lat * 10)}_{math.floor(lon * 5)}.bin"
    if not path.exists():
        return None, "ingen ruta"
    segments = load(path)
    kx, ky = math.cos(math.radians(lat)) * 1.1132, 1.1132
    px, py = lon * 1e5 * kx, lat * 1e5 * ky
    best = None
    for speed, direction, points in segments:
        for a, b in zip(points, points[1:]):
            ax, ay, bx, by = a[1] * kx, a[0] * ky, b[1] * kx, b[0] * ky
            dx, dy = bx - ax, by - ay
            length2 = dx * dx + dy * dy
            t = 0 if length2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / length2))
            d = math.hypot(px - (ax + t * dx), py - (ay + t * dy))
            if d > 25:
                continue
            score = d
            if course is not None:
                bearing = math.degrees(math.atan2(dx, dy)) % 360
                diff = abs(course - bearing) % 360
                diff = 360 - diff if diff > 180 else diff
                off = {1: diff, 2: 180 - diff}.get(direction, min(diff, 180 - diff))
                if off > 40:
                    continue
                score += off * 0.3
            if best is None or score < best[0]:
                best = (score, speed, direction, round(d, 1))
    if best is None:
        return None, f"ingen väg inom 25 m ({len(segments)} sträckor i rutan)"
    return best[1], f"riktning {best[2]}, {best[3]} m bort, {len(segments)} sträckor i rutan"


if __name__ == "__main__":
    folder, lat, lon = Path(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
    course = float(sys.argv[4]) if len(sys.argv) > 4 else None
    print(lat, lon, course, "->", *lookup(folder, lat, lon, course))
