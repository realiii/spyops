# -*- coding: utf-8 -*-
"""
Validate Geometry
"""


from operator import eq, ge
from typing import Callable, TYPE_CHECKING, Type, Optional, Union

from fudgeo.constant import FETCH_SIZE, SHAPE_TYPE
from fudgeo.enumeration import GeometryOption, ShapeType
from numpy import asarray

from shapely import (
    LineString, MultiLineString, MultiPoint, MultiPolygon, Point, Polygon)

from spyops.geometry.enumeration import DimensionOption
from spyops.geometry.format import to_shapely
from spyops.geometry.util import get_geoms_iter
from spyops.geometry.wa.valid import make_valid_structure
from spyops.shared.constant import EMPTY
from spyops.shared.exception import GeometryDimensionError
from spyops.shared.field import (
    GEOM_TYPE_LINES, GEOM_TYPE_POINTS, GEOM_TYPE_POLYGONS)
from spyops.shared.hint import ELEMENT
from spyops.shared.keywords import HAS_M_KEY, HAS_Z_KEY
from spyops.shared.util import is_empty_or_none, nada


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass
    from numpy import ndarray
    from shapely.geometry.base import BaseGeometry, BaseMultipartGeometry


def check_polygon(polygon: Polygon | MultiPolygon) \
        -> MultiPolygon | Polygon | None:
    """
    Check Polygon
    """
    # noinspection bad-return
    return _check_geometry(polygon, cls=Polygon, multi_cls=MultiPolygon)
# End check_polygon function


def check_linestring(geom: LineString | MultiLineString) \
        -> LineString | MultiLineString | None:
    """
    Check LineString
    """
    # noinspection bad-return
    return _check_geometry(geom, cls=LineString, multi_cls=MultiLineString)
# End check_linestring function


def check_point(geom: Point | MultiPoint) -> Point | MultiPoint | None:
    """
    Check Point
    """
    if geom.is_empty:  # pragma: no cover
        return None
    return geom
# End check_point function


def _check_geometry(geom: 'BaseGeometry', cls: Type['BaseGeometry'],
                    multi_cls: Type['BaseMultipartGeometry']) \
        -> Optional[Union['BaseGeometry', 'BaseMultipartGeometry']]:
    """
    Check Geometry (for LineString and Polygon)
    """
    if geom.is_valid:
        return geom
    geom = make_valid_structure(geom)
    if not geom.is_valid:  # pragma: no cover
        return None
    geoms = [p for p in get_geoms_iter(geom)
             if p.is_valid and isinstance(p, cls)]
    if not geoms:  # pragma: no cover
        return None
    if len(geoms) == 1:
        return geoms[0]
    # noinspection bad-return,argument-list
    return multi_cls(geoms)
# End _check_geometry function


def get_geometry_dimension(element: ELEMENT) -> int:
    """
    Get Geometry Dimension, table and unknown shape type will return -1
    """
    shape_type = getattr(element, SHAPE_TYPE, EMPTY)
    if shape_type in GEOM_TYPE_POINTS:
        return 0
    elif shape_type in GEOM_TYPE_LINES:
        return 1
    elif shape_type in GEOM_TYPE_POLYGONS:
        return 2
    else:  # pragma: no cover
        return -1
# End get_geometry_dimension function


def get_geometry_zm(element: ELEMENT) -> tuple[bool, bool]:
    """
    Get Geometry Dimension, table will always be False, False
    """
    has_z = getattr(element, HAS_Z_KEY, False)
    has_m = getattr(element, HAS_M_KEY, False)
    return has_z, has_m
# End get_geometry_zm function


def check_dimension(a: int, name_a: str, b: int, name_b: str,
                    same: bool = False) -> None:
    """
    Check integers representing geometry dimension

    The default implementation is that b must be same or higher dimension
    than a, or in more concrete terms, the operator must have same or higher
    dimension than the source.

    When same=True, the operator must have same dimension as source.
    """
    if same:
        op = eq
    else:
        op = ge
    if op(b, a):
        return
    dim_type = {0: ShapeType.point, 1: ShapeType.linestring,
                2: ShapeType.polygon, -1: 'TABLE'}
    raise GeometryDimensionError(
        f'Geometry dimension mismatch, cannot process '
        f'{name_a} {dim_type[a]} with {name_b} {dim_type[b]}')
# End check_dimension function


def check_zm(a: tuple[bool, bool], name_a: str,
             b: tuple[bool, bool], name_b: str) -> None:
    """
    Check extended geometry properties ZM, ensure match.
    """
    if a == b:
        return
    stub = 'has_z=%s / has_m=%s'
    props_a = stub % a
    props_b = stub % b
    raise GeometryDimensionError(
        f'Geometry ZM mismatch, cannot overlay '
        f'{name_a} {props_a} with {name_b} {props_b}')
# End check_zm function


def get_validated_geometries(feature_class: 'FeatureClass', select_sql: str,
                             transformer: Callable | None) -> 'ndarray':
    """
    Get Validated Geometries forced to 2D
    """
    shape_type = feature_class.shape_type
    if shape_type in GEOM_TYPE_POINTS:
        checker = check_point
    elif shape_type in GEOM_TYPE_LINES:
        checker = check_linestring
    elif shape_type in GEOM_TYPE_POLYGONS:
        checker = check_polygon
    else:  # pragma: no cover
        checker = nada
    return _get_validated_geoms(
        feature_class, select_sql=select_sql,
        checker=checker, transformer=transformer)
# End get_validated_geometries function


def _get_validated_geoms(feature_class: 'FeatureClass',
                         select_sql: str | None, checker: Callable,
                         transformer: Callable | None) -> 'ndarray':
    """
    Get Shapely Geometries from Feature Class, forcing to 2D.
    """
    geoms = []
    # noinspection bad-context-manager
    with feature_class.geopackage.connection as cin:
        if not select_sql:
            cursor = feature_class.select(geometry_option=GeometryOption.wkb)
        else:
            cursor = cin.execute(select_sql)
        while features := cursor.fetchmany(FETCH_SIZE):
            _, geometries = to_shapely(
                features, transformer=transformer, option=DimensionOption.TWO_D)
            _check_geometries(geometries, checker=checker, geoms=geoms)
    return asarray(geoms, dtype=object)
# End _get_validated_geoms function


def _check_geometries(geometries: 'ndarray', checker: Callable,
                      geoms: list) -> None:
    """
    Check Geometries for validity and fix issues where possible
    """
    mask = is_empty_or_none(geometries)
    for geometry in geometries[~mask]:
        for geom in get_geoms_iter(geometry):
            if checker(geom) is None:  # pragma: no cover
                continue
            geoms.append(geom)
# End _check_geometries function


if __name__ == '__main__':  # pragma: no cover
    pass
