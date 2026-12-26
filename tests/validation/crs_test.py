# -*- coding: utf-8 -*-
"""
Validation tests for CRS
"""


from pytest import raises, mark
from fudgeo import SpatialReferenceSystem
from pyproj import CRS

from spyops.crs.constant import WGS84
from spyops.crs.transform import get_transform_best_guess
from spyops.shared.exception import OperationsError
from spyops.validation import (
    validate_coordinate_system,
    validate_supported_crs, validate_transform)

pytestmark = [mark.validation]


class TestValidateSupportedCRS:
    """
    Test Validate Supported CRS
    """
    def test_validate_supported_crs_same(self, mem_gpkg):
        """
        Test validate supported crs -- same
        """
        @validate_supported_crs('a', 'b', same=True)
        def crs_function(a, b):
            pass
        srs_a = mem_gpkg.spatial_references[4326]
        srs_b = SpatialReferenceSystem(
            name='NAD27', organization='EPSG', org_coord_sys_id=4267,
            definition=CRS(4267).to_wkt())
        fc_a = mem_gpkg.create_feature_class('aaa', srs=srs_a)
        fc_b = mem_gpkg.create_feature_class('bbb', srs=srs_b)
        with raises(OperationsError):
            crs_function(fc_a, fc_b)
    # End test_validate_supported_crs_same function

    def test_validate_supported_crs_invalid(self, mem_gpkg):
        """
        Test validate supported crs -- invalid Spatial Reference System
        """
        @validate_supported_crs('a', 'b')
        def crs_function(a, b):
            pass
        srs_a = mem_gpkg.spatial_references[4326]
        srs_b = SpatialReferenceSystem(
            name='Unk', organization='ABCD', org_coord_sys_id=-1,
            definition='Undefined')
        fc_a = mem_gpkg.create_feature_class('aaa', srs=srs_a)
        fc_b = mem_gpkg.create_feature_class('bbb', srs=srs_b)
        with raises(OperationsError):
            crs_function(fc_a, fc_b)
    # End test_validate_supported_crs_invalid function
# End TestValidateSupportedCRS class


class TestValidateCoordinateSystem:
    """
    Test Validate Coordinate System
    """
    def test_validate_coordinate_system(self, mem_gpkg):
        """
        Test validate coordinate system -- same
        """
        @validate_coordinate_system('coord_sys')
        def crs_function(coord_sys):
            return coord_sys
        srs = SpatialReferenceSystem(
            name='NAD27', organization='EPSG', org_coord_sys_id=4267,
            definition=CRS(4267).to_wkt())
        result = crs_function(srs)
        assert isinstance(result, CRS)
        assert result == CRS(4267)
    # End test_validate_coordinate_system function

    def test_validate_coordinate_system_invalid(self, mem_gpkg):
        """
        Test validate coordinate system -- invalid Spatial Reference System
        """
        @validate_coordinate_system('coord_sys')
        def crs_function(coord_sys):
            return coord_sys
        srs = SpatialReferenceSystem(
            name='Unk', organization='ABCD', org_coord_sys_id=-1, definition='Undefined')
        with raises(OperationsError):
            crs_function(srs)
    # End test_validate_coordinate_system_invalid function

    @mark.parametrize('crs, is_angular, is_planar', [
        (CRS(4326), True, False),
        (CRS(3857), False, True),
        (CRS(4326), False, False),
        (CRS(3857), False, False),
        (CRS(7415), False, True),
    ])
    def test_validate_coordinate_system_allowable(self, crs, is_angular, is_planar):
        """
        Test validate coordinate system -- allowable CRS types
        """
        @validate_coordinate_system(
            'coord_sys', is_angular=is_angular, is_planar=is_planar)
        def crs_function(coord_sys):
            return coord_sys
        assert crs_function(crs) == crs
    # End test_validate_coordinate_system_allowable function

    @mark.parametrize('crs, is_angular, is_planar, message', [
        (CRS(3857), True, False, 'Geographic Coordinate System is unsupported'),
        (CRS(4326), False, True, 'Projected Coordinate System is unsupported'),
    ])
    def test_validate_coordinate_system_disallowed(self, crs, is_angular, is_planar,
                                                   message):
        """
        Test validate coordinate system -- disallowed CRS types
        """
        @validate_coordinate_system(
            'coord_sys', is_angular=is_angular, is_planar=is_planar)
        def crs_function(coord_sys):
            return coord_sys
        with raises(OperationsError, match=message):
            crs_function(crs)
    # End test_validate_coordinate_system_disallowed function

    @mark.parametrize('is_angular, is_planar', [
        (True, True), (True, False), (False, True), (False, False)])
    def test_validate_coordinate_system_vertical(self, is_angular, is_planar):
        """
        Test validate coordinate system -- standalone vertical CRS is unsupported
        """
        @validate_coordinate_system(
            'coord_sys', is_angular=is_angular, is_planar=is_planar)
        def crs_function(coord_sys):
            return coord_sys
        with raises(OperationsError, match='Vertical Coordinate System is unsupported'):
            crs_function(CRS(5703))
    # End test_validate_coordinate_system_vertical function
# End TestValidateCoordinateSystem class


class TestValidateTransform:
    """
    Test Validate Transform
    """
    def test_validate_transform(self, mem_gpkg):
        """
        Test validate transform -- same
        """
        @validate_transform('xform')
        def crs_function(xform):
            return xform
        t = get_transform_best_guess(WGS84, CRS(4267))
        assert crs_function(t) is t
        assert crs_function(None) is None
    # End test_validate_transform function

    def test_validate_transform_invalid(self, mem_gpkg):
        """
        Test validate transform
        """
        @validate_transform('xform')
        def crs_function(xform):
            return xform
        t = Ellipsis
        with raises(TypeError):
            crs_function(t)
    # End test_validate_transform_invalid function
# End TestValidateTransform class


if __name__ == '__main__':  # pragma: no cover
    pass
