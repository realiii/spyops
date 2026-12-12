# -*- coding: utf-8 -*-
"""
Units
"""


from math import nan
from typing import TYPE_CHECKING, Union

from bottleneck import nanmean
from numpy import isfinite, sign, zeros

from spyops.crs.util import xy_to_dd


if TYPE_CHECKING:  # pragma: no cover
    from numpy import ndarray
    from pyproj import CRS


def degrees_to_meters(crs: 'CRS', coordinates: 'ndarray',
                      value: Union[float, 'ndarray']) -> 'ndarray':
    """
    Convert Degrees to Meters, using the given CRS and coordinates.  Coordinates
    should be in the same projection as the CRS.  If the CRS is projected
    then the coordinates will be transformed to latitude / longitude values.
    """
    value += 0
    if isinstance(value, (float, int)) and not value:
        return zeros(len(coordinates), dtype=float)
    coordinates = xy_to_dd(crs, coordinates=coordinates)
    lon = coordinates[:, 0]
    lat = coordinates[:, 1]
    if not (geod := crs.get_geod()):
        raise ValueError('Cannot convert degrees to meters without a Geod')
    *_, east = geod.inv(lons1=lon, lats1=lat, lons2=lon + value, lats2=lat)
    *_, west = geod.inv(lons1=lon, lats1=lat, lons2=lon - value, lats2=lat)
    *_, north = geod.inv(lons1=lon, lats1=lat, lons2=lon, lats2=lat + value)
    *_, south = geod.inv(lons1=lon, lats1=lat, lons2=lon, lats2=lat - value)
    xs = _calculate_average_length(east, west)
    ys = _calculate_average_length(north, south)
    return _calculate_average_length(xs, ys) * sign(value)
# End degrees_to_meters function


def _calculate_average_length(first: 'ndarray', second: 'ndarray') -> 'ndarray':
    """
    Calculate Average Length
    """
    lengths = zeros((len(first), 2), dtype=float)
    for i, data in enumerate((first, second)):
        data[data == 0] = nan
        data[~isfinite(data)] = nan
        lengths[:, i] = data
    return nanmean(lengths, axis=1)
# End _calculate_average_length function


if __name__ == '__main__':  # pragma: no cover
    pass
