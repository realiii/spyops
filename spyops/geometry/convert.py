# -*- coding: utf-8 -*-
"""
Convert Geometry
"""


from typing import Callable, TYPE_CHECKING, Union

from fudgeo.enumeration import ShapeType
from numpy import isnan
from shapely import get_rings, MultiLineString
from shapely.constructive import boundary
from shapely.coordinates import get_coordinates
from shapely.io import from_wkb

from spyops.environment import ANALYSIS_SETTINGS
from spyops.geometry.lookup import FUDGEO_GEOMETRY_LOOKUP
from spyops.geometry.util import get_coords_and_slices, get_geoms
from spyops.shared.enumeration import OutputTypeOption
from spyops.shared.field import (
    GEOM_TYPE_LINES, GEOM_TYPE_POINTS, GEOM_TYPE_POLYGONS)
from spyops.shared.keywords import GEOMS_ATTR
from spyops.shared.util import nada


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass
    from numpy import ndarray
    from shapely import LineString, MultiPolygon, Polygon


def get_geometry_converters(source: 'FeatureClass', operator: 'FeatureClass',
                            output_type_option: OutputTypeOption) \
        -> tuple[Callable, Callable]:
    """
    Get Geometry Converters based on Source and Operator Shape Types and
    the requested output type option.
    """
    convert_src, convert_op = _use_boundary_factory(
        source.shape_type, operator_shape_type=operator.shape_type,
        output_type_option=output_type_option)
    src_converter = op_converter = nada
    if convert_src:
        src_converter = _as_lines
    if convert_op:
        op_converter = _as_lines
    return src_converter, op_converter
# End _use_boundary_factory function


def _as_lines(geoms: 'ndarray') -> 'ndarray':
    """
    Convert Polygons to LineStrings
    """
    # noinspection bad-argument-type
    return boundary(geoms)
# End _as_lines function


def _use_boundary_factory(source_shape_type: ShapeType,
                          operator_shape_type: ShapeType,
                          output_type_option: OutputTypeOption) \
        -> tuple[bool, bool]:
    """
    Factory function to determine if boundary should be used during an overlay
    operation.  Based on output type option and shape types of source and
    operator feature classes.
    """
    if (output_type_option == OutputTypeOption.SAME or
            source_shape_type in GEOM_TYPE_POINTS):
        return False, False
    if (source_shape_type in GEOM_TYPE_POLYGONS and
            operator_shape_type in GEOM_TYPE_POLYGONS):
        return True, True
    if output_type_option == OutputTypeOption.POINT:
        if (source_shape_type in GEOM_TYPE_LINES and
                operator_shape_type in GEOM_TYPE_POLYGONS):
            return False, True
    return False, False
# End get_geometry_converters function


def _update_z_values(coords: 'ndarray', has_z: bool) -> None:
    """
    Update Z Values if necessary
    """
    if not has_z:
        return
    z_value = ANALYSIS_SETTINGS.z_value
    if isnan(z_value):
        return
    z = coords[:, 2]
    z[isnan(z)] = z_value
# End _update_z_values function


def cast_points(geoms: 'ndarray', *, srs_id: int, has_z: bool,
                has_m: bool) -> 'ndarray':
    """
    Cast shapely Points to fudgeo Points adjusting by including or dropping
    Z and M values if necessary.
    """
    cls = FUDGEO_GEOMETRY_LOOKUP[ShapeType.point][has_z, has_m]
    coords = get_coordinates(geoms, include_z=has_z, include_m=has_m)
    _update_z_values(coords, has_z=has_z)
    return from_wkb([cls.from_tuple(values, srs_id=srs_id).wkb
                     for values in coords])
# End cast_points function


def cast_multi_points(geoms: 'ndarray', *, srs_id: int, has_z: bool,
                      has_m: bool) -> 'ndarray':
    """
    Cast shapely MultiPoints to fudgeo MultiPoints adjusting by including or
    dropping Z and M values if necessary.
    """
    return _cast_linear(geoms=geoms, has_z=has_z, has_m=has_m, srs_id=srs_id,
                        geom_type=ShapeType.multi_point)
# End cast_multi_points function


def cast_linestrings(geoms: 'ndarray', *, srs_id: int, has_z: bool,
                     has_m: bool) -> 'ndarray':
    """
    Cast shapely LineStrings to fudgeo LineStrings adjusting by including or
    dropping Z and M values if necessary.
    """
    return _cast_linear(geoms=geoms, has_z=has_z, has_m=has_m, srs_id=srs_id,
                        geom_type=ShapeType.linestring)
# End cast_linestrings function


def cast_multi_linestrings(geoms: 'ndarray', *, srs_id: int, has_z: bool,
                           has_m: bool) -> 'ndarray':
    """
    Cast shapely MultiLineStrings to fudgeo MultiLineStrings adjusting by
    including or dropping Z and M values if necessary.
    """
    return _cast_groups(
        geoms, has_z=has_z, has_m=has_m, srs_id=srs_id,
        geom_type=ShapeType.multi_linestring, getter=get_geoms)
# End cast_multi_linestrings function


def cast_polygons(geoms: 'ndarray', *, srs_id: int, has_z: bool,
                  has_m: bool) -> 'ndarray':
    """
    Cast shapely Polygons to fudgeo Polygons adjusting by including or dropping
    Z and M values if necessary.
    """
    return _cast_groups(
        geoms, has_z=has_z, has_m=has_m, srs_id=srs_id,
        geom_type=ShapeType.polygon, getter=get_rings)
# End cast_polygons function


def cast_multi_polygons(geoms: 'ndarray', *, srs_id: int, has_z: bool,
                        has_m: bool) -> 'ndarray':
    """
    Cast shapely MultiPolygons to fudgeo MultiPolygons adjusting by including or
    dropping Z and M values if necessary.
    """
    converted = []
    cls = FUDGEO_GEOMETRY_LOOKUP[ShapeType.multi_polygon][has_z, has_m]
    for geom in geoms:
        poly_coords = []
        for part in get_geoms(geom):
            coords, ids = get_coords_and_slices(
                get_rings(part), include_z=has_z, include_m=has_m)
            _update_z_values(coords, has_z=has_z)
            poly_coords.append([coords[b:e] for b, e in zip(ids[:-1], ids[1:])])
        converted.append(cls(poly_coords, srs_id=srs_id).wkb)
    return from_wkb(converted)
# End cast_multi_polygons function


def _cast_linear(geoms: 'ndarray', *, has_z: bool, has_m: bool, srs_id: int,
                 geom_type: str) -> 'ndarray':
    """
    Cast Linear Geometry
    """
    cls = FUDGEO_GEOMETRY_LOOKUP[geom_type][has_z, has_m]
    coords, ids = get_coords_and_slices(geoms, include_z=has_z, include_m=has_m)
    _update_z_values(coords, has_z=has_z)
    return from_wkb([cls(coords[b:e], srs_id=srs_id).wkb
                     for b, e in zip(ids[:-1], ids[1:])])
# End _cast_linear function


def _cast_groups(geoms: 'ndarray', *, has_z: bool, has_m: bool, srs_id: int,
                 geom_type: str, getter: Callable) -> 'ndarray':
    """
    Cast Groups of Geometries
    """
    converted = []
    cls = FUDGEO_GEOMETRY_LOOKUP[geom_type][has_z, has_m]
    for geom in geoms:
        coords, ids = get_coords_and_slices(
            getter(geom), include_z=has_z, include_m=has_m)
        _update_z_values(coords, has_z=has_z)
        converted.append(cls([coords[b:e] for b, e in
                              zip(ids[:-1], ids[1:])], srs_id=srs_id).wkb)
    return from_wkb(converted)
# End _cast_groups function


def _polygon_as_multilinestring(geom: Union['Polygon', 'MultiPolygon']) \
        -> MultiLineString:
    """
    Polygon as MultiLineString
    """
    return _line_as_multilinestring(boundary(geom))
# End _polygon_as_multilinestring function


def _line_as_multilinestring(geom: Union['LineString', MultiLineString]) \
        -> MultiLineString:
    """
    LineString as MultiLineString
    """
    if hasattr(geom, GEOMS_ATTR):
        # noinspection bad-return
        return geom
    # noinspection bad-argument-type
    return MultiLineString([geom])
# End _line_as_multilinestring function


GEOMETRY_CAST: dict[str, Callable] = {
    ShapeType.point: cast_points,
    ShapeType.multi_point: cast_multi_points,
    ShapeType.linestring: cast_linestrings,
    ShapeType.multi_linestring: cast_multi_linestrings,
    ShapeType.polygon: cast_polygons,
    ShapeType.multi_polygon: cast_multi_polygons,
}


GEOMETRY_AS_MULTILINE: dict[str, Callable] = {
    ShapeType.linestring: _line_as_multilinestring,
    ShapeType.multi_linestring: _line_as_multilinestring,
    ShapeType.polygon: _polygon_as_multilinestring,
    ShapeType.multi_polygon: _polygon_as_multilinestring,
}


if __name__ == '__main__':  # pragma: no cover
    pass
