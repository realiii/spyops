# -*- coding: utf-8 -*-
"""
Tests for 3D Conversion
"""


from fudgeo import FeatureClass
from fudgeo.geometry import (
    LineStringZ, MultiLineStringZ, MultiPointZ, MultiPolygonZ, PointZ)
from fudgeo.geometry.polygon import PolygonZ, PolygonZM
from pytest import mark

from spyops.environment import OutputMOption, OutputZOption, Setting
from spyops.environment.context import Swap
from spyops.threed.conversion import feature_to_3d_by_attribute


pytestmark = [mark.threed]


class TestFeatureTo3DByAttribute:
    """
    Test Feature to 3D by Attribute
    """
    @mark.parametrize('source_name, expected_source_z, expected_m', [
        ('hydro_a', False, False),
        ('hydro_z_a', True, False),
        ('hydro_m_a', False, True),
        ('hydro_zm_a', True, True),
    ])
    def test_feature_to_3d_by_attribute(self, ntdb_zm_small, mem_gpkg,
                                        source_name, expected_source_z,
                                        expected_m):
        """
        Test feature to 3D by attribute for all input dimensions
        """
        source = ntdb_zm_small[source_name]
        target = FeatureClass(mem_gpkg, name=f'{source_name}_3d')

        assert source.has_z is expected_source_z
        assert source.has_m is expected_m

        result = feature_to_3d_by_attribute(
            source, target, height_field='ACCURACY')

        assert result.has_z is True
        assert result.has_m is source.has_m

        if expected_m:
            expected_geometry_type = PolygonZM
        else:
            expected_geometry_type = PolygonZ
        cursor = result.select(include_primary=True, limit=1)
        geometry, fid = cursor.fetchone()
        assert isinstance(geometry, expected_geometry_type)
        assert fid == 1
    # End test_feature_to_3d_by_attribute function

    @mark.parametrize('source_name, expected_geometry_type', [
        ('structures_p', PointZ),
        ('toponymy_mp', MultiPointZ),
        ('transmission_l', LineStringZ),
        ('transmission_ml', MultiLineStringZ),
        ('structures_ma', MultiPolygonZ),
    ])
    def test_geometry_types(self, ntdb_zm_small, mem_gpkg, source_name, expected_geometry_type):
        """
        Test feature to 3D by attribute for all geometry types
        """
        source = ntdb_zm_small[source_name]
        target = FeatureClass(mem_gpkg, name=f'{source_name}_3d_geometry')

        result = feature_to_3d_by_attribute(
            source, target, height_field='PROVIDER')

        assert result.has_z is True
        assert result.has_m is source.has_m
        cursor = result.select(include_primary=True, limit=1)
        geometry, fid = cursor.fetchone()
        assert isinstance(geometry, expected_geometry_type)
        assert fid == 1
    # End test_geometry_types function

    @mark.zm
    @mark.parametrize('source_name', [
        'hydro_a',
        'hydro_z_a',
        'hydro_zm_a',
        'hydro_m_a',
    ])
    def test_zm_settings(self, ntdb_zm_small, mem_gpkg, source_name):
        """
        Test feature to 3D by attribute with output ZM settings
        """
        source = ntdb_zm_small[source_name]
        target = FeatureClass(mem_gpkg, name=f'{source_name}_3d_settings')

        with (Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.DISABLED),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED)):
            result = feature_to_3d_by_attribute(
                source, target, height_field='ACCURACY')

        assert result.has_z is True
        assert result.has_m is True
    # End test_zm_settings function



# End TestFeatureTo3DByAttribute


if __name__ == '__main__':  # pragma: no cover
    pass
