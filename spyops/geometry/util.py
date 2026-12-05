# -*- coding: utf-8 -*-
"""
Utility Functions
"""


from math import nan
from typing import Callable, Optional, TYPE_CHECKING, Union

from bottleneck import nanmean, nansum
from fudgeo.enumeration import OnInvalid
from numpy import (
    array, asarray, copysign, cross, cumsum, diff, hypot, interp, isfinite,
    ones, ones_like, zeros_like)
from numpy.linalg import norm
from shapely import force_2d, force_3d
from shapely.coordinates import get_coordinates
from shapely.io import from_wkb
from shapely.predicates import is_empty, is_valid

from spyops.geometry.enumeration import DimensionOption
from spyops.shared.hint import VALUES
from spyops.shared.keywords import GEOMS_ATTR
from spyops.shared.util import find_slice_indexes, is_empty_or_none


if TYPE_CHECKING:  # pragma: no cover
    from numpy import ndarray
    from shapely import LinearRing, Polygon
    from shapely.geometry.base import (
        BaseMultipartGeometry, BaseGeometry, GeometrySequence)


def get_geoms(geom: 'BaseMultipartGeometry') -> 'GeometrySequence':
    """
    Get Geometries
    """
    return getattr(geom, GEOMS_ATTR)
# End get_geoms function


def get_geoms_iter(geom: Union['BaseGeometry', 'BaseMultipartGeometry']) \
        -> Union['GeometrySequence', list['BaseGeometry']]:
    """
    Get Geometries for Iteration
    """
    return getattr(geom, GEOMS_ATTR, [geom])
# End get_geoms_iter function


def filter_features(features: list[tuple]) -> list[tuple]:
    """
    Filter Features, removing empty
    """
    return [feature for feature in features if not feature[0].is_empty]
# End filter_features function


def get_coords_and_slices(geoms: Union['ndarray', 'GeometrySequence', list], *,
                          include_z: bool, include_m: bool) \
        -> tuple['ndarray', tuple[int, ...]]:
    """
    Get Coordinates and Slice Indexes
    """
    # noinspection bad-argument-type
    coordinates, indexes = get_coordinates(
        geoms, include_z=include_z, include_m=include_m, return_index=True)
    ids = find_slice_indexes(indexes)
    return coordinates, ids
# End get_coords_and_slices method


def to_shapely(features: list[tuple], *, transformer: Callable | None,
               option: DimensionOption = DimensionOption.SAME,
               on_invalid: str = 'raise', extent: Optional['Polygon'] = None) \
        -> tuple[list[tuple], 'ndarray']:
    """
    Convert to Shapely Geometry from Fudgeo Geometry, optionally changing
    geometry dimension by forcing to 2D or 3D and/or transforming.

    When a transformer is provided, the geometries are transformed, validity
    checked, and valid geometries (and corresponding features) are returned.

    When an extent is provided, it is used to retain the geometries (and
    features) with which it intersects.  The extent must be in the same
    coordinate reference system as the geometries e.g., the coordinate system
    prior to transformation.
    """
    # noinspection bad-argument-type
    geometries: 'ndarray' = from_wkb(
        [g.wkb for g, *_ in features], on_invalid=on_invalid)
    return _adjust_geometry(
        features=features, geometries=geometries, transformer=transformer,
        option=option, extent=extent)
# End to_shapely function


def adjust_geometry(features: list[tuple], *, transformer: Callable | None,
                    option: DimensionOption = DimensionOption.SAME,
                    extent: Optional['Polygon'] = None) \
        -> tuple[list[tuple], 'ndarray']:
    """
    Convert Features to Geometry Array, optionally changing geometry dimension
    by forcing to 2D or 3D and/or transforming.

    When a transformer is provided, the geometries are transformed, validity
    checked, and valid geometries (and corresponding features) are returned.

    When an extent is provided, it is used to retain the geometries (and
    features) with which it intersects.  The extent must be in the same
    coordinate reference system as the geometries e.g., the coordinate system
    prior to transformation.

    When remove_empty is True, None and empty geometries are removed and
    the corresponding features are also removed.
    """
    geometries: 'ndarray' = asarray([g for g, *_ in features], dtype=object)
    return _adjust_geometry(
        features=features, geometries=geometries, transformer=transformer,
        option=option, extent=extent)
# End adjust_geometry function


def _adjust_geometry(features: list[tuple], geometries: 'ndarray', *,
                     transformer: Callable | None, option: DimensionOption,
                     extent: Optional['Polygon'] = None) \
        -> tuple[list[tuple], 'ndarray']:
    """
    Adjust Geometry
    """
    if extent:
        mask = extent.intersects(geometries)
        geometries = geometries[mask]
        features = [feature for feature, v in zip(features, mask) if v]
    features, geometries = validated_transform(
        transformer, features=features, geometries=geometries)
    if option == DimensionOption.TWO_D:
        geometries = force_2d(geometries)
    elif option == DimensionOption.THREE_D:
        geometries = force_3d(geometries)
    return features, geometries
# End _adjust_geometry function


def validated_transform(transformer: Callable | None, features: list[tuple],
                        geoms: 'ndarray') -> tuple[list[tuple], 'ndarray']:
    """
    Transform Geometries and Filter Invalid
    """
    if not transformer:
        return features, geoms
    geoms = transformer(geoms)
    validity = get_validity(geoms, transformer=transformer)
    features = [feature for feature, v in zip(features, validity) if v]
    return features, geoms[validity]
# End validated_transform function


def get_validity(geoms: 'ndarray', transformer: Callable | None) -> 'ndarray':
    """
    Get Validity, True if geometry is valid and not empty and not None
    """
    if transformer is None:
        return ones(len(geoms), dtype=bool)
    mask_invalid = ~is_valid(geoms)
    return ~(is_empty_or_none(geoms) | mask_invalid)
# End get_validity function


def ring_area_and_centroid(ring: 'LinearRing', has_z: bool, has_m: bool,
                           use_xy_length: bool) -> tuple[float, 'ndarray']:
    """
    Area and centroid of a polygon ring using the fan approach.
    """
    coords = get_coordinates(ring, include_z=True)
    if use_xy_length or not has_z or (
            has_z and not isfinite(coords[:, 2]).all()):
        coords[:, 2] = 0
    if not ring.is_closed:  # pragma: no cover
        coords = array([*coords, coords[0]], dtype=float)
    origin = coords[0]
    firsts = coords[1:-1]
    seconds = coords[2:]
    crosses = cross(firsts - origin, seconds - origin, axis=1)
    areas = copysign(norm(crosses, axis=1) / 2, nansum(crosses, axis=1))
    areas = areas.reshape(-1, 1)
    if not (area := nansum(areas)):
        coords = get_coordinates(ring, include_z=has_z, include_m=has_m)
        return area, nanmean(coords[:-1], axis=0)
    centroid = nansum(areas * ((origin + firsts + seconds) / 3), axis=0) / area
    centroid = array([*centroid, nan], dtype=float)
    if not has_z and not has_m:
        return area, centroid[:2]
    if has_m:
        coords = get_coordinates(ring, include_m=True)
        centroid[-1] = _get_weighted_dimension(coords, areas=areas, area=area)
    if has_z and use_xy_length:
        coords = get_coordinates(ring, include_z=True)
        centroid[-2] = _get_weighted_dimension(coords, areas=areas, area=area)
    return area, centroid[[True, True, has_z, has_m]]
# End ring_area_and_centroid function


def _get_weighted_dimension(coords: 'ndarray', areas: 'ndarray',
                            area: float) -> float:
    """
    Get Weighted Dimension
    """
    values = coords[:, 2]
    origin = values[0]
    firsts = values[1:-1]
    seconds = values[2:]
    return nanmean(nansum(
        areas * ((origin + firsts + seconds) / 3), axis=0) / area)
# End _get_weighted_dimension function


def calculate_segment_lengths(a: VALUES, b: VALUES) -> 'ndarray':
    """
    Calculate Segment Lengths
    """
    lengths = zeros_like(a, dtype=float)
    lengths[1:] = cumsum(hypot(diff(a), diff(b)))
    return lengths
# End calculate_segment_lengths method


def interpolate_zs(*, xs: VALUES, ys: VALUES, zs: VALUES, value: float = 0.,
                   matcher: Callable[[VALUES], 'ndarray'] | None = None) \
        -> VALUES:
    """
    Interpolate Z values
    """
    if not matcher:
        mask = ~isfinite(zs)
    else:
        mask = matcher(zs)
    if not mask.any():
        return zs
    elif mask.all():
        return ones_like(zs, dtype=float) * value
    elif mask.any():
        zs = array(zs, dtype=float)
        lengths = calculate_segment_lengths(xs, ys)
        zs[mask] = interp(lengths[mask], lengths[~mask], zs[~mask])
    return zs
# End interpolate_zs method


if __name__ == '__main__':  # pragma: no cover
    pass
