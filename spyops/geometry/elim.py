# -*- coding: utf-8 -*-
"""
Eliminate Polygons
"""


from collections import defaultdict
from typing import TYPE_CHECKING

from numpy import abs as abs_, asarray
from numpy.ma.core import arange, argmax, argmin
from shapely.measurement import area, length
from shapely.set_operations import union_all
from shapely.strtree import STRtree

from spyops.geometry.wa.sp import set_precision
from spyops.shared.enumeration import EliminateMergeOption
from spyops.shared.hint import GRID_SIZE


if TYPE_CHECKING:  # pragma: no cover
    from numpy import ndarray


def eliminate(polygons: 'ndarray', selected: 'ndarray',
              option: EliminateMergeOption, grid_size: GRID_SIZE) \
        -> tuple['ndarray', list[int], 'ndarray']:
    """
    Eliminate selected polygons by merging them into an adjacent polygon.
    When grid size is a valid value the precision of all incoming geometries
    are updated prior to determining adjacency.
    """
    if grid_size:
        polygons = set_precision(polygons, grid_size=grid_size)
        selected = set_precision(selected, grid_size=grid_size)
    if not len(polygons) or not len(selected):
        return polygons, [], asarray([], dtype=object)
    tree = STRtree(polygons)
    sel_indexes, poly_indexes = tree.query(selected, predicate='intersects')
    neighbors = defaultdict(list)
    for sel_index, poly_index in zip(sel_indexes, poly_indexes):
        neighbors[sel_index].append(poly_index)
    indexes = arange(len(selected), dtype=int)
    sans_neighbors = list(set(indexes) - set(neighbors))
    if option in (EliminateMergeOption.AREA_LARGEST,
                  EliminateMergeOption.AREA_SMALLEST):
        func = _by_area
        is_max = option == EliminateMergeOption.AREA_LARGEST
    else:
        func = _by_length
        is_max = option == EliminateMergeOption.LENGTH_LONGEST
    grouped = func(
        polygons, selected=selected, neighbors=neighbors, is_max=is_max)
    for poly_index, sel_polys in grouped.items():
        polygons[poly_index] = union_all(
            [polygons[poly_index], *sel_polys], grid_size=grid_size)
    return polygons, sans_neighbors, selected[sans_neighbors]
# End eliminate function


def _by_area(polygons: 'ndarray', selected: 'ndarray',
             neighbors: dict[int, list[int]], is_max: bool) -> dict[int, list]:
    """
    By Area
    """
    if is_max:
        func = argmax
    else:
        func = argmin
    grouped = defaultdict(list)
    for sel_index, poly_indexes in neighbors.items():
        index = func(abs_(area(polygons[poly_indexes])))
        grouped[poly_indexes[index]].append(selected[sel_index])
    return grouped
# End _by_area function


def _by_length(polygons: 'ndarray', selected: 'ndarray',
               neighbors: dict[int, list[int]], is_max: bool) \
        -> dict[int, list]:
    """
    By Length
    """
    if is_max:
        func = argmax
    else:
        func = argmin
    grouped = defaultdict(list)
    for sel_index, poly_indexes in neighbors.items():
        sel_poly = selected[sel_index]
        intersections = sel_poly.intersection(polygons[poly_indexes])
        index = func(abs_(length(intersections)))
        grouped[poly_indexes[index]].append(sel_poly)
    return grouped
# End _by_length function


if __name__ == '__main__':  # pragma: no cover
    pass
