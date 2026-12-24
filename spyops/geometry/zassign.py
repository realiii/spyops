# -*- coding: utf-8 -*-
"""
Assign Z
"""


from typing import Callable, TYPE_CHECKING

from fudgeo.enumeration import ShapeType
from shapely import get_rings
from shapely.coordinates import get_coordinates
from shapely.io import from_wkb

from spyops.geometry.lookup import FUDGEO_GEOMETRY_LOOKUP
from spyops.geometry.util import get_coords_and_slices, get_geoms
from spyops.shared.constant import SRS_ID_WKB


if TYPE_CHECKING:  # pragma: no cover
    from numpy import ndarray


def _assign_zs(coords: 'ndarray', *, ids: tuple[int, ...],
               zs: 'ndarray') -> None:
    """
    Assign Z values
    """
    for begin, end, z in zip(ids[:-1], ids[1:], zs):
        coords[begin:end][:, 2] = z
# End _assign_zs function


def assign_points(geoms: 'ndarray', *, zs: 'ndarray', has_m: bool) -> 'ndarray':
    """
    Assign Z values to Points
    """
    has_z = True
    cls = FUDGEO_GEOMETRY_LOOKUP[ShapeType.point][has_z, has_m]
    coords = get_coordinates(geoms, include_z=has_z, include_m=has_m)
    coords[:, 2] = zs
    return from_wkb([cls.from_tuple(values, srs_id=SRS_ID_WKB).wkb 
                     for values in coords])
# End assign_points function


def assign_multi_points(geoms: 'ndarray', *, zs: 'ndarray',
                        has_m: bool) -> 'ndarray':
    """
    Assign Z values to MultiPoints
    """
    return _assign_linear(
        geoms=geoms, zs=zs, has_m=has_m, geom_type=ShapeType.multi_point)
# End assign_multi_points function


def assign_linestrings(geoms: 'ndarray', *, zs: 'ndarray',
                       has_m: bool) -> 'ndarray':
    """
    Assign Z values to LineStrings
    """
    return _assign_linear(
        geoms=geoms, zs=zs, has_m=has_m, geom_type=ShapeType.linestring)
# End assign_linestrings function


def assign_multi_linestrings(geoms: 'ndarray', *, zs: 'ndarray', 
                             has_m: bool) -> 'ndarray':
    """
    Assign Z values to MultiLineStrings
    """
    return _assign_groups(
        geoms=geoms, zs=zs, has_m=has_m, geom_type=ShapeType.multi_linestring,
        getter=get_geoms)
# End assign_multi_linestrings function


def assign_polygons(geoms: 'ndarray', *, zs: 'ndarray',
                    has_m: bool) -> 'ndarray':
    """
    Assign Z values to Polygons
    """
    return _assign_groups(
        geoms=geoms, zs=zs, has_m=has_m, geom_type=ShapeType.polygon,
        getter=get_rings)
# End assign_polygons function


def assign_multi_polygons(geoms: 'ndarray', *, zs: 'ndarray',
                          has_m: bool) -> 'ndarray':
    """
    Assign Z values to MultiPolygons
    """
    has_z = True
    converted = []
    cls = FUDGEO_GEOMETRY_LOOKUP[ShapeType.multi_polygon][has_z, has_m]
    for geom in geoms:
        poly_coords = []
        for part in get_geoms(geom):
            coords, ids = get_coords_and_slices(
                get_rings(part), include_z=has_z, include_m=has_m)
            _assign_zs(coords, ids=ids, zs=zs)
            poly_coords.append([coords[b:e] for b, e in zip(ids[:-1], ids[1:])])
        converted.append(cls(poly_coords, srs_id=SRS_ID_WKB).wkb)
    return from_wkb(converted)
# End assign_multi_polygons function


def _assign_linear(geoms: 'ndarray', zs: 'ndarray', has_m: bool,
                   geom_type: str) -> 'ndarray':
    """
    Assign Z values to linear-like geometries
    """
    has_z = True
    cls = FUDGEO_GEOMETRY_LOOKUP[geom_type][has_z, has_m]
    coords, ids = get_coords_and_slices(geoms, include_z=has_z, include_m=has_m)
    _assign_zs(coords, ids=ids, zs=zs)
    return from_wkb([cls(coords[b:e], srs_id=SRS_ID_WKB).wkb
                     for b, e in zip(ids[:-1], ids[1:])])
# End _assign_linear function


def _assign_groups(geoms: 'ndarray', *, zs: 'ndarray', has_m: bool,
                   geom_type: str, getter: Callable) -> 'ndarray':
    """
    Assign Z values to Groups of Geometries
    """
    has_z = True
    converted = []
    cls = FUDGEO_GEOMETRY_LOOKUP[geom_type][has_z, has_m]
    for geom in geoms:
        coords, ids = get_coords_and_slices(
            getter(geom), include_z=has_z, include_m=has_m)
        _assign_zs(coords, ids=ids, zs=zs)
        converted.append(cls([coords[b:e] for b, e in
                              zip(ids[:-1], ids[1:])], srs_id=SRS_ID_WKB).wkb)
    return from_wkb(converted)
# End _assign_groups function


GEOMETRY_ASSIGN_Z: dict[str, Callable] = {
    ShapeType.point: assign_points,
    ShapeType.multi_point: assign_multi_points,
    ShapeType.linestring: assign_linestrings,
    ShapeType.multi_linestring: assign_multi_linestrings,
    ShapeType.polygon: assign_polygons,
    ShapeType.multi_polygon: assign_multi_polygons,
}


if __name__ == '__main__':  # pragma: no cover
    pass
