# -*- coding: utf-8 -*-
"""
Tests for Geometry Z Assignment Module
"""


from numpy import array
from pytest import mark
from shapely.coordinates import get_coordinates
from shapely.io import from_wkt

from spyops.geometry.zassign import (
    assign_linestrings, assign_multi_linestrings, assign_multi_points,
    assign_multi_polygons, assign_points, assign_polygons)


pytestmark = [mark.geometry, mark.zm]


@mark.parametrize('assigner, wkts, zs, expected', [
    (assign_points,
     ('POINT ZM (1 2 3 4)', 'POINT ZM (5 6 7 8)'), [10, 20],
     [[1, 2, 10, 4], [5, 6, 20, 8]]),
    (assign_multi_points,
     ('MULTIPOINT ZM ((1 2 3 4), (5 6 7 8))',), [10],
     [[1, 2, 10, 4], [5, 6, 10, 8]]),
    (assign_linestrings,
     ('LINESTRING ZM (1 2 3 4, 5 6 7 8)',
      'LINESTRING ZM (9 10 11 12, 13 14 15 16)'), [10, 20],
     [[1, 2, 10, 4], [5, 6, 10, 8], [9, 10, 20, 12], [13, 14, 20, 16]]),
    (assign_multi_linestrings,
     ('MULTILINESTRING ZM ((1 2 3 4, 5 6 7 8), '
      '(9 10 11 12, 13 14 15 16))',), [10, 20],
     [[1, 2, 10, 4], [5, 6, 10, 8], [9, 10, 20, 12], [13, 14, 20, 16]]),
    (assign_polygons,
     ('POLYGON ZM ((0 0 1 2, 4 0 3 4, 4 4 5 6, 0 0 1 2), '
      '(1 1 7 8, 2 1 9 10, 1 2 11 12, 1 1 7 8))',), [10, 20],
     [[0, 0, 10, 2], [4, 0, 10, 4], [4, 4, 10, 6], [0, 0, 10, 2],
      [1, 1, 20, 8], [2, 1, 20, 10], [1, 2, 20, 12], [1, 1, 20, 8]]),
    (assign_multi_polygons,
     ('MULTIPOLYGON ZM (((0 0 1 2, 4 0 3 4, 4 4 5 6, 0 0 1 2), '
      '(1 1 7 8, 2 1 9 10, 1 2 11 12, 1 1 7 8)), '
      '((10 10 13 14, 14 10 15 16, 14 14 17 18, 10 10 13 14), '
      '(11 11 19 20, 12 11 21 22, 11 12 23 24, 11 11 19 20)))',),
     [10, 20],
     [[0, 0, 10, 2], [4, 0, 10, 4], [4, 4, 10, 6], [0, 0, 10, 2],
      [1, 1, 20, 8], [2, 1, 20, 10], [1, 2, 20, 12], [1, 1, 20, 8],
      [10, 10, 10, 14], [14, 10, 10, 16], [14, 14, 10, 18], [10, 10, 10, 14],
      [11, 11, 20, 20], [12, 11, 20, 22], [11, 12, 20, 24], [11, 11, 20, 20]]),
])
def test_assign_z_values_preserves_m(assigner, wkts, zs, expected):
    """
    Test assignment to ZM geometries preserves M values
    """
    geoms = array([from_wkt(wkt) for wkt in wkts], dtype=object)
    result = assigner(geoms, zs=array(zs), has_m=True)
    assert get_coordinates(result, include_z=True, include_m=True).tolist() == expected
# End test_assign_z_values_preserves_m function


@mark.parametrize('assigner, wkts, zs, expected', [
    (assign_points, ('POINT Z (1 2 3)', 'POINT Z (4 5 6)'), [10, 20],
     [[1, 2, 10], [4, 5, 20]]),
    (assign_linestrings, ('LINESTRING Z (1 2 3, 4 5 6)',), [10],
     [[1, 2, 10], [4, 5, 10]]),
])
def test_assign_z_values_without_m(assigner, wkts, zs, expected):
    """
    Test assignment to geometries without M values
    """
    geoms = array([from_wkt(wkt) for wkt in wkts], dtype=object)
    result = assigner(geoms, zs=array(zs), has_m=False)
    assert get_coordinates(result, include_z=True).tolist() == expected
# End test_assign_z_values_without_m function


@mark.parametrize('assigner, wkts, zs, expected', [
    (assign_points, ('POINT (1 2)', 'POINT (5 6)'), [10, 20],
     [[1, 2, 10], [5, 6, 20]]),
    (assign_multi_points, ('MULTIPOINT ((1 2), (5 6))',), [10],
     [[1, 2, 10], [5, 6, 10]]),
    (assign_linestrings,
     ('LINESTRING (1 2, 5 6)', 'LINESTRING (9 10, 13 14)'), [10, 20],
     [[1, 2, 10], [5, 6, 10], [9, 10, 20], [13, 14, 20]]),
    (assign_multi_linestrings,
     ('MULTILINESTRING ((1 2, 5 6), (9 10, 13 14))',), [10, 20],
     [[1, 2, 10], [5, 6, 10], [9, 10, 20], [13, 14, 20]]),
    (assign_polygons,
     ('POLYGON ((0 0, 4 0, 4 4, 0 0), (1 1, 2 1, 1 2, 1 1))',),
     [10, 20],
     [[0, 0, 10], [4, 0, 10], [4, 4, 10], [0, 0, 10],
      [1, 1, 20], [2, 1, 20], [1, 2, 20], [1, 1, 20]]),
    (assign_multi_polygons,
     ('MULTIPOLYGON (((0 0, 4 0, 4 4, 0 0), '
      '(1 1, 2 1, 1 2, 1 1)), '
      '((10 10, 14 10, 14 14, 10 10), '
      '(11 11, 12 11, 11 12, 11 11)))',), [10, 20],
     [[0, 0, 10], [4, 0, 10], [4, 4, 10], [0, 0, 10],
      [1, 1, 20], [2, 1, 20], [1, 2, 20], [1, 1, 20],
      [10, 10, 10], [14, 10, 10], [14, 14, 10], [10, 10, 10],
      [11, 11, 20], [12, 11, 20], [11, 12, 20], [11, 11, 20]]),
])
def test_assign_z_values_adds_z_to_2d_geometries(assigner, wkts, zs, expected):
    """
    Test assignment to geometries without Z or M values
    """
    geoms = array([from_wkt(wkt) for wkt in wkts], dtype=object)
    result = assigner(geoms, zs=array(zs), has_m=False)
    assert get_coordinates(result, include_z=True).tolist() == expected
# End test_assign_z_values_adds_z_to_2d_geometries function


if __name__ == '__main__':  # pragma: no cover
    pass
