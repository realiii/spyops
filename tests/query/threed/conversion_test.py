# -*- coding: utf-8 -*-
"""
Tests for 3D Conversion Query Classes
"""


from fudgeo import FeatureClass, Field
from fudgeo.enumeration import SQLFieldType
from pytest import mark

from spyops.environment import OutputMOption, OutputZOption, Setting
from spyops.environment.context import Swap
from spyops.geometry.zassign import GEOMETRY_ASSIGN_Z
from spyops.query.threed.conversion import QueryFeatureTo3DByAttribute


pytestmark = [mark.query, mark.threed]


class TestQueryFeatureTo3DByAttribute:
    """
    Test Query Feature to 3D by Attribute
    """
    def test_select_and_unique_fields(self, world_features, mem_gpkg):
        """
        Test select and unique fields
        """
        source = world_features['lakes_a']
        target = FeatureClass(mem_gpkg, name='test_target')
        where_clause = 'fid <= 3'
        query = QueryFeatureTo3DByAttribute(
            source, target=target,
            height_field=Field('SURF_ELEV', data_type=SQLFieldType.mediumint),
            where_clause=where_clause)

        select = query.select
        assert select == query.select_with_fid
        assert source.geometry_column_name in select
        assert source.primary_key_field.name in select
        assert where_clause in select
        excluded = {
            source.geometry_column_name.casefold(),
            source.primary_key_field.name.casefold(),
        }
        field_names = [
            field.name for field in source.fields
            if field.name.casefold() not in excluded]
        assert [field.name for field in query._get_unique_fields()] == [
            'ORIG_FID', *field_names]
    # End test_select_and_unique_fields method

    def test_height_getter(self, world_features, mem_gpkg):
        """
        Test height getter accounts for geometry and FID columns
        """
        source = world_features['lakes_a']
        target = FeatureClass(mem_gpkg, name='test_target')
        height_field = Field('SURF_ELEV', data_type=SQLFieldType.mediumint)
        query = QueryFeatureTo3DByAttribute(
            source, target=target, height_field=height_field,
            where_clause='')
        values = {
            field.name.casefold(): index * 10
            for index, field in enumerate(query._get_unique_fields()[1:], start=1)
        }
        feature = (None, 42, *values.values())

        assert query.height_getter(feature) == values[height_field.name.casefold()]
    # End test_height_getter method

    @mark.parametrize('fixture_name, source_name, m_option, expected_m, expected_different', [
        ('world_features', 'lakes_a', OutputMOption.SAME, False, True),
        ('world_features', 'lakes_a', OutputMOption.ENABLED, True, True),
        ('ntdb_zm_small', 'transmission_zm_l', OutputMOption.SAME, True, False),
        ('ntdb_zm_small', 'transmission_zm_l', OutputMOption.DISABLED, False, True),
    ])
    def test_zm_config(
            self, request, mem_gpkg, fixture_name, source_name, m_option,
            expected_m, expected_different):
        """
        Test output is always Z enabled and respects M settings
        """
        source = request.getfixturevalue(fixture_name)[source_name]
        target = FeatureClass(mem_gpkg, name='test_target')
        height_field = Field('SURF_ELEV', data_type=SQLFieldType.mediumint)
        query = QueryFeatureTo3DByAttribute(
            source, target=target, height_field=height_field,
            where_clause='')

        with (Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.DISABLED),
              Swap(Setting.OUTPUT_M_OPTION, m_option)):
            config = query.zm_config

        assert config.z_enabled is True
        assert config.m_enabled is expected_m
        assert config.is_different is expected_different
    # End test_zm_config method

    @mark.parametrize('fixture_name, source_name', [
        ('world_features', 'lakes_a'),
        ('ntdb_zm_small', 'transmission_zm_l'),
    ])
    def test_assigner(self, request, mem_gpkg, fixture_name, source_name):
        """
        Test assignment function for source geometry and M dimensions
        """
        source = request.getfixturevalue(fixture_name)[source_name]
        target = FeatureClass(mem_gpkg, name='test_target')
        height_field = Field('SURF_ELEV', data_type=SQLFieldType.mediumint)
        query = QueryFeatureTo3DByAttribute(
            source, target=target, height_field=height_field,
            where_clause='')
        assigner = query.assigner

        assert assigner.func is GEOMETRY_ASSIGN_Z[source.shape_type]
        assert assigner.keywords == {'has_m': source.has_m}
    # End test_assigner method
# End TestQueryFeatureTo3DByAttribute class


if __name__ == '__main__':  # pragma: no cover
    pass
