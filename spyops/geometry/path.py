# -*- coding: utf-8 -*-
"""
Calculate Geodetic Paths and Waypoints
"""


from math import nan
from typing import TYPE_CHECKING, Union
from warnings import warn

from numpy import (
    arange, arcsinh, arctanh, array, atan2, cos, degrees, full, full_like,
    hypot, radians, sin, sqrt, tan, zeros_like)

from spyops.shared.constant import SKIP_FILE_PREFIXES
from spyops.shared.exception import GeodeticPathWarning
from spyops.shared.hint import VALUES


if TYPE_CHECKING:  # pragma: no cover
    from numpy import ndarray
    from pyproj import Geod


def _iso_latitude(latitude: Union[float, 'ndarray'],
                  eccentricity: float) -> Union[float, 'ndarray']:
    """
    Isometric latitude
    """
    phi = radians(latitude)
    return arcsinh(tan(phi)) - eccentricity * arctanh(eccentricity * sin(phi))
# End _iso_latitude function


def _dot(first: VALUES, second: VALUES) -> float:
    """
    Dot Product
    """
    return sum(a * b for a, b in zip(first, second))
# End _dot function


def _to_ecef(*, a: float, es: float, lon: float, lat: float) \
        -> tuple[float, float, float]:
    """
    Convert a Latitude / Longitude pair to Earth Centered Earth Fixed (ECEF)
    coordinates for a specific ellipsoid (using semi major axis and
    eccentricity squared).
    """
    lon = radians(lon)
    lat = radians(lat)
    sin_lat = sin(lat)
    cos_lat = cos(lat)
    prime_vertical = a / sqrt(1 - es * sin_lat ** 2)
    return (prime_vertical * cos_lat * cos(lon),
            prime_vertical * cos_lat * sin(lon),
            prime_vertical * (1 - es) * sin_lat)
# End _to_ecef function


def loxodrome(geod: 'Geod', *, lon1: float, lat1: float,
              lon2: float, lat2: float, count: int) -> 'ndarray':
    """
    Return equally spaced points along the shortest loxodrome (rhumb line).
    Coordinates are in degrees, minimum count is 2 (just returns the endpoints).
    """
    if count <= 2:
        return array([(lon1, lat1), (lon2, lat2)], dtype=float)
    ecc = sqrt(geod.es)
    delta_lon = (lon2 - lon1 + 180) % 360 - 180
    psi1 = _iso_latitude(lat1, ecc)
    delta_psi = _iso_latitude(lat2, ecc) - psi1
    _, _, meridian_distance = geod.inv(lons1=0, lats1=lat1, lons2=0, lats2=lat2)
    if lat2 >= lat1:
        azimuth = 0
    else:
        azimuth = 180
    portions = arange(1, count - 1, dtype=float) / (count - 1)
    if abs(delta_psi) < 1e-7:
        latitudes = lat1 + portions * (lat2 - lat1)
        lon_portions = portions
    else:
        _, latitudes, _ = geod.fwd(
            lons=zeros_like(portions, dtype=float),
            lats=full_like(portions, fill_value=lat1, dtype=float),
            az=full_like(portions, fill_value=azimuth, dtype=float),
            dist=portions * meridian_distance)
        lon_portions = (_iso_latitude(latitudes, ecc) - psi1) / delta_psi
    xy = full((count, 2), fill_value=nan, dtype=float)
    xy[0] = (lon1, lat1)
    xy[1:-1][:, 0] = (lon1 + delta_lon * lon_portions + 180) % 360 - 180
    xy[1:-1][:, 1] = latitudes
    xy[-1] = (lon2, lat2)
    return xy
# End loxodrome function


def great_elliptic(geod: 'Geod', *, lon1: float, lat1: float,
                   lon2: float, lat2: float, count: int) -> 'ndarray':
    """
    Return points at uniform central-angle intervals along a great ellipse
    (great circle). The great ellipse is the intersection of the ellipsoid with
    the plane through the Earth's center and both endpoint ECEF positions.
    Input coordinates are in decimal degrees
    """
    if count <= 2:
        return array([(lon1, lat1), (lon2, lat2)], dtype=float)

    es = geod.es
    semi_major = geod.a
    flattening = geod.f

    first = _to_ecef(a=semi_major, es=es, lon=lon1, lat=lat1)
    last = _to_ecef(a=semi_major, es=es, lon=lon2, lat=lat2)
    difference = tuple(b - a for a, b in zip(first, last))
    if sqrt(_dot(difference, difference)) < 1e-7:
        return array([(lon1, lat1), (lon2, lat2)], dtype=float)

    first_length = sqrt(_dot(first, first))
    last_length = sqrt(_dot(last, last))
    first_direction = tuple(value / first_length for value in first)
    last_direction = tuple(value / last_length for value in last)
    along_first = _dot(last_direction, first_direction)
    in_plane = tuple(value - along_first * axis
                     for value, axis in zip(last_direction, first_direction))
    in_plane_length = sqrt(_dot(in_plane, in_plane))
    if in_plane_length < 1e-14:
        if along_first <= 0:
            warn('antipodal endpoints do not define a unique great ellipse',
                 category=GeodeticPathWarning,
                 skip_file_prefixes=SKIP_FILE_PREFIXES)
        return array([(lon1, lat1), (lon2, lat2)], dtype=float)
    second_direction = tuple(value / in_plane_length for value in in_plane)
    central_angle = atan2(in_plane_length, along_first)

    points = [(lon1, lat1)]
    for i in range(1, count - 1):
        angle = central_angle * i / (count - 1)
        direction = tuple(cos(angle) * axis + sin(angle) * other
                          for axis, other in zip(first_direction, second_direction))
        scale = 1 / sqrt((direction[0] / semi_major) ** 2
                         + (direction[1] / semi_major) ** 2
                         + (direction[2] / (semi_major * (1 - flattening))) ** 2)
        xyz = tuple(scale * value for value in direction)
        longitude = (degrees(atan2(xyz[1], xyz[0])) + 180) % 360 - 180
        horizontal = hypot(xyz[0], xyz[1])
        latitude = atan2(xyz[2], horizontal * (1 - es))
        for _ in range(10):
            sin_latitude = sin(latitude)
            prime_vertical = (semi_major / sqrt(
                1 - es * sin_latitude ** 2))
            next_latitude = atan2(
                xyz[2] + es * prime_vertical * sin_latitude,
                horizontal)
            if abs(next_latitude - latitude) < 1e-15:
                latitude = next_latitude
                break
            latitude = next_latitude
        points.append((longitude, degrees(latitude)))
    points.append((lon2, lat2))
    return array(points, dtype=float)
# End great_elliptic function


if __name__ == '__main__':  # pragma: no cover
    pass
