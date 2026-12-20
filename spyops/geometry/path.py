# -*- coding: utf-8 -*-
"""
Calculate Geodetic Paths and Waypoints
"""


from typing import Callable, TYPE_CHECKING, Union
from warnings import warn

from fudgeo.enumeration import ShapeType
from math import nan, pi
from numpy import (
    arange, array, asarray, atan2, bool, broadcast_arrays, cos, degrees, dot,
    full, full_like, hypot, maximum, radians, sin, sqrt, where, zeros_like)
from shapely import (
    LineString, MultiLineString, MultiPolygon, Polygon, get_rings)

from spyops.crs.util import isometric_latitude, to_ecef
from spyops.geometry.util import get_coords_and_slices, get_geoms
from spyops.shared.constant import METRE, SKIP_FILE_PREFIXES
from spyops.shared.enumeration import BearingPathOption, GeodeticPathOption
from spyops.shared.exception import GeodeticPathWarning
from spyops.unit.util import get_linear_unit_conversion_factor, get_unit_name


if TYPE_CHECKING:  # pragma: no cover
    from numpy import ndarray
    from pyproj import CRS, Geod


def estimate_count(geod: 'Geod', distance: float, *,
                   lon1: float, lat1: float,
                   lon2: float, lat2: float,) -> int:
    """
    Estimate Count from Distance (metres) and an approximation of
    Length (metres).  Want the count to be inclusive of the start point so
    we offset the count by 1.  Then for any remainder we also bump up the count.

    Example: distance 50m and length 100m returns 3, distance 50m and length
    101m returns 4.
    """
    *_, length = geod.inv(lons1=lon1, lats1=lat1, lons2=lon2, lats2=lat2)
    count, rem = divmod(length, distance)
    return (count + 1) + int(bool(rem))
# End estimate_count function


def bearing_to_azimuth(value: Union[float, 'ndarray']) \
        -> Union[float, 'ndarray']:
    """
    Bearing (0 degrees North and 90 degrees East) to
    Azimuth (90 degrees North and 0 degrees East)
    """
    return (90 - value) % 360
# End bearing_to_azimuth function


def planar_fwd(crs: 'CRS', *, x: float, y: float, azimuth: float,
               distance: float, count: int = 2) -> 'ndarray':
    """
    Return equally spaced points from planar coordinates, azimuth in degrees,
    and distance in metres. Minimum count is 2 (just returns the endpoints).
    """
    if not (unit_name := get_unit_name(crs)):
        factor = 1.
    else:
        factor = get_linear_unit_conversion_factor(METRE, unit_name)
    distance *= factor
    azimuth = radians(azimuth)
    sin_azi = sin(azimuth)
    cos_azi = cos(azimuth)
    edge_case = array(
        [(x, y), (x + distance * sin_azi, y + distance * cos_azi)], dtype=float)
    if count <= 2:
        return edge_case
    portions = arange(1, count - 1, dtype=float) / (count - 1)
    longitudes = x + distance * sin_azi * portions
    latitudes = y + distance * cos_azi * portions
    return _fill_coordinates(
        longitudes=longitudes, latitudes=latitudes, edge_case=edge_case,
        rationalize=False)
# End planar_fwd function


def geodesic_inv(geod: 'Geod', *, lon1: float, lat1: float,
                 lon2: float, lat2: float, count: int) -> 'ndarray':
    """
    Return equally spaced points along the shortest geodesic. Input coordinates
    are in decimal degrees.  Minimum count is 2 (just returns the endpoints).
    """
    edge_case = _rationalize_longitudes(
        array([(lon1, lat1), (lon2, lat2)], dtype=float))
    if count <= 2:
        return edge_case
    intermediates = array(geod.npts(
        lon1=lon1, lat1=lat1, lon2=lon2, lat2=lat2, npts=count - 2))
    longitudes, latitudes = intermediates.T
    return _fill_coordinates(
        longitudes=longitudes, latitudes=latitudes, edge_case=edge_case)
# End geodesic_inv function


def geodesic_fwd(geod: 'Geod', *, lon1: float, lat1: float,
                 azi1: float, distance: float, count: int) -> 'ndarray':
    """
    Return equally spaced points along the geodesic. Input coordinates
    are in decimal degrees, azimuth in degrees, and distance in metres.
    Minimum count is 2 (just returns the endpoints).
    """
    if count <= 2:
        lon2, lat2, _ = geod.fwd(lons=lon1, lats=lat1, az=azi1, dist=distance)
        edge_case = array([(lon1, lat1), (lon2, lat2)], dtype=float)
        return edge_case
    intermediates = geod.fwd_intermediate(
        lon1=lon1, lat1=lat1, azi1=azi1, npts=count,
        del_s=distance / (count - 1), initial_idx=0, terminus_idx=0)
    return array((intermediates.lons, intermediates.lats)).T
# End geodesic_fwd function


def loxodrome_inv(geod: 'Geod', *, lon1: float, lat1: float,
                  lon2: float, lat2: float, count: int) -> 'ndarray':
    """
    Return equally spaced points along the shortest loxodrome (rhumb line).
    Input coordinates are in decimal degrees.  Minimum count is 2 (just returns
    the endpoints).
    """
    edge_case = _rationalize_longitudes(
        array([(lon1, lat1), (lon2, lat2)], dtype=float))
    if count <= 2:
        return edge_case
    ecc = sqrt(geod.es)
    if lat2 >= lat1:
        azimuth = 0
    else:
        azimuth = 180
    delta_lon = (lon2 - lon1 + 180) % 360 - 180
    psi1 = isometric_latitude(lat1, ecc)
    delta_psi = isometric_latitude(lat2, ecc) - psi1
    _, _, meridian_distance = geod.inv(lons1=0, lats1=lat1, lons2=0, lats2=lat2)
    portions = arange(1, count - 1, dtype=float) / (count - 1)
    if abs(delta_psi) < 1e-8:
        latitudes = lat1 + portions * (lat2 - lat1)
        lon_portions = portions
    else:
        _, latitudes, _ = geod.fwd(
            lons=zeros_like(portions, dtype=float),
            lats=full_like(portions, fill_value=lat1, dtype=float),
            az=full_like(portions, fill_value=azimuth, dtype=float),
            dist=portions * meridian_distance)
        lon_portions = (isometric_latitude(latitudes, ecc) - psi1) / delta_psi
    return _fill_coordinates(
        longitudes=lon1 + delta_lon * lon_portions, latitudes=latitudes,
        edge_case=edge_case)
# End loxodrome_inv function


def loxodrome_fwd(geod: 'Geod', *, lon1: float, lat1: float,
                  azi1: float, distance: float, count: int) -> 'ndarray':
    """
    Return equally spaced points along the loxodrome (rhumb line). Input
    coordinates are in decimal degrees, azimuth in degrees, and distance in
    metres. Minimum count is 2 (just returns the endpoints).
    """
    es = geod.es
    semi_major = geod.a
    eccentricity = sqrt(es)
    azimuth = radians(azi1)
    meridian_azimuth = 0

    cos_azi = cos(azimuth)
    sin_azi = sin(azimuth)
    north = distance * cos_azi
    east_west = abs(cos_azi) < 1e-12
    psi1 = isometric_latitude(lat1, eccentricity)
    if east_west:
        lat2 = lat1
        prime_vertical = semi_major / sqrt(
            1 - es * sin(radians(lat1)) ** 2)
        delta_lon = degrees(
            distance * sin_azi / (prime_vertical * cos(radians(lat1))))
    else:
        if north >= 0:
            meridian_azimuth = 0
        else:
            meridian_azimuth = 180
        _, lat2, _ = geod.fwd(
            lons=lon1, lats=lat1, az=meridian_azimuth,
            dist=abs(north))
        delta_lon = degrees(
            (isometric_latitude(lat2, eccentricity) - psi1) *
            sin_azi / cos_azi)
    lon2 = lon1 + delta_lon
    edge_case = _rationalize_longitudes(
        array([(lon1, lat1), (lon2, lat2)], dtype=float))
    if count <= 2:
        return edge_case

    portions = arange(1, count - 1, dtype=float) / (count - 1)
    if east_west:
        latitudes = full_like(portions, fill_value=lat1, dtype=float)
        longitudes = lon1 + portions * delta_lon
    else:
        _, latitudes, _ = geod.fwd(
            lons=zeros_like(portions, dtype=float),
            lats=full_like(portions, fill_value=lat1, dtype=float),
            az=full_like(portions, fill_value=meridian_azimuth, dtype=float),
            dist=abs(north) * portions)
        longitudes = lon1 + degrees(
            (isometric_latitude(latitudes, eccentricity) - psi1) *
            sin_azi / cos_azi)
    return _fill_coordinates(
        longitudes=longitudes, latitudes=latitudes, edge_case=edge_case)
# End loxodrome_fwd function


def great_elliptic_inv(geod: 'Geod', *, lon1: float, lat1: float,
                       lon2: float, lat2: float, count: int) -> 'ndarray':
    """
    Return longitude / latitude at uniform central-angle intervals along a
    great ellipse (great circle). The great ellipse is the intersection of the
    ellipsoid with the plane through the Earth's center and both endpoint
    ECEF positions. Input coordinates are in decimal degrees.  Minimum count
    is 2 (just returns the endpoints).
    """
    is_valid, data, edge_case = _get_path_info(
        geod, lon1=lon1, lat1=lat1, lon2=lon2, lat2=lat2, count=count)
    if not is_valid:
        return edge_case
    es, semi_major, flattening, first, last, _ = data
    first_direction = first / sqrt(dot(first, first))
    last_direction = last / sqrt(dot(last, last))
    along_first = dot(last_direction, first_direction)
    in_plane = last_direction - along_first * first_direction
    in_plane_length = sqrt(dot(in_plane, in_plane))
    if in_plane_length < 1e-14:
        if along_first <= 0:
            warn('antipodal endpoints do not define a unique great ellipse',
                 category=GeodeticPathWarning,
                 skip_file_prefixes=SKIP_FILE_PREFIXES)
        return edge_case
    angles = atan2(in_plane_length, along_first) * (
            arange(1, count - 1, dtype=float) / (count - 1))
    directions = (cos(angles)[:, None] * first_direction +
                  sin(angles)[:, None] * (in_plane / in_plane_length))
    xd, yd, zd = directions.T
    scale = sqrt((xd / semi_major) ** 2 + (yd / semi_major) ** 2 +
                 (zd / (semi_major * (1. - flattening))) ** 2)
    xyz = (directions / scale[:, None])
    return _solve_for_latitude(
        semi_major=semi_major, es=es, xyz=xyz, edge_case=edge_case)
# End great_elliptic_inv function


def great_elliptic_fwd(geod: 'Geod', *, lon1: float, lat1: float,
                       azi1: float, distance: float, count: int) -> 'ndarray':
    """
    Return longitude / latitude at uniform distance intervals along a great
    ellipse. The great ellipse is the intersection of the ellipsoid with the
    plane through the Earth's center, the starting point, and the initial
    direction. Input coordinates are in decimal degrees, azimuth in degrees,
    and distance in metres. Minimum count is 2 (just returns the endpoints).
    """
    (azimuth, es, first, flattening, latitude, longitude,
     semi_major) = _get_params_and_first(
        geod=geod, lon1=lon1, lat1=lat1, azi1=azi1)
    first_direction = first / sqrt(dot(first, first))
    initial_direction, second_axis = _get_initial_and_second(
        longitude=longitude, latitude=latitude, azimuth=azimuth,
        first_direction=first_direction)

    center, direction_a, direction_b, axis_a, axis_b = _get_ellipse_parameters(
        origin=zeros_like(first), normal=first_direction,
        second_axis=second_axis, semi_major=semi_major,
        flattening=flattening)
    direction, end_angle, start_angle = _get_direction_and_angles(
        axis_a=axis_a, axis_b=axis_b, first=first, center=center,
        initial_direction=initial_direction, direction_a=direction_a,
        direction_b=direction_b, distance=distance)
    end_xyz = (axis_a * cos(end_angle) * direction_a +
               axis_b * sin(end_angle) * direction_b)
    end_lon = degrees(atan2(end_xyz[1], end_xyz[0]))
    end_horizontal = hypot(end_xyz[0], end_xyz[1])
    end_lat = atan2(end_xyz[2], end_horizontal * (1. - es))
    for _ in range(10):
        sin_lat = sin(end_lat)
        prime_vertical = semi_major / sqrt(1 - es * sin_lat ** 2)
        next_lat = atan2(end_xyz[2] + es * prime_vertical * sin_lat,
                         end_horizontal)
        if abs(next_lat - end_lat) < 1e-15:
            end_lat = next_lat
            break
        end_lat = next_lat
    edge_case = _rationalize_longitudes(
        array([(lon1, lat1), (end_lon, degrees(end_lat))], dtype=float))
    if count <= 2:
        return edge_case

    angles = _angles_at_distances(
        axis_a=axis_a, axis_b=axis_b, start_angle=start_angle,
        direction=direction,
        travelled=distance * arange(1, count - 1) / (count - 1))
    xyz = (axis_a * cos(angles)[:, None] * direction_a +
           axis_b * sin(angles)[:, None] * direction_b)
    return _solve_for_latitude(
        semi_major=semi_major, es=es, xyz=xyz, edge_case=edge_case)
# End great_elliptic_fwd function


def normal_section_inv(geod: 'Geod', *, lon1: float, lat1: float,
                       lon2: float, lat2: float, count: int) -> 'ndarray':
    """
    Return points at uniform ellipse-angle intervals along the shorter
    normal section. Input coordinates are in decimal degrees.  Minimum count
    is 2 (just returns the endpoints).
    """
    is_valid, data, edge_case = _get_path_info(
        geod, lon1=lon1, lat1=lat1, lon2=lon2, lat2=lat2, count=count)
    if not is_valid:
        return edge_case
    es, semi_major, flattening, first, last, difference = data
    is_valid, normal, second_axis = _get_normal_section_axes(
        difference, lon1=lon1, lat1=lat1)
    if not is_valid:
        return edge_case
    center, direction_a, direction_b, axis_a, axis_b = _get_ellipse_parameters(
        origin=first, normal=normal, second_axis=second_axis,
        semi_major=semi_major, flattening=flattening)

    start_angle = _get_angle(
        first, center=center, direction_a=direction_a, direction_b=direction_b,
        axis_a=axis_a, axis_b=axis_b)
    end_angle = _get_angle(
        last, center=center, direction_a=direction_a, direction_b=direction_b,
        axis_a=axis_a, axis_b=axis_b)
    direction, span = _get_shorter_arc(
        axis_a, axis_b=axis_b, start_angle=start_angle, end_angle=end_angle)

    angles = start_angle + direction * span * arange(1, count - 1) / (count - 1)
    coords = (center + (axis_a * cos(angles))[:, None] * direction_a + (
            axis_b * sin(angles))[:, None] * direction_b)
    x = coords[:, 0]
    y = coords[:, 1]
    z = coords[:, 2]
    return _fill_coordinates(
        longitudes=degrees(atan2(y, x)),
        latitudes=degrees(atan2(z, (1 - es) * hypot(x, y))),
        edge_case=edge_case)
# End normal_section_inv function


def normal_section_fwd(geod: 'Geod', *, lon1: float, lat1: float,
                       azi1: float, distance: float, count: int) -> 'ndarray':
    """
    Return longitude / latitude at uniform distance intervals along the
    normal section. Input coordinates are in decimal degrees, azimuth in
    degrees, and distance in metres. Minimum count is 2 (just returns the
    endpoints).
    """
    (azimuth, es, first, flattening, latitude, longitude,
     semi_major) = _get_params_and_first(
        geod=geod, lon1=lon1, lat1=lat1, azi1=azi1)
    normal = array([cos(latitude) * cos(longitude),
                    cos(latitude) * sin(longitude), sin(latitude)], dtype=float)
    initial_direction, second_axis = _get_initial_and_second(
        longitude=longitude, latitude=latitude, azimuth=azimuth,
        first_direction=normal)
    center, direction_a, direction_b, axis_a, axis_b = _get_ellipse_parameters(
        origin=first, normal=normal, second_axis=second_axis,
        semi_major=semi_major, flattening=flattening)
    direction, end_angle, start_angle = _get_direction_and_angles(
        axis_a=axis_a, axis_b=axis_b, first=first, center=center,
        initial_direction=initial_direction, direction_a=direction_a,
        direction_b=direction_b, distance=distance)
    x, y, z = (center + axis_a * cos(end_angle) * direction_a +
               axis_b * sin(end_angle) * direction_b)
    end_horizontal = hypot(x, y)
    end_lat = atan2(z, end_horizontal * (1. - es))
    for _ in range(10):
        sin_lat = sin(end_lat)
        prime_vertical = semi_major / sqrt(1 - es * sin_lat ** 2)
        next_lat = atan2(z + es * prime_vertical * sin_lat,
                         end_horizontal)
        if abs(next_lat - end_lat) < 1e-15:
            end_lat = next_lat
            break
        end_lat = next_lat
    lon2 = degrees(atan2(y, x))
    lat2 = degrees(end_lat)
    edge_case = _rationalize_longitudes(
        array([(lon1, lat1), (lon2, lat2)], dtype=float))
    if count <= 2:
        return edge_case

    angles = _angles_at_distances(
        axis_a=axis_a, axis_b=axis_b, start_angle=start_angle,
        direction=direction,
        travelled=distance * arange(1, count - 1) / (count - 1))
    xyz = (center + axis_a * cos(angles)[:, None] * direction_a +
           axis_b * sin(angles)[:, None] * direction_b)
    return _solve_for_latitude(
        semi_major=semi_major, es=es, xyz=xyz, edge_case=edge_case)
# End normal_section_fwd function


def _get_direction_and_angles(axis_a: float, axis_b: float, first: 'ndarray',
                              center: 'ndarray', initial_direction: 'ndarray',
                              direction_a: 'ndarray', direction_b: 'ndarray',
                              distance: float) -> tuple[float, float, float]:
    """
    Get Direction and Start and End Angles
    """
    start_angle = _get_angle(
        first, center=center, direction_a=direction_a, direction_b=direction_b,
        axis_a=axis_a, axis_b=axis_b)
    ellipse_tangent = (-axis_a * sin(start_angle) * direction_a +
                       axis_b * cos(start_angle) * direction_b)
    direction = 1 if dot(ellipse_tangent, initial_direction) >= 0 else -1
    if distance < 0:
        direction *= -1
    end_angle = _angle_at_distance(
        axis_a=axis_a, axis_b=axis_b, start_angle=start_angle,
        direction=direction, travelled=distance)
    return direction, end_angle, start_angle
# End _get_direction_and_angles function


def _angle_at_distance(axis_a: float, axis_b: float, start_angle: float,
                       direction: float, travelled: float) -> float:
    """
    Calculate Angle at a Distance
    """
    circumference = abs(_get_arc_length(
        axis_a, axis_b=axis_b, start=start_angle,
        end=start_angle + 2 * pi))
    remainder = abs(travelled) % circumference
    if remainder < 1e-9:
        return start_angle
    lower = 0.
    upper = 2 * pi
    for _ in range(50):
        offset = (lower + upper) / 2
        arc_length = abs(_get_arc_length(
            axis_a, axis_b=axis_b, start=start_angle,
            end=start_angle + direction * offset))
        if arc_length < remainder:
            lower = offset
        else:
            upper = offset
        if upper - lower < 1e-14:
            break
    return start_angle + direction * (lower + upper) / 2
# End _angle_at_distance function


def _angles_at_distances(axis_a: float, axis_b: float, start_angle: float,
                         direction: float, travelled: 'ndarray') -> 'ndarray':
    """
    Calculate angles at an array of distances
    """
    travelled = asarray(travelled, dtype=float)
    circumference = abs(_get_arc_length(
        axis_a, axis_b=axis_b, start=start_angle,
        end=start_angle + 2 * pi))
    shape = travelled.shape
    remainder = (abs(travelled) % circumference).reshape(-1)
    lower = zeros_like(remainder, dtype=float)
    upper = full_like(remainder, 2 * pi, dtype=float)
    active = remainder >= 1e-9
    for _ in range(50):
        if not active.any():
            break
        indices = active.nonzero()[0]
        offset = (lower[indices] + upper[indices]) / 2
        arc_lengths = abs(_get_arc_lengths(
            axis_a, axis_b=axis_b, start=start_angle,
            end=start_angle + direction * offset))
        less_than_remainder = arc_lengths < remainder[indices]
        lower[indices] = where(
            less_than_remainder, offset, lower[indices])
        upper[indices] = where(
            less_than_remainder, upper[indices], offset)
        active[indices] = upper[indices] - lower[indices] >= 1e-14
    angles = start_angle + direction * (lower + upper) / 2
    return where(remainder < 1e-9, start_angle, angles).reshape(shape)
# End _angles_at_distances function


def _get_initial_and_second(longitude: float, latitude: float, azimuth: float,
                            first_direction: 'ndarray') \
        -> tuple['ndarray', 'ndarray']:
    """
    Get Initial Direction and Second Axis
    """
    east = array([-sin(longitude), cos(longitude), 0.], dtype=float)
    north = array([-sin(latitude) * cos(longitude),
                   -sin(latitude) * sin(longitude), cos(latitude)], dtype=float)
    initial_direction = cos(azimuth) * north + sin(azimuth) * east
    second_axis = initial_direction - dot(
        initial_direction, first_direction) * first_direction
    second_axis /= sqrt(dot(second_axis, second_axis))
    return initial_direction, second_axis
# End _get_initial_and_second function


def _get_params_and_first(geod: 'Geod', lon1: float, lat1: float, azi1: float) \
        -> tuple[float, float, 'ndarray', float, float, float, float]:
    """
    Get Geod parameters and first point in ECEF coordinates, perform conversions
    """
    es = geod.es
    semi_major = geod.a
    flattening = geod.f
    longitude = radians(lon1)
    latitude = radians(lat1)
    azimuth = radians(azi1)
    first = to_ecef(a=semi_major, es=es, lon=lon1, lat=lat1)
    return azimuth, es, first, flattening, latitude, longitude, semi_major
# End _get_params_and_first function


def _get_arc_length(axis_a: float, axis_b: float,
                    start: float, end: float) -> float:
    """
    Return the ellipse arc length between two parameter angles.

    axis_a and axis_b are the ellipse's semi-axis lengths, and the interval
    from start to end is integrated using adaptive Simpson's rule.
    """
    if start == end:
        return 0.
    tolerance = max(1e-9, abs(end - start) * max(axis_a, axis_b) * 1e-13)
    sample_count = 2
    step = (end - start) / sample_count
    parameters = start + step * arange(sample_count + 1)
    speeds = sqrt((axis_a * sin(parameters)) ** 2 + (
            axis_b * cos(parameters)) ** 2)
    current = step / 3 * (speeds[0] + speeds[-1] + 4 * speeds[1])
    previous_odd_sum = speeds[1]
    for _ in range(19):
        sample_count *= 2
        step = (end - start) / sample_count
        parameters = start + step * arange(1, sample_count, 2)
        speeds = sqrt((axis_a * sin(parameters)) ** 2 + (
                axis_b * cos(parameters)) ** 2)
        odd_sum = speeds.sum()
        refined = current / 2 + step / 3 * (
                4 * odd_sum - 2 * previous_odd_sum)
        difference = refined - current
        if abs(difference) <= 15 * tolerance:
            return refined + difference / 15
        current = refined
        previous_odd_sum = odd_sum
    return current
# End _get_arc_length function


def _get_arc_lengths(axis_a: float, axis_b: float,
                     start: 'ndarray', end: 'ndarray') -> 'ndarray':
    """
    Return ellipse arc lengths between parameter angle arrays.

    axis_a and axis_b are the ellipse's semi-axis lengths. Each interval is
    integrated using adaptive Simpson's rule.
    """
    starts, ends = broadcast_arrays(
        asarray(start, dtype=float), asarray(end, dtype=float))
    shape = starts.shape
    intervals = (ends - starts).reshape(-1)
    starts = starts.reshape(-1)
    result = zeros_like(intervals, dtype=float)
    active = intervals != 0
    if not active.any():
        return result.reshape(shape)

    tolerance = maximum(
        1e-9, abs(intervals) * max(axis_a, axis_b) * 1e-13)
    sample_count = 2
    step = intervals / sample_count
    parameters = starts[:, None] + step[:, None] * arange(sample_count + 1)
    speeds = sqrt((axis_a * sin(parameters)) ** 2 + (
            axis_b * cos(parameters)) ** 2)
    current = step / 3 * (
        speeds[:, 0] + speeds[:, -1] + 4 * speeds[:, 1])
    previous_odd_sum = speeds[:, 1]
    result[active] = current[active]
    for _ in range(19):
        indices = active.nonzero()[0]
        if not len(indices):
            break
        sample_count *= 2
        step = intervals[indices] / sample_count
        parameters = starts[indices, None] + step[:, None] * arange(
            1, sample_count, 2)
        speeds = sqrt((axis_a * sin(parameters)) ** 2 + (
                axis_b * cos(parameters)) ** 2)
        odd_sum = speeds.sum(axis=1)
        refined = current[indices] / 2 + step / 3 * (
            4 * odd_sum - 2 * previous_odd_sum[indices])
        difference = refined - current[indices]
        converged = abs(difference) <= 15 * tolerance[indices]
        result[indices] = where(
            converged, refined + difference / 15, refined)
        current[indices] = refined
        previous_odd_sum[indices] = odd_sum
        active[indices[converged]] = False
    return result.reshape(shape)
# End _get_arc_lengths function


def _get_angle(point: 'ndarray', center: 'ndarray',
               direction_a: 'ndarray', direction_b: 'ndarray', axis_a: float,
               axis_b: float) -> float:
    """
    Return the ellipse parameter angle of a point relative to its center.

    The point's projections onto the ellipse directions are normalized by
    their respective semi-axis lengths before calculating the angle.
    """
    offset = point - center
    x = dot(offset, direction_a) / axis_a
    y = dot(offset, direction_b) / axis_b
    return atan2(y, x)
# End _get_angle function


def _get_ellipse_parameters(origin: 'ndarray', normal: 'ndarray',
                            second_axis: 'ndarray', semi_major: float,
                            flattening: float) \
        -> tuple['ndarray', 'ndarray', 'ndarray', float, float]:
    """
    Calculate ellipse parameters for an ellipsoid-plane intersection.

    The ellipsoid is defined by semi_major and flattening. origin
    is the plane origin in ECEF coordinates, and normal and
    second_axis are perpendicular unit vectors spanning the plane.

    Returns center, direction_a, direction_b, axis_a, axis_b where the center
    and directions are in ECEF coordinates, and each radius corresponds to its
    respective direction.
    """
    q = array([1 / semi_major ** 2, 1 / semi_major ** 2,
               1 / (semi_major * (1 - flattening)) ** 2], dtype=float)

    a = (q * normal ** 2).sum()
    b = (q * normal * second_axis).sum()
    c = (q * second_axis ** 2).sum()
    d = (q * origin * normal).sum()
    e = (q * origin * second_axis).sum()
    f = (q * origin ** 2).sum() - 1

    determinant = a * c - b * b
    center_a = (b * e - c * d) / determinant
    center_b = (b * d - a * e) / determinant
    center_value = f + d * center_a + e * center_b

    eigenvalue_difference = sqrt((a - c) ** 2 + 4 * b * b)
    eigenvalue_a = (a + c + eigenvalue_difference) / 2
    eigenvalue_b = (a + c - eigenvalue_difference) / 2
    angle = atan2(2 * b, a - c) / 2

    cos_angle = cos(angle)
    sin_angle = sin(angle)
    direction_a = cos_angle * normal + sin_angle * second_axis
    direction_b = -sin_angle * normal + cos_angle * second_axis
    axis_a = sqrt(-center_value / eigenvalue_a)
    axis_b = sqrt(-center_value / eigenvalue_b)
    center = origin + center_a * normal + center_b * second_axis
    return center, direction_a, direction_b, axis_a, axis_b
# End _get_ellipse_parameters function


def _get_normal_section_axes(difference: 'ndarray', lon1: float, lat1: float) \
        -> tuple[bool, 'ndarray', 'ndarray']:
    """
    Calculate the normal and second axis defining a normal-section plane.

    The normal is perpendicular to the ellipsoid at the first endpoint, and
    the second axis is the normalized projection of the endpoint difference
    into that plane.
    """
    longitude = radians(lon1)
    latitude = radians(lat1)
    normal = array([cos(latitude) * cos(longitude),
                    cos(latitude) * sin(longitude),
                    sin(latitude)], dtype=float)
    normal_component = dot(difference, normal)
    in_plane = difference - normal_component * normal
    in_plane_length = sqrt(dot(in_plane, in_plane))
    if in_plane_length < 1e-8:
        warn('start and end do not define a unique normal section',
             category=GeodeticPathWarning,
             skip_file_prefixes=SKIP_FILE_PREFIXES)
        return False, array([], dtype=float), array([], dtype=float)
    second_axis = in_plane / in_plane_length
    return True, normal, second_axis
# End _get_normal_section_axes function


def _get_shorter_arc(axis_a: float, axis_b: float, start_angle: float,
                     end_angle: float) -> tuple[int, float]:
    """
    Return the direction and angular span of the shorter ellipse arc.

    The direction is 1 for increasing angles and -1 for decreasing angles.
    """
    forward = (end_angle - start_angle) % (2 * pi)
    backward = 2 * pi - forward
    forward_length = _get_arc_length(
        axis_a, axis_b=axis_b, start=start_angle, end=start_angle + forward)
    backward_length = _get_arc_length(
        axis_a, axis_b=axis_b, start=start_angle - backward, end=start_angle)
    if forward_length <= backward_length:
        return 1, forward
    return -1, backward
# End _get_shorter_arc function


def _fill_coordinates(*, longitudes: 'ndarray', latitudes: 'ndarray',
                      edge_case: 'ndarray',
                      rationalize: bool = True) -> 'ndarray':
    """
    Build up array of Longitude and Latitude in Degrees
    """
    xy = full((len(latitudes) + len(edge_case), 2), fill_value=nan, dtype=float)
    xy[0] = edge_case[0]
    xy[1:-1][:, 0] = longitudes
    xy[1:-1][:, 1] = latitudes
    xy[-1] = edge_case[-1]
    if rationalize:
        return _rationalize_longitudes(xy)
    return xy
# End _fill_coordinates function


def _rationalize_longitudes(xy: 'ndarray') -> 'ndarray':
    """
    Rationalize Longitudes to be between -180 and 180
    """
    xy[:, 0] = (xy[:, 0] + 180) % 360 - 180
    return xy
# End _rationalize_longitudes function


def _get_path_info(geod: 'Geod', *, lon1: float, lat1: float,
                   lon2: float, lat2: float, count: int) \
        -> tuple[bool, tuple[float, float, float,
                             'ndarray', 'ndarray', 'ndarray'], 'ndarray']:
    """
    Return the endpoint coordinates and info for interpolating a geodetic path
    """
    edge_case = _rationalize_longitudes(
        array([(lon1, lat1), (lon2, lat2)], dtype=float))
    bogus = False, (), edge_case
    if count <= 2:
        return bogus
    es = geod.es
    semi_major = geod.a
    flattening = geod.f
    first = to_ecef(a=semi_major, es=es, lon=lon1, lat=lat1)
    last = to_ecef(a=semi_major, es=es, lon=lon2, lat=lat2)
    difference = last - first
    if sqrt(dot(difference, difference)) < 1e-8:
        return bogus
    return (True, (es, semi_major, flattening, first, last, difference),
            edge_case)
# End _get_path_info function


def _solve_for_latitude(semi_major: float, es: float, xyz: 'ndarray',
                        edge_case: 'ndarray') -> 'ndarray':
    """
    Solve for Latitudes
    """
    x, y, z = xyz.T
    horizontal = hypot(x, y)
    latitudes = atan2(z, horizontal * (1. - es))
    for _ in range(10):
        sin_lat = sin(latitudes)
        prime_vertical = semi_major / sqrt(1 - es * sin_lat ** 2)
        next_latitudes = atan2(z + es * prime_vertical * sin_lat, horizontal)
        if (abs(next_latitudes - latitudes) < 1e-15).all():
            latitudes = next_latitudes
            break
        latitudes = next_latitudes
    return _fill_coordinates(
        longitudes=degrees(atan2(y, x)), latitudes=degrees(latitudes),
        edge_case=edge_case)
# End _solve_for_latitude function


def _build_paths(coords: 'ndarray', begin: int, end: int, geod: 'Geod',
                 distance: float, pather: Callable) -> list:
    """
    Build Paths
    """
    paths = []
    coordinates = coords[begin:end]
    for (lon1, lat1), (lon2, lat2) in zip(
            coordinates[:-1], coordinates[1:]):
        count = estimate_count(
            geod, distance=distance, lon1=lon1, lat1=lat1,
            lon2=lon2, lat2=lat2)
        paths.extend(
            pather(geod, lon1=lon1, lat1=lat1, lon2=lon2, lat2=lat2,
                   count=count))
    return paths
# End _build_paths function


def densify_linestrings(geoms: 'ndarray', *, geod: 'Geod', distance: float,
                        path_option: GeodeticPathOption) -> 'ndarray':
    """
    Densify LineStrings
    """
    if not len(geoms):
        return geoms
    densified = []
    pather = GEOMETRY_PATH_INVERSE[path_option]
    coords, ids = get_coords_and_slices(geoms, include_z=False, include_m=False)
    for begin, end in zip(ids[:-1], ids[1:]):
        paths = _build_paths(
            coords, begin=begin, end=end, geod=geod,
            distance=distance, pather=pather)
        if not paths:
            continue
        densified.append(LineString(paths))
    return asarray(densified, dtype=object)
# End densify_linestrings function


def densify_multi_linestrings(geoms: 'ndarray', *, geod: 'Geod', distance: float,
                              path_option: GeodeticPathOption) -> 'ndarray':
    """
    Densify MultiLineStrings
    """
    if not len(geoms):
        return geoms
    densified = []
    for geom in geoms:
        lines = densify_linestrings(
            get_geoms(geom), geod=geod, distance=distance,
            path_option=path_option)
        if not len(lines):
            continue
        densified.append(MultiLineString(lines.tolist()))
    return asarray(densified, dtype=object)
# End densify_multi_linestrings function


def densify_polygons(geoms: 'ndarray', *, geod: 'Geod', distance: float,
                     path_option: GeodeticPathOption) -> 'ndarray':
    """
    Densify Polygons
    """
    if not len(geoms):
        return geoms
    parts = []
    densified = []
    pather = GEOMETRY_PATH_INVERSE[path_option]
    for geom in geoms:
        coords, ids = get_coords_and_slices(
            get_rings(geom), include_z=False, include_m=False)
        for begin, end in zip(ids[:-1], ids[1:]):
            paths = _build_paths(
                coords=coords, begin=begin, end=end, geod=geod,
                distance=distance, pather=pather)
            if paths:
                parts.append(paths)
        if not parts:
            continue
        shell, *holes = parts
        densified.append(Polygon(shell, holes=holes))
        parts.clear()
    return asarray(densified, dtype=object)
# End densify_polygons function


def densify_multi_polygons(geoms: 'ndarray', *, geod: 'Geod', distance: float,
                           path_option: GeodeticPathOption) -> 'ndarray':
    """
    Densify MultiPolygons
    """
    if not len(geoms):
        return geoms
    densified = []
    for geom in geoms:
        lines = densify_polygons(
            get_geoms(geom), geod=geod, distance=distance,
            path_option=path_option)
        if not len(lines):
            continue
        densified.append(MultiPolygon(lines))
    return asarray(densified, dtype=object)
# End densify_multi_polygons function


GEOMETRY_PATH_INVERSE: dict[GeodeticPathOption, Callable] = {
    GeodeticPathOption.GEODESIC: geodesic_inv,
    GeodeticPathOption.GREAT_CIRCLE: great_elliptic_inv,
    GeodeticPathOption.GREAT_ELLIPTIC: great_elliptic_inv,
    GeodeticPathOption.LOXODROME: loxodrome_inv,
    GeodeticPathOption.RHUMB_LINE: loxodrome_inv,
    GeodeticPathOption.NORMAL_SECTION: normal_section_inv,
}


GEOMETRY_PATH_FORWARD: dict[BearingPathOption, Callable] = {
    BearingPathOption.GEODESIC: geodesic_fwd,
    BearingPathOption.GREAT_CIRCLE: great_elliptic_fwd,
    BearingPathOption.GREAT_ELLIPTIC: great_elliptic_fwd,
    BearingPathOption.LOXODROME: loxodrome_fwd,
    BearingPathOption.RHUMB_LINE: loxodrome_fwd,
    BearingPathOption.NORMAL_SECTION: normal_section_fwd,
    BearingPathOption.PLANAR: planar_fwd,
}


GEOMETRY_DENSIFY: dict[ShapeType, Callable] = {
    ShapeType.linestring: densify_linestrings,
    ShapeType.multi_linestring: densify_multi_linestrings,
    ShapeType.polygon: densify_polygons,
    ShapeType.multi_polygon: densify_multi_polygons,
}


if __name__ == '__main__':  # pragma: no cover
    pass
