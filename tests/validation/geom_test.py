# -*- coding: utf-8 -*-
"""
Validation tests for Geometry
"""


from math import inf, nan

from fudgeo.geometry import (
    Point as FudgeoPoint, PointM as FudgeoPointM,
    PointZ as FudgeoPointZ, PointZM as FudgeoPointZM)
from pytest import mark, raises
from shapely import LineString, Point as ShapelyPoint, from_wkt

from spyops.shared.constant import SRS_ID_WKB
from spyops.validation import validate_point


pytestmark = [mark.validation]


class TestValidatePoint:
    """
    Test Validate Point
    """
    @mark.parametrize('point', [
        ShapelyPoint(1, 2),
        from_wkt('POINT ZM (1 2 3 4)'),
        FudgeoPoint(x=1, y=2, srs_id=0),
        FudgeoPointZM(x=1, y=2, z=3, m=4, srs_id=0),
    ])
    def test_validate_point(self, point):
        """
        Test valid point types
        """
        @validate_point('point')
        def get_point(point):
            return point

        assert get_point(point) is point
    # End test_validate_point method

    @mark.parametrize('coordinates, has_z, has_m, expected_type', [
        ((1, 2), False, False, FudgeoPoint),
        ([1.0, 2.0], False, False, FudgeoPoint),
        ((1, 2, 3, 99), True, False, FudgeoPointZ),
        ([1, 2, 3, 99], False, True, FudgeoPointM),
        ((1, 2, 3, 4), True, True, FudgeoPointZM),
    ])
    def test_validate_coordinate_sequence(self, coordinates, has_z, has_m,
                                         expected_type):
        """
        Test coordinate sequences are converted to Fudgeo points
        """
        @validate_point('point', has_z=has_z, has_m=has_m)
        def get_point(point):
            return point

        point = get_point(coordinates)

        assert isinstance(point, expected_type)
        assert point.srs_id == SRS_ID_WKB
        assert point.x == 1
        assert point.y == 2
        if has_z:
            assert point.z == 3
        if has_m:
            assert point.m == (4 if has_z else 3)
    # End test_validate_coordinate_sequence method

    def test_validate_empty_coordinate_sequence(self):
        """
        Test empty coordinate sequences are None for optional points
        """
        @validate_point('point', is_optional=True)
        def get_point(point):
            return point

        assert get_point([]) is None
    # End test_validate_empty_coordinate_sequence method

    @mark.parametrize('coordinates, has_z, error_type, message', [
        ((1,), False, ValueError, 'at least 2 values'),
        ((1, 2), True, ValueError, 'at least 3 values'),
        ((1, '2'), False, TypeError, 'coordinates must be int or float'),
    ])
    def test_validate_invalid_coordinate_sequence(self, coordinates, has_z,
                                                 error_type, message):
        """
        Test invalid coordinate sequences are rejected
        """
        @validate_point('point', has_z=has_z)
        def get_point(point):
            return point

        with raises(error_type, match=message):
            get_point(coordinates)
    # End test_validate_invalid_coordinate_sequence method

    def test_validate_wrong_type(self):
        """
        Test invalid point type
        """
        @validate_point('point')
        def get_point(point):
            return point

        with raises(TypeError, match='point must be Point'):
            get_point(LineString([(0, 0), (1, 1)]))
    # End test_validate_wrong_type method

    def test_validate_optional_point(self):
        """
        Test optional point
        """
        @validate_point('point', is_optional=True)
        def get_point(point):
            return point

        assert get_point(None) is None
    # End test_validate_optional_point method

    def test_validate_empty_point(self):
        """
        Test empty points are not valid by default
        """
        @validate_point('point')
        def get_point(point):
            return point

        with raises(ValueError, match='point is an empty Point'):
            get_point(ShapelyPoint())
    # End test_validate_empty_point method

    @mark.parametrize('point', [
        ShapelyPoint(inf, 2),
        ShapelyPoint(1, 2, nan),
        from_wkt('POINT M (1 2 NaN)'),
        FudgeoPoint(x=inf, y=2, srs_id=0),
        FudgeoPointZ(x=1, y=2, z=inf, srs_id=0),
        FudgeoPointM(x=1, y=2, m=nan, srs_id=0),
        FudgeoPointZM(x=1, y=2, z=3, m=inf, srs_id=0),
    ])
    def test_validate_non_finite_point(self, point):
        """
        Test non-finite point coordinates are not valid by default
        """
        @validate_point('point')
        def get_point(point):
            return point

        with raises(ValueError, match='point has non-finite coordinate values'):
            get_point(point)
    # End test_validate_non_finite_point method

    def test_validate_finite_check_disabled(self):
        """
        Test point finite check can be disabled
        """
        @validate_point('point', is_finite=False)
        def get_point(point):
            return point

        for point in (ShapelyPoint(), ShapelyPoint(inf, 2)):
            assert get_point(point) is point
    # End test_validate_finite_check_disabled method

    @mark.parametrize('point, has_z, has_m', [
        (ShapelyPoint(1, 2), False, False),
        (ShapelyPoint(1, 2, 3), True, False),
        (from_wkt('POINT M (1 2 4)'), False, True),
        (from_wkt('POINT ZM (1 2 3 4)'), True, True),
        (FudgeoPoint(x=1, y=2, srs_id=0), False, False),
        (FudgeoPointZ(x=1, y=2, z=3, srs_id=0), True, False),
        (FudgeoPointM(x=1, y=2, m=4, srs_id=0), False, True),
        (FudgeoPointZM(x=1, y=2, z=3, m=4, srs_id=0), True, True),
    ])
    def test_validate_point_dimensions(self, point, has_z, has_m):
        """
        Test point dimensions
        """
        @validate_point('point', has_z=has_z, has_m=has_m)
        def get_point(point):
            return point

        assert get_point(point) is point
    # End test_validate_point_dimensions method

    @mark.parametrize('has_z, has_m, expected', [
        (True, False, 'does not have Z value'),
        (False, True, 'does not have M value'),
    ])
    def test_validate_missing_point_dimension(self, has_z, has_m, expected):
        """
        Test missing point dimensions
        """
        @validate_point('point', has_z=has_z, has_m=has_m)
        def get_point(point):
            return point

        with raises(ValueError, match=expected):
            get_point(ShapelyPoint(1, 2))
    # End test_validate_missing_point_dimension method
# End TestValidatePoint class


if __name__ == '__main__':  # pragma: no cover
    pass
