# -*- coding: utf-8 -*-
"""
Test for General Query classes
"""


from fudgeo import FeatureClass, Field, Table
from fudgeo.enumeration import FieldType
from pytest import mark

from spyops.crs.constant import WGS84
from spyops.environment import Extent, Setting
from spyops.environment.context import Swap
from spyops.query.management.general import (
    QueryAppendFeatureClass, QueryAppendTable, QueryFindIdenticalFeatureClass,
    QueryFindIdenticalTable, QuerySortFeatureClass, QuerySortTable)
from spyops.shared.enumeration import (
    FieldCompareOption, FieldMatchOption,
    SpatialSortOption)
from spyops.shared.field import POINT_X, REASON
from spyops.shared.sort import Ascending, Descending

pytestmark = [mark.general, mark.query, mark.management]


class TestQueryFindIdenticalTable:
    """
    Test Query Find Identical Table
    """
    def test_select(self):
        """
        Test select
        """
        query = QueryFindIdenticalTable(None, None, [])
        assert not query.select
    # End test_select method

    def test_has_zm(self):
        """
        Test Has ZM
        """
        query = QueryFindIdenticalTable(None, None, [])
        assert query.has_zm == (False, False)
    # End test_has_zm method
# End TestQueryFindIdenticalTable class


class TestQueryFindIdenticalFeatureClass:
    """
    Test Query Find Identical Feature Class
    """
    def test_select(self, identical):
        """
        Test select
        """
        source = identical['point_p']
        query = QueryFindIdenticalFeatureClass(
            source, target=None, fields=[REASON], include_geometry=False,
            xy_tolerance=None, z_tolerance=None, m_tolerance=None)
        assert not query.select
        query = QueryFindIdenticalFeatureClass(
            source, target=None, fields=[REASON], include_geometry=True,
            xy_tolerance=None, z_tolerance=None, m_tolerance=None)
        assert query.select
    # End test_select method

    @mark.parametrize('fc_name, expected', [
        ('hydro_a', (False, False)),
        ('hydro_m_a', (False, True)),
        ('hydro_zm_a', (True, True)),
    ])
    def test_has_zm(self, ntdb_zm_small, fc_name, expected):
        """
        Test Has ZM
        """
        source = ntdb_zm_small[fc_name]
        query = QueryFindIdenticalFeatureClass(
            source, target=None, fields=[REASON], include_geometry=False,
            xy_tolerance=None, z_tolerance=None, m_tolerance=None)
        assert query.has_zm == expected
    # End test_has_zm method

    def test_grid_size(self, identical):
        """
        Test Grid Size
        """
        source = identical['point_p']
        query = QueryFindIdenticalFeatureClass(
            source, target=None, fields=[REASON], include_geometry=False,
            xy_tolerance=100, z_tolerance=None, m_tolerance=None)
        assert query.grid_size == 100
    # End test_grid_size method
# End TestQueryFindIdenticalFeatureClass class


class TestQuerySortTable:
    """
    Test Query Sort Table
    """
    def test_get_unique_fields(self, inputs):
        """
        Test get unique fields
        """
        source = inputs['xyzm_table']
        query = QuerySortTable(
            source, target=None, sort_fields=[], where_clause='')
        assert [f.name for f in query._get_unique_fields()] == [
            'ORIG_FID', 'FEATURE_ID', 'PART_ID', 'ENTITY', 'ENTITY_NAME',
            'VALDATE', 'PROVIDER', 'DATANAME', 'ACCURACY', 'FILE_NAME', 'CODE',
            'POINT_X', 'POINT_Y', 'POINT_Z', 'POINT_M']
    # End test_get_unique_fields method

    def test_select_sans_sort(self, inputs):
        """
        Test select sans sorting fields
        """
        source = inputs['xyzm_table']
        query = QuerySortTable(
            source, target=None, sort_fields=[], where_clause='')
        sql = query.select
        assert 'ORDER BY' not in sql
        assert sql.strip().startswith(
            'SELECT fid, FEATURE_ID, PART_ID, ENTITY, ENTITY_NAME')
    # End test_select_sans_sort method

    def test_select_with_sort(self, inputs):
        """
        Test select with sorting fields
        """
        source = inputs['xyzm_table']
        fld = Field('FEATURE_ID', data_type=FieldType.integer)
        fields = Descending(fld), Ascending(POINT_X)
        query = QuerySortTable(
            source, target=None, sort_fields=fields, where_clause='')
        sql = query.select
        assert 'ORDER BY' in sql
        assert 'FEATURE_ID DESC, POINT_X ASC' in sql
        assert sql.strip().startswith(
            'SELECT fid, FEATURE_ID, PART_ID, ENTITY, ENTITY_NAME')
    # End test_select_with_sort method

    def test_insert(self, inputs, mem_gpkg):
        """
        Test insert
        """
        source = inputs['xyzm_table']
        target = Table(geopackage=mem_gpkg, name='sorted_table')
        query = QuerySortTable(
            source, target=target, sort_fields=[], where_clause='')
        sql = query.insert
        assert 'INTO sorted_table(ORIG_FID, FEATURE_ID, PART_ID' in sql
    # End test_insert method
# End TestQuerySortTable class


class TestQuerySortFeatureClass:
    """
    Test Query Sort Feature Class
    """
    def test_get_unique_fields(self, inputs):
        """
        Test get unique fields
        """
        source = inputs['river_p']
        query = QuerySortFeatureClass(
            source, target=None, sort_fields=[],
            spatial_sort_option=SpatialSortOption.NONE, where_clause='')
        assert [f.name for f in query._get_unique_fields()] == [
            'ORIG_FID', 'NAME', 'SYSTEM', 'vertex_index', 'vertex_part',
            'vertex_part_index', 'distance', 'angle']
    # End test_get_unique_fields method

    def test_select_sans_sort(self, inputs):
        """
        Test select sans sorting fields
        """
        source = inputs['river_p']
        query = QuerySortFeatureClass(
            source, target=None, sort_fields=[],
            spatial_sort_option=SpatialSortOption.NONE, where_clause='')
        sql = query.select
        assert 'ORDER BY' not in sql
        assert sql.strip().startswith(
            'SELECT geom "[WKBPoint]", fid, NAME, SYSTEM')
    # End test_select_sans_sort method

    def test_select_sans_sort_extent(self, inputs):
        """
        Test select sans sorting fields + extent
        """
        source = inputs['river_p']
        with Swap(Setting.EXTENT, Extent.from_bounds(-180, 0, 0, 90, crs=WGS84)):
            query = QuerySortFeatureClass(
                source, target=None, sort_fields=[],
                spatial_sort_option=SpatialSortOption.NONE, where_clause='')
            sql = query.select
            assert 'ORDER BY' not in sql
            assert sql.strip().startswith(
                'SELECT geom "[WKBPoint]", fid, NAME, SYSTEM')
            assert 'minx <= 0.0' in sql
    # End test_select_sans_sort_extent method

    def test_select_sans_sort_and_spatial(self, inputs):
        """
        Test select sans sorting fields with spatial
        """
        source = inputs['river_p']
        query = QuerySortFeatureClass(
            source, target=None, sort_fields=[],
            spatial_sort_option=SpatialSortOption.UPPER_RIGHT_ASCENDING,
            where_clause='')
        sql = query.select
        assert 'A.*' in sql
        assert 'ORDER BY' in sql
        assert 'B.maxy DESC, B.maxx DESC' in sql
        assert 'ORDER BY' in sql
        assert sql.strip().startswith(
            'SELECT geom "[WKBPoint]", fid, NAME, SYSTEM')
        assert 'WHERE ' not in sql
    # End test_select_sans_sort_and_spatial method

    def test_select_sans_sort_and_spatial_extent(self, inputs):
        """
        Test select sans sorting fields with spatial + extent
        """
        source = inputs['river_p']
        with Swap(Setting.EXTENT, Extent.from_bounds(-180, 0, 0, 90, crs=WGS84)):
            query = QuerySortFeatureClass(
                source, target=None, sort_fields=[],
                spatial_sort_option=SpatialSortOption.UPPER_RIGHT_ASCENDING,
                where_clause='')
            sql = query.select
            assert 'A.*' in sql
            assert 'ORDER BY' in sql
            assert 'B.maxy DESC, B.maxx DESC' in sql
            assert 'ORDER BY' in sql
            assert sql.strip().startswith(
                'SELECT geom "[WKBPoint]", fid, NAME, SYSTEM')
            assert 'WHERE ' in sql
            assert 'minx <= 0.0' in sql
    # End test_select_sans_sort_and_spatial_extent method

    def test_select_with_sort(self, inputs):
        """
        Test select with sorting fields
        """
        source = inputs['river_p']
        fields = (Descending(Field('NAME', data_type=FieldType.text)),
                  Ascending(Field('vertex_index', data_type=FieldType.integer)))
        query = QuerySortFeatureClass(
            source, target=None, sort_fields=fields,
            spatial_sort_option=SpatialSortOption.NONE, where_clause='')
        sql = query.select
        assert 'ORDER BY' in sql
        assert 'NAME DESC, vertex_index ASC' in sql
        assert sql.strip().startswith(
            'SELECT geom "[WKBPoint]", fid, NAME, SYSTEM')
    # End test_select_with_sort method

    def test_select_with_sort_and_spatial(self, inputs):
        """
        Test select with sorting fields and spatial
        """
        source = inputs['river_p']
        fields = (Descending(Field('NAME', data_type=FieldType.text)),
                  Ascending(Field('vertex_index', data_type=FieldType.integer)))
        query = QuerySortFeatureClass(
            source, target=None, sort_fields=fields,
            spatial_sort_option=SpatialSortOption.UPPER_RIGHT_ASCENDING,
            where_clause='')
        sql = query.select
        assert 'A.*' in sql
        assert 'ORDER BY' in sql
        assert 'B.maxy DESC, B.maxx DESC, ' in sql
        assert 'A.NAME DESC, A.vertex_index ASC' in sql
        assert sql.strip().startswith(
            'SELECT geom "[WKBPoint]", fid, NAME, SYSTEM')
        assert 'WHERE ' not in sql
    # End test_select_with_sort_and_spatial method

    def test_select_with_sort_and_spatial_and_extent(self, inputs):
        """
        Test select with sorting fields and spatial + extent
        """
        source = inputs['river_p']
        fields = (Descending(Field('NAME', data_type=FieldType.text)),
                  Ascending(Field('vertex_index', data_type=FieldType.integer)))
        with Swap(Setting.EXTENT, Extent.from_bounds(-180, 0, 0, 90, crs=WGS84)):
            query = QuerySortFeatureClass(
                source, target=None, sort_fields=fields,
                spatial_sort_option=SpatialSortOption.UPPER_RIGHT_ASCENDING,
                where_clause='')
            sql = query.select
            assert 'A.*' in sql
            assert 'ORDER BY' in sql
            assert 'B.maxy DESC, B.maxx DESC, ' in sql
            assert 'A.NAME DESC, A.vertex_index ASC' in sql
            assert sql.strip().startswith(
                'SELECT geom "[WKBPoint]", fid, NAME, SYSTEM')
            assert 'WHERE ' in sql
            assert 'minx <= 0.0' in sql
    # End test_select_with_sort_and_spatial_and_extent method

    def test_insert(self, inputs, mem_gpkg):
        """
        Test insert
        """
        source = inputs['river_p']
        target = FeatureClass(geopackage=mem_gpkg, name='sorted_fc')
        query = QuerySortFeatureClass(
            source, target=target, sort_fields=[],
            spatial_sort_option=SpatialSortOption.NONE, where_clause='')
        sql = query.insert
        assert 'INTO sorted_fc(SHAPE, ORIG_FID, NAME, SYSTEM' in sql
    # End test_insert method
# End TestQuerySortFeatureClass class


class TestQueryAppendTable:
    """
    Test Query Append Table
    """
    @mark.parametrize('source_name, target_name, match_option, compare_option, expected', [
        ('cities', 'admin', FieldMatchOption.TEST, FieldCompareOption.STRICT, ''),
        ('cities', 'admin', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.STRICT, ' *'),
        ('cities', 'admin', FieldMatchOption.NO_TEST, FieldCompareOption.STRICT, ''),
        ('cities', 'admin', FieldMatchOption.TEST, FieldCompareOption.COMPATIBLE, ''),
        ('cities', 'admin', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.COMPATIBLE, ' *'),
        ('cities', 'admin', FieldMatchOption.NO_TEST, FieldCompareOption.COMPATIBLE, ''),
    ])
    def test_select_empty(self, world_tables, source_name, target_name, match_option, compare_option, expected):
        """
        Test select empty
        """
        source = world_tables[source_name]
        target = world_tables[target_name]
        query = QueryAppendTable(
            source, target, field_match_option=match_option,
            field_compare_option=compare_option, where_clause='')
        sql = query._select_empty(1)
        if not expected:
            assert not sql
        else:
            assert expected in sql
    # End test_select_empty method

    @mark.parametrize('source_name, target_name, match_option, compare_option, expected', [
        ('cities', 'admin', FieldMatchOption.TEST, FieldCompareOption.STRICT, ' *'),
        ('cities', 'admin', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.STRICT, ' *'),
        ('cities', 'admin', FieldMatchOption.NO_TEST, FieldCompareOption.STRICT, ' *'),
        ('admin', 'admin', FieldMatchOption.TEST, FieldCompareOption.STRICT, ' NAME, COUNTRY,'),
        ('admin', 'admin', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.STRICT, ' NAME, COUNTRY,'),
        ('admin', 'admin', FieldMatchOption.NO_TEST, FieldCompareOption.STRICT, ' NAME, COUNTRY,'),
    ])
    def test_select(self, world_tables, source_name, target_name, match_option, compare_option, expected):
        """
        Test select
        """
        source = world_tables[source_name]
        target = world_tables[target_name]
        query = QueryAppendTable(
            source, target, field_match_option=match_option,
            field_compare_option=compare_option, where_clause='')
        sql = query.select
        if not expected:
            assert not sql
        else:
            assert expected in sql
    # End test_select method
# End TestQueryAppendTable class


class TestQueryAppendFeatureClass:
    """
    Test Query Append Feature Class
    """
    @mark.parametrize('source_name, target_name, match_option, compare_option, expected', [
        ('cities_p', 'admin_a', FieldMatchOption.TEST, FieldCompareOption.STRICT, ''),
        ('cities_p', 'admin_a', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.STRICT, ' *'),
        ('cities_p', 'admin_a', FieldMatchOption.NO_TEST, FieldCompareOption.STRICT, ''),
        ('cities_p', 'admin_a', FieldMatchOption.TEST, FieldCompareOption.COMPATIBLE, ''),
        ('cities_p', 'admin_a', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.COMPATIBLE, ' *'),
        ('cities_p', 'admin_a', FieldMatchOption.NO_TEST, FieldCompareOption.COMPATIBLE, ''),
    ])
    def test_select_empty(self, world_features, source_name, target_name, match_option, compare_option, expected):
        """
        Test select empty
        """
        source = world_features[source_name]
        target = world_features[target_name]
        query = QueryAppendFeatureClass(
            source, target, field_match_option=match_option,
            field_compare_option=compare_option, where_clause='')
        sql = query._select_empty(2)
        if not expected:
            assert not sql
        else:
            assert expected in sql
    # End test_select_empty method

    @mark.parametrize('source_name, target_name, match_option, compare_option, expected', [
        ('airports_p', 'airports_mp_p', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.STRICT, ' *'),
        ('airports_p', 'airports_mp_p', FieldMatchOption.NO_TEST, FieldCompareOption.STRICT, ' SHAPE "[WKBPoint]", ISO_CC'),
        ('airports_p', 'airports_mp_p', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.COMPATIBLE, ' *'),
        ('airports_p', 'airports_mp_p', FieldMatchOption.NO_TEST, FieldCompareOption.COMPATIBLE, ' SHAPE "[WKBPoint]", ISO_CC'),
        ('airports_p', 'admin_a', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.COMPATIBLE, ' *'),
        ('airports_p', 'admin_a', FieldMatchOption.NO_TEST, FieldCompareOption.COMPATIBLE, ' SHAPE "[WKBPoint]", NAME, ISO_CC'),
    ])
    def test_select(self, world_features, source_name, target_name, match_option, compare_option, expected):
        """
        Test select
        """
        source = world_features[source_name]
        target = world_features[target_name]
        query = QueryAppendFeatureClass(
            source, target, field_match_option=match_option,
            field_compare_option=compare_option, where_clause='')
        sql = query.select
        if not expected:
            assert not sql
        else:
            assert expected in sql
    # End test_select method

    @mark.parametrize('source_name, target_name, expected', [
        ('hydro_4617_a', 'hydro_6654_a', (False, False)),
        ('hydro_4617_m_a', 'hydro_6654_a', (False, False)),
        ('hydro_4617_z_a', 'hydro_6654_a', (False, False)),
        ('hydro_4617_zm_a', 'hydro_6654_a', (False, False)),
        ('hydro_4617_a', 'hydro_6654_z_a', (True, False)),
        ('hydro_4617_m_a', 'hydro_6654_m_a', (False, True)),
        ('hydro_4617_z_a', 'hydro_6654_zm_a', (True, True)),
    ])
    def test_has_zm(self, ntdb_zm_small, source_name, target_name, expected):
        """
        Test Has ZM
        """
        source = ntdb_zm_small[source_name]
        target = ntdb_zm_small[target_name]
        query = QueryAppendFeatureClass(
            source, target, field_match_option=FieldMatchOption.NO_TEST,
            field_compare_option=FieldCompareOption.COMPATIBLE, where_clause='')
        assert query._has_zm == expected
    # End test_has_zm method

    @mark.parametrize('source_name, target_name, expected', [
        ('hydro_4617_a', 'hydro_6654_a', (False, False, False)),
        ('hydro_4617_m_a', 'hydro_6654_a', (True, False, False)),
        ('hydro_4617_z_a', 'hydro_6654_a', (True, False, False)),
        ('hydro_4617_zm_a', 'hydro_6654_a', (True, False, False)),
        ('hydro_4617_a', 'hydro_6654_z_a', (True, True, False)),
        ('hydro_4617_m_a', 'hydro_6654_m_a', (False, False, True)),
        ('hydro_4617_z_a', 'hydro_6654_zm_a', (True, True, True)),
    ])
    def test_zm_config(self, ntdb_zm_small, source_name, target_name, expected):
        """
        Test ZM Config
        """
        source = ntdb_zm_small[source_name]
        target = ntdb_zm_small[target_name]
        query = QueryAppendFeatureClass(
            source, target, field_match_option=FieldMatchOption.NO_TEST,
            field_compare_option=FieldCompareOption.COMPATIBLE, where_clause='')
        assert query.zm_config == expected
    # End test_zm_config method

    @mark.parametrize('source_name, target_name', [
        ('hydro_4617_a', 'hydro_6654_a'),
        ('hydro_4617_m_a', 'hydro_6654_a'),
        ('hydro_4617_z_a', 'hydro_6654_a'),
        ('hydro_4617_zm_a', 'hydro_6654_a'),
        ('hydro_4617_a', 'hydro_6654_z_a'),
        ('hydro_4617_m_a', 'hydro_6654_m_a'),
        ('hydro_4617_z_a', 'hydro_6654_zm_a'),
    ])
    def test_source_transformer(self, ntdb_zm_small, source_name, target_name):
        """
        Test source transformer
        """
        source = ntdb_zm_small[source_name]
        target = ntdb_zm_small[target_name]
        query = QueryAppendFeatureClass(
            source, target, field_match_option=FieldMatchOption.NO_TEST,
            field_compare_option=FieldCompareOption.COMPATIBLE, where_clause='')
        assert query.source_transformer is not None
    # End test_source_transformer method

    @mark.parametrize('source_name, target_name, expected', [
        ('hydro_4617_a', 'hydro_6654_a', (False, False, False)),
        ('hydro_4617_m_a', 'hydro_6654_a', (True, False, False)),
        ('hydro_4617_z_a', 'hydro_6654_a', (True, False, False)),
        ('hydro_4617_zm_a', 'hydro_6654_a', (True, False, False)),
        ('hydro_4617_a', 'hydro_6654_z_a', (True, True, False)),
        ('hydro_4617_m_a', 'hydro_6654_m_a', (False, False, True)),
        ('hydro_4617_z_a', 'hydro_6654_zm_a', (True, True, True)),
    ])
    def test_spatial_reference_system(self, ntdb_zm_small, source_name, target_name, expected):
        """
        Test spatial reference system
        """
        source = ntdb_zm_small[source_name]
        target = ntdb_zm_small[target_name]
        query = QueryAppendFeatureClass(
            source, target, field_match_option=FieldMatchOption.NO_TEST,
            field_compare_option=FieldCompareOption.COMPATIBLE, where_clause='')
        assert query.spatial_reference_system == target.spatial_reference_system
    # End test_spatial_reference_system method
# End TestQueryAppendFeatureClass class


if __name__ == '__main__':  # pragma: no cover
    pass
