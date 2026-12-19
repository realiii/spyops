# -*- coding: utf-8 -*-
"""
Remove Parts from Polygon and MultiPolygon geometries
"""


from typing import Callable, TYPE_CHECKING

from bottleneck import nanmax, nansum
from fudgeo.enumeration import ShapeType
from numpy import array, asarray
from numpy.ma.core import ones_like
from shapely import (
    MultiPolygon, Polygon, get_exterior_ring, get_num_geometries,
    get_num_interior_rings)
from shapely.constructive import orient_polygons
from shapely.measurement import area

from spyops.crs.util import get_geod
from spyops.geometry.util import get_geoms
from spyops.shared.enumeration import EliminateConditionOption


if TYPE_CHECKING:  # pragma: no cover
    from numpy import ndarray
    from pyproj import CRS


def _get_exterior_areas(geoms: 'ndarray', crs: 'CRS') -> 'ndarray':
    """
    Get Exterior Area for Polygons, units of CRS if projected otherwise
    in units of square metres
    """
    return _get_area([Polygon(g.exterior) for g in geoms], crs=crs)
# End _get_exterior_areas function


def _get_interior_areas(geom: Polygon, crs: 'CRS') \
        -> tuple[list[Polygon], 'ndarray']:
    """
    Get Interior Areas for a Polygon, units of CRS if projected otherwise
    in units of square metres
    """
    interiors = [Polygon(r) for r in geom.interiors]
    return interiors, _get_area(interiors, crs=crs)
# End _get_interior_areas function


def _filter_on_exterior(geoms: 'ndarray', condition: EliminateConditionOption,
                        crs: 'CRS', area_threshold: float,
                        percent_threshold: float) -> 'ndarray':
    """
    Filter parts in a MultiPolygon based on Exterior Area of each Part,
    only keep parts that meet the condition
    """
    mask = get_num_geometries(geoms) > 1
    if not mask.any():
        return geoms
    if condition != EliminateConditionOption.AREA:
        percent_threshold /= 100.
    processed = []
    filterer = EXTERIOR_PART_FILTER[condition]
    for geom in geoms[mask]:
        parts = get_geoms(geom)
        keeps = filterer(
            parts, crs=crs, area_threshold=area_threshold,
            percent_threshold=percent_threshold)
        processed.append(
            MultiPolygon([part for part, truth in zip(parts, keeps) if truth]))
    geoms[mask] = processed
    return geoms
# End _filter_on_exterior function


def _get_area(geoms: list[Polygon], crs: 'CRS') -> 'ndarray':
    """
    Get Area from Polygon Geometries, units of CRS if projected otherwise
    in units of square metres
    """
    geoms = orient_polygons(geoms)
    if crs.is_projected:
        return area(geoms)
    geod = get_geod(crs, 'calculate geodesic area')
    return array([geod.geometry_area_perimeter(geom)[0]
                  for geom in geoms], dtype=float)
# End _get_area function


def _by_area_int(geom: Polygon, *, crs: 'CRS', area_threshold: float, 
                 **kwargs) -> tuple[list[Polygon], 'ndarray']:
    """
    Filter by Area Threshold for Contained Areas
    """
    interiors, areas = _get_interior_areas(geom, crs)
    keeps = areas >= area_threshold
    return interiors, keeps
# End _by_area_int function


def _by_percent_int(geom: Polygon, *, crs: 'CRS', exterior_area: float,
                    percent_threshold: float, **kwargs) \
        -> tuple[list[Polygon], 'ndarray']:
    """
    Filter by Percentage Threshold for Contained Areas
    """
    interiors, areas = _get_interior_areas(geom, crs)
    keeps = (areas / exterior_area) >= percent_threshold
    return interiors, keeps
# End _by_percent_int function


def _by_area_and_percent_int(geom: Polygon, *, crs: 'CRS', exterior_area: float,
                             area_threshold: float, percent_threshold: float,
                             **kwargs) -> tuple[list[Polygon], 'ndarray']:
    """
    Filter by Area Threshold and Percentage Threshold for Contained Areas
    """
    interiors, areas = _get_interior_areas(geom, crs)
    keeps = (areas >= area_threshold) & (
            (areas / exterior_area) >= percent_threshold)
    return interiors, keeps
# End _by_area_and_percent_int function


def _by_area_or_percent_int(geom: Polygon, *, crs: 'CRS', exterior_area: float,
                            area_threshold: float, percent_threshold: float,
                            **kwargs) -> tuple[list[Polygon], 'ndarray']:
    """
    Filter by Area Threshold or Percentage Threshold for Contained Areas
    """
    interiors, areas = _get_interior_areas(geom, crs)
    keeps = (areas >= area_threshold) | (
            (areas / exterior_area) >= percent_threshold)
    return interiors, keeps
# End _by_area_or_percent_int function


def _keeps_or_largest(areas: 'ndarray', keeps: 'ndarray') -> 'ndarray':
    """
    Return keeps if any truth, otherwise return truth for largest polygon(s)
    """
    if keeps.any():
        return keeps
    return areas == nanmax(areas)
# End _keeps_or_largest function


def _by_area_ext(geoms: 'ndarray', *, crs: 'CRS', area_threshold: float,
                 **kwargs) -> 'ndarray':
    """
    Filter by Area Threshold for Parts
    """
    areas = _get_exterior_areas(geoms, crs)
    keeps = areas >= area_threshold
    return _keeps_or_largest(areas=areas, keeps=keeps)
# End _by_area_ext function


def _by_percent_ext(geoms: 'ndarray', *, crs: 'CRS', percent_threshold: float,
                    **kwargs) -> 'ndarray':
    """
    Filter by Percentage Threshold for Parts
    """
    areas = _get_exterior_areas(geoms, crs)
    keeps = (areas / nansum(areas)) >= percent_threshold
    return _keeps_or_largest(areas=areas, keeps=keeps)
# End _by_percent_ext function


def _by_area_and_percent_ext(geoms: 'ndarray', *, crs: 'CRS',
                             area_threshold: float, percent_threshold: float,
                             **kwargs) -> 'ndarray':
    """
    Filter by Area Threshold and Percentage Threshold for Parts
    """
    areas = _get_exterior_areas(geoms, crs)
    keeps = (areas >= area_threshold) & (
            (areas / nansum(areas)) >= percent_threshold)
    return _keeps_or_largest(areas=areas, keeps=keeps)
# End _by_area_and_percent_ext function


def _by_area_or_percent_ext(geoms: 'ndarray', *, crs: 'CRS',
                            area_threshold: float, percent_threshold: float,
                            **kwargs) -> 'ndarray':
    """
    Filter by Area Threshold or Percentage Threshold for Parts
    """
    areas = _get_exterior_areas(geoms, crs)
    keeps = (areas >= area_threshold) | (
            (areas / nansum(areas)) >= percent_threshold)
    return _keeps_or_largest(areas=areas, keeps=keeps)
# End _by_area_or_percent_ext function


def depart_polygons(geoms: 'ndarray', *, condition: EliminateConditionOption,
                    crs: 'CRS', area_threshold: float,
                    percent_threshold: float, **kwargs) -> 'ndarray':
    """
    Remove Parts from Polygons using Area and/or Percentage Threshold
    """
    mask = get_num_interior_rings(geoms) > 0
    if not mask.any():
        return geoms
    geometries = geoms[mask]
    if condition == EliminateConditionOption.AREA:
        exterior_areas = ones_like(geometries, dtype=float)
    else:
        percent_threshold /= 100.
        _, exterior_areas = _get_exterior_areas(geometries, crs)
    processed = []
    filterer = INTERIOR_PART_FILTER[condition]
    for geom, ext_area in zip(geometries, exterior_areas):
        interiors, keeps = filterer(
            geom, crs=crs, exterior_area=ext_area,
            area_threshold=area_threshold, percent_threshold=percent_threshold)
        if keeps.all():
            poly = geom
        elif not keeps.any():
            poly = Polygon(geom.exterior)
        else:
            keepers = [i for i, truth in zip(interiors, keeps) if truth]
            poly = Polygon(geom.exterior, holes=get_exterior_ring(keepers))
        processed.append(poly)
    geoms[mask] = processed
    return geoms
# End depart_polygons function


def depart_multipolygons(geoms: 'ndarray', *,
                         condition: EliminateConditionOption,
                         crs: 'CRS', area_threshold: float,
                         percent_threshold: float,
                         contained_only: bool) -> 'ndarray':
    """
    Remove Parts from MultiPolygons using Area and/or Percentage Threshold
    """
    processed = []
    if not contained_only:
        geoms = _filter_on_exterior(
            geoms, condition=condition, crs=crs,
            area_threshold=area_threshold,
            percent_threshold=percent_threshold)
    for geom in geoms:
        geometries = asarray(get_geoms(geom), dtype=object)
        polys = depart_polygons(
            geometries, condition=condition, crs=crs,
            area_threshold=area_threshold, percent_threshold=percent_threshold)
        processed.append(MultiPolygon(polys))
    return asarray(processed, dtype=object)
# End depart_multipolygons function


GEOMETRY_DEPART: dict[ShapeType, Callable] = {
    ShapeType.polygon: depart_polygons,
    ShapeType.multi_polygon: depart_multipolygons,
}

INTERIOR_PART_FILTER: dict[EliminateConditionOption, Callable] = {
    EliminateConditionOption.AREA: _by_area_int,
    EliminateConditionOption.PERCENT: _by_percent_int,
    EliminateConditionOption.AREA_AND_PERCENT: _by_area_and_percent_int,
    EliminateConditionOption.AREA_OR_PERCENT: _by_area_or_percent_int,
}

EXTERIOR_PART_FILTER: dict[EliminateConditionOption, Callable] = {
    EliminateConditionOption.AREA: _by_area_ext,
    EliminateConditionOption.PERCENT: _by_percent_ext,
    EliminateConditionOption.AREA_AND_PERCENT: _by_area_and_percent_ext,
    EliminateConditionOption.AREA_OR_PERCENT: _by_area_or_percent_ext,
}


if __name__ == '__main__':  # pragma: no cover
    pass
