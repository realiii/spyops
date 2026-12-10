# -*- coding: utf-8 -*-
"""
Calculate Geodetic Paths and Waypoints
"""

from math import asinh, atanh, radians, sin, sqrt, tan
from typing import TYPE_CHECKING


if TYPE_CHECKING:  # pragma: no cover
    from pyproj import Geod


def _isometric_latitude(latitude: float, eccentricity: float) -> float:
    """
    Isometric latitude
    """
    phi = radians(latitude)
    return asinh(tan(phi)) - eccentricity * atanh(eccentricity * sin(phi))
# End _isometric_latitude function


def loxodrome(geod: 'Geod', *, lon1: float, lat1: float,
              lon2: float, lat2: float, count: int) \
        -> list[tuple[float, float]]:
    """
    Return equally spaced points along the shortest loxodrome (rhumb line).
    Coordinates are in degrees, minimum count is 2 (just returns the endpoints).
    """
    if count < 2:
        return [(lon1, lat1), (lon2, lat2)]
    eccentricity = sqrt(geod.es)
    delta_lon = (lon2 - lon1 + 180) % 360 - 180
    psi1 = _isometric_latitude(lat1, eccentricity)
    delta_psi = _isometric_latitude(lat2, eccentricity) - psi1
    _, _, meridian_distance = geod.inv(0, lat1, 0, lat2)
    if lat2 >= lat1:
        azimuth = 0
    else:
        azimuth = 180
    points = [(lon1, lat1)]
    for i in range(1, count - 1):
        portion = i / (count - 1)
        if abs(delta_psi) < 1e-7:
            lat = lat1 + portion * (lat2 - lat1)
            lon_portion = portion
        else:
            _, lat, _ = geod.fwd(0, lat1, azimuth, portion * meridian_distance)
            lon_portion = (_isometric_latitude(lat, eccentricity) - psi1) / delta_psi
        lon = (lon1 + delta_lon * lon_portion + 180) % 360 - 180
        points.append((lon, lat))
    points.append((lon2, lat2))
    return points
# End loxodrome function


if __name__ == '__main__':  # pragma: no cover
    pass
