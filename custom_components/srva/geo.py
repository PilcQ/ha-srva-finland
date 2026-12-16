"""Coordinate helpers: ETRS-TM35FIN (EPSG:3067) to WGS84 and distances.

Oma riista publishes SRVA locations as ETRS-TM35FIN metres. The inverse
transverse Mercator below follows the Krüger series of the Finnish public
administration recommendation JHS 154, so no heavy pyproj dependency is needed.
Accuracy is far below a metre inside Finland.
"""

from __future__ import annotations

import math

# GRS80 ellipsoid and the TM35FIN projection.
_A = 6378137.0
_F = 1 / 298.257222101
_K0 = 0.9996
_E0 = 500000.0
_LON0 = math.radians(27.0)

_N = _F / (2 - _F)
_A1 = _A / (1 + _N) * (1 + _N**2 / 4 + _N**4 / 64)
_E = math.sqrt(2 * _F - _F**2)
_H = (
    _N / 2 - 2 / 3 * _N**2 + 37 / 96 * _N**3 - 1 / 360 * _N**4,
    1 / 48 * _N**2 + 1 / 15 * _N**3 - 437 / 1440 * _N**4,
    17 / 480 * _N**3 - 37 / 840 * _N**4,
    4397 / 161280 * _N**4,
)

EARTH_RADIUS_KM = 6371.0088


def tm35fin_to_wgs84(northing: float, easting: float) -> tuple[float, float]:
    """Convert ETRS-TM35FIN northing/easting (metres) to (latitude, longitude) degrees."""
    xi = northing / (_A1 * _K0)
    eta = (easting - _E0) / (_A1 * _K0)
    xi_p = xi
    eta_p = eta
    for i, h in enumerate(_H, start=1):
        xi_p -= h * math.sin(2 * i * xi) * math.cosh(2 * i * eta)
        eta_p -= h * math.cos(2 * i * xi) * math.sinh(2 * i * eta)
    beta = math.asin(math.sin(xi_p) / math.cosh(eta_p))
    lon = math.asin(math.tanh(eta_p) / math.cos(beta))
    q = math.asinh(math.tan(beta))
    q_p = q + _E * math.atanh(_E * math.tanh(q))
    for _ in range(4):
        q_p = q + _E * math.atanh(_E * math.tanh(q_p))
    lat = math.atan(math.sinh(q_p))
    return math.degrees(lat), math.degrees(_LON0 + lon)


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))
