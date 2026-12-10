# -*- coding: utf-8 -*-
"""
Calculate Geodetic Paths and Waypoints
"""


from math import nan
from typing import TYPE_CHECKING, Union

from numpy import (
    arange, arcsinh, arctanh, array, full, full_like, radians, sin, sqrt, tan,
    zeros_like)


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


if __name__ == '__main__':  # pragma: no cover
    pass
