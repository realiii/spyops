# -*- coding: utf-8 -*-
"""
Tests for Geometry Z Adjustment Module
"""

from fudgeo.geometry import (
    LineStringZ, LineStringZM, MultiLineStringZ, MultiLineStringZM, MultiPointZ,
    MultiPointZM, MultiPolygonZM, PointZ, PointZM, PolygonZ, PolygonZM)
from pytest import mark

from spyops.geometry.zadjust import (
    _to_gpkg, adjust_linestrings, adjust_multi_linestrings,
    adjust_multi_points, adjust_multi_polygons, adjust_points, adjust_polygons)

pytestmark = [mark.geometry, mark.zm]


def _coordinates(geometry):
    """
    Return all coordinates from a geometry as a flat list
    """
    if isinstance(geometry, PointZ):
        return [(geometry.x, geometry.y, geometry.z)]
    if isinstance(geometry, PointZM):
        return [(geometry.x, geometry.y, geometry.z, geometry.m)]
    if isinstance(geometry, (MultiPointZ, MultiPointZM, LineStringZ,
                             LineStringZM)):
        return [tuple(coord) for coord in geometry.coordinates]
    if isinstance(geometry, (MultiLineStringZ, MultiLineStringZM)):
        return [tuple(coord) for line in geometry for coord in line.coordinates]
    if isinstance(geometry, (PolygonZ, PolygonZM)):
        return [tuple(coord) for ring in geometry for coord in ring.coordinates]
    return [tuple(coord) for polygon in geometry for ring in polygon
            for coord in ring.coordinates]
# End _coordinates function


def test_to_gpkg_reorders_feature_records():
    """
    Test conversion to GeoPackage records
    """
    first = PointZM(x=1, y=2, z=3, m=4, srs_id=4326)
    second = PointZM(x=5, y=6, z=7, m=8, srs_id=4326)

    assert _to_gpkg([(first, 12), (second, 4)]) == [
        (12, first.to_gpkg()), (4, second.to_gpkg())]
    assert _to_gpkg([]) == []
# End test_to_gpkg_reorders_feature_records function


@mark.parametrize('adjuster, features, expected', [
    (adjust_points,
     [(PointZM(x=1, y=2, z=3, m=4, srs_id=4326), 12),
      (PointZM(x=5, y=6, z=7, m=8, srs_id=4326), 4)],
     [[(1, 2, 13, 4)], [(5, 6, 17, 8)]]),
    (adjust_multi_points,
     [(MultiPointZM([(1, 2, 3, 4), (5, 6, 7, 8)], srs_id=4326), 20)],
     [[(1, 2, 13, 4), (5, 6, 17, 8)]]),
    (adjust_linestrings,
     [(LineStringZM([(1, 2, 3, 4), (5, 6, 7, 8)], srs_id=4326), 30)],
     [[(1, 2, 13, 4), (5, 6, 17, 8)]]),
    (adjust_multi_linestrings,
     [(MultiLineStringZM(
         [[(1, 2, 3, 4), (5, 6, 7, 8)], [(9, 10, 11, 12), (13, 14, 15, 16)]],
         srs_id=4326), 40)],
     [[(1, 2, 13, 4), (5, 6, 17, 8), (9, 10, 21, 12), (13, 14, 25, 16)]]),
    (adjust_polygons,
     [(PolygonZM(
         [[(0, 0, 1, 2), (4, 0, 3, 4), (4, 4, 5, 6), (0, 0, 1, 2)],
          [(1, 1, 7, 8), (2, 1, 9, 10), (1, 2, 11, 12), (1, 1, 7, 8)]],
         srs_id=4326), 50)],
     [[(0, 0, 11, 2), (4, 0, 13, 4), (4, 4, 15, 6), (0, 0, 11, 2),
       (1, 1, 17, 8), (2, 1, 19, 10), (1, 2, 21, 12), (1, 1, 17, 8)]]),
    (adjust_multi_polygons,
     [(MultiPolygonZM(
         [[[(0, 0, 1, 2), (4, 0, 3, 4), (4, 4, 5, 6), (0, 0, 1, 2)],
           [(1, 1, 7, 8), (2, 1, 9, 10), (1, 2, 11, 12), (1, 1, 7, 8)]],
          [[(10, 10, 13, 14), (14, 10, 15, 16), (14, 14, 17, 18),
            (10, 10, 13, 14)]]], srs_id=4326), 60)],
     [[(0, 0, 11, 2), (4, 0, 13, 4), (4, 4, 15, 6), (0, 0, 11, 2),
       (1, 1, 17, 8), (2, 1, 19, 10), (1, 2, 21, 12), (1, 1, 17, 8),
       (10, 10, 23, 14), (14, 10, 25, 16), (14, 14, 27, 18),
       (10, 10, 23, 14)]]),
])
def test_adjust_z_values_preserves_m_and_serializes_records(
        adjuster, features, expected):
    """
    Test Z adjustment while preserving M values and feature IDs
    """
    original = [geometry.to_gpkg() for geometry, _ in features]

    result = adjuster(features, lambda values: values + 10)

    assert [feature_id for feature_id, _ in result] == [
        feature_id for _, feature_id in features]
    assert [geometry.to_gpkg() for geometry, _ in features] == [
        geometry_wkb for _, geometry_wkb in result]
    assert [geometry_wkb for _, geometry_wkb in result] != original
    assert [_coordinates(geometry) for geometry, _ in features] == expected
# End test_adjust_z_values_preserves_m_and_serializes_records function


if __name__ == '__main__':  # pragma: no cover
    pass
