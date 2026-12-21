# -*- coding: utf-8 -*-
"""
Tests for Geometry Eliminate Module
"""


from numpy import array
from pytest import mark
from shapely import Polygon
from spyops.geometry.elim import _by_area, _by_length, eliminate
from spyops.shared.enumeration import EliminateMergeOption


pytestmark = [mark.geometry]


@mark.parametrize('option, expected_index', [
    (EliminateMergeOption.AREA_SMALLEST, 0),
    (EliminateMergeOption.AREA_LARGEST, 1),
    (EliminateMergeOption.LENGTH_SHORTEST, 0),
    (EliminateMergeOption.LENGTH_LONGEST, 1),
])
@mark.parametrize('grid_size', [None, 0, 1])
def test_eliminate(option, expected_index, grid_size):
    """
    Eliminate selected polygons by merging into the adjacent polygon chosen
    by the merge option
    """
    polygons = array([
        Polygon([(-1, 0), (0, 0), (0, 1), (-1, 1)]),
        Polygon([(4, 0), (6, 0), (6, 2), (4, 2)]),
    ], dtype=object)
    selected = array([
        Polygon([(0, 0), (4, 0), (4, 2), (0, 2)]),
        Polygon([(10, 0), (11, 0), (11, 1), (10, 1)]),
    ], dtype=object)
    expected_merged = polygons[expected_index].union(selected[0])
    untouched_index = 1 - expected_index
    untouched = polygons[untouched_index]

    result, selected_sans_neighbors, _ = eliminate(
        polygons, selected, option, grid_size)

    assert result[expected_index].equals(expected_merged)
    assert result[untouched_index].equals(untouched)
    assert selected_sans_neighbors == [1]
# End test_eliminate function


@mark.parametrize('is_max, expected_indexes', [
    (True, [1, 3]),
    (False, [0, 2]),
])
def test_by_area(is_max, expected_indexes):
    """
    Group selected polygons by the adjacent polygon with the largest or
    smallest area
    """
    polygons = array([
        Polygon([(0, 0), (1, 0), (1, 1), (0, 1)]),
        Polygon([(0, 0), (2, 0), (2, 2), (0, 2)]),
        Polygon([(10, 0), (11, 0), (11, 2), (10, 2)]),
        Polygon([(10, 0), (13, 0), (13, 2), (10, 2)]),
    ], dtype=object)
    selected = array([
        Polygon([(20, 0), (21, 0), (21, 1), (20, 1)]),
        Polygon([(30, 0), (31, 0), (31, 1), (30, 1)]),
    ], dtype=object)

    grouped = _by_area(
        polygons, selected, {0: [0, 1], 1: [2, 3]}, is_max)

    assert set(grouped) == set(expected_indexes)
    for selected_index, polygon_index in enumerate(expected_indexes):
        assert grouped[polygon_index] == [selected[selected_index]]
# End test_by_area function


@mark.parametrize('is_max, expected_indexes', [
    (True, [1, 3]),
    (False, [0, 2]),
])
def test_by_length(is_max, expected_indexes):
    """
    Group selected polygons by the intersection with the longest or shortest
    boundary length
    """
    polygons = array([
        Polygon([(0, 0), (1, 0), (1, 1), (0, 1)]),
        Polygon([(1, 0), (3, 0), (3, 2), (1, 2)]),
        Polygon([(10, 0), (11, 0), (11, 1), (10, 1)]),
        Polygon([(11, 0), (14, 0), (14, 2), (11, 2)]),
    ], dtype=object)
    selected = array([
        Polygon([(0, 0), (4, 0), (4, 2), (0, 2)]),
        Polygon([(10, 0), (15, 0), (15, 2), (10, 2)]),
    ], dtype=object)

    grouped = _by_length(
        polygons, selected, {0: [0, 1], 1: [2, 3]}, is_max)

    assert set(grouped) == set(expected_indexes)
    for selected_index, polygon_index in enumerate(expected_indexes):
        assert grouped[polygon_index] == [selected[selected_index]]
# End test_by_length function


if __name__ == '__main__':  # pragma: no cover
    pass
