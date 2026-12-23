# -*- coding: utf-8 -*-
"""
Tests for General Data Management
"""


from fudgeo import FeatureClass, Table
from pytest import mark, raises

from spyops.crs.constant import WGS84
from spyops.environment import Extent, OutputMOption, OutputZOption, Setting
from spyops.environment.context import Swap
from spyops.management import (
    append, copy, delete, delete_identical, find_identical, rename, sort)
from spyops.shared.enumeration import (
    FieldCompareOption, FieldMatchOption, SpatialSortOption)
from spyops.shared.exception import SchemaCheckError
from spyops.shared.field import ORIG_FID, REASON, REPEAT_FID
from spyops.shared.sort import Ascending, Descending


pytestmark = [mark.management, mark.general]


def test_copy(ntdb_zm_small, mem_gpkg):
    """
    Test copy function
    """
    source = ntdb_zm_small['hydro_zm_a']
    target_name = 'hydro_a_copy'
    with Swap(Setting.CURRENT_WORKSPACE, mem_gpkg):
        result = copy(source, target_name)
    assert result is not None
    assert isinstance(result, FeatureClass)
    assert result.name == target_name
    assert len(result) == len(source)
    assert result.has_z == source.has_z
    assert result.has_m == source.has_m
    assert result.spatial_reference_system == source.spatial_reference_system
# End test_copy function


def test_delete(ntdb_zm_small, mem_gpkg):
    """
    Test delete function
    """
    source = ntdb_zm_small['hydro_zm_a']
    target_name = 'hydro_a_copy'
    with Swap(Setting.CURRENT_WORKSPACE, mem_gpkg):
        result = copy(source, target_name)
        result = delete([result])
        assert result is True
        result = copy(source, target_name)
        result = delete([result] * 2)
        assert result is True
        result = delete([])
        assert result is False
# End test_delete function


def test_rename(ntdb_zm_small, mem_gpkg):
    """
    Test rename function
    """
    source = ntdb_zm_small['hydro_zm_a']
    target_name = 'hydro_a_copy'
    with Swap(Setting.CURRENT_WORKSPACE, mem_gpkg):
        copy(source, target_name)
        name = 'hydro_a_copy_2'
        rename(target_name, name)
        assert isinstance(mem_gpkg[name], FeatureClass)
# End test_rename function


class TestFindIdentical:
    """
    Test Find Identical
    """
    @mark.parametrize('fc_name, include, expected', [
        ('point_p', True, [
            (2, 3),
            (4, 5), (4, 6),
            (7, 8), (7, 9), (7, 10),
            (11, 12), (11, 13), (11, 14), (11, 15)]),
        ('point_p', False, [
            (16, 17), (16, 18), (16, 19), (16, 20),
            (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7), (1, 8),
            (1, 9), (1, 10), (1, 11), (1, 12), (1, 13), (1, 14), (1, 15)]),
        ('multipoint_mp', True, [
            (34, 35),  (34, 36), (34, 37), (34, 38),
            (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7), (1, 8),
            (9, 10), (9, 11), (9, 12), (9, 13), (9, 14), (9, 15),
            (16, 17), (16, 18), (16, 19), (16, 20), (16, 21),
            (22, 23), (22, 24), (22, 25), (22, 26),
            (27, 28), (27, 29), (27, 30)]),
        ('multipoint_mp', False, [
            (34, 35),  (34, 36), (34, 37), (34, 38),
            (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7), (1, 8),
            (9, 10), (9, 11), (9, 12), (9, 13), (9, 14), (9, 15),
            (16, 17), (16, 18), (16, 19), (16, 20), (16, 21),
            (22, 23), (22, 24), (22, 25), (22, 26),
            (27, 28), (27, 29), (27, 30)]),
        ('linestring_l', True, [
            (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7), (1, 8), (1, 9), (1, 10),
            (11, 12), (11, 13), (11, 14), (11, 15), (11, 16), (11, 17), (11, 18), (11, 19),
            (20, 21), (20, 22), (20, 23), (20, 24), (20, 25), (20, 26), (20, 27),
            (28, 29), (28, 30), (28, 31), (28, 32), (28, 33), (28, 34),
            (35, 36), (35, 37), (35, 38), (35, 39), (35, 40)]),
        ('linestring_l', False, [
            (41, 42),
            (47, 50),
            (44, 45), (44, 46),
            (51, 52), (51, 53), (51, 54), (51, 55),
            (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7), (1, 8), (1, 9), (1, 10),
            (11, 12), (11, 13), (11, 14), (11, 15), (11, 16), (11, 17), (11, 18), (11, 19),
            (20, 21), (20, 22), (20, 23), (20, 24), (20, 25), (20, 26), (20, 27),
            (28, 29), (28, 30), (28, 31), (28, 32), (28, 33), (28, 34),
            (35, 36), (35, 37), (35, 38), (35, 39), (35, 40)]),
        ('multilinestring_ml', True, [
            (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7), (1, 8), (1, 9), (1, 10),
            (11, 12), (11, 13), (11, 14), (11, 15), (11, 16), (11, 17), (11, 18), (11, 19),
            (20, 21), (20, 22), (20, 23), (20, 24), (20, 25), (20, 26), (20, 27),
            (28, 29), (28, 30), (28, 31), (28, 32), (28, 33), (28, 34),
            (35, 36), (35, 37), (35, 38), (35, 39), (35, 40)]),
        ('multilinestring_ml', False, [
            (43, 46),
            (47, 48), (47, 49), (47, 50), (47, 51),
            (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7), (1, 8), (1, 9),
            (1, 10), (1, 11), (1, 12), (1, 13), (1, 14), (1, 15), (1, 16),
            (1, 17), (1, 18), (1, 19), (1, 20), (1, 21), (1, 22), (1, 23),
            (1, 24), (1, 25), (1, 26), (1, 27), (1, 28), (1, 29), (1, 30),
            (1, 31), (1, 32), (1, 33), (1, 34), (1, 35), (1, 36), (1, 37),
            (1, 38), (1, 39), (1, 40)]),
        ('polygon_a', True, [
            (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7),
            (8, 9), (8, 10), (8, 11)]),
        ('polygon_a', False, [
            (18, 19), (18, 20), (18, 21), (18, 22), (18, 23), (18, 24), (18, 25), (18, 26), (18, 27),
            (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7), (1, 8), (1, 9), (1, 10), (1, 11)]),
        ('multipolygon_ma', True, [
            (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7),
            (8, 9), (8, 10), (8, 11),
            (33, 34), (33, 35)]),
        ('multipolygon_ma', False, [
            (18, 19), (18, 20), (18, 21), (18, 22), (18, 23), (18, 24), (18, 25), (18, 26), (18, 27),
            (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 7), (1, 8), (1, 9), (1, 10), (1, 11),
            (33, 34), (33, 35)]),
    ])
    def test_2d(self, identical, mem_gpkg, fc_name, include, expected):
        """
        Test find identical
        """
        source = identical[fc_name]
        target = Table(mem_gpkg, name='repeats')
        find_identical(source, target, fields=[REASON], include_geometry=include)
        cursor = target.select([ORIG_FID, REPEAT_FID])
        assert cursor.fetchall() == expected
    # End test_2d method

    def test_where_clause(self, identical, mem_gpkg):
        """
        Test where clause
        """
        source = identical['point_p']
        target = Table(mem_gpkg, name='repeats')
        find_identical(source, target, fields=[REASON], include_geometry=True,
                       where_clause='fid <= 5')
        cursor = target.select([ORIG_FID, REPEAT_FID])
        assert cursor.fetchall() == [(2, 3), (4, 5)]
    # End test_where_clause method

    @mark.parametrize('include, expected', [
        (True, 0),
        (False, 373),
    ])
    def test_multiple_columns(self, ntdb_zm_small, mem_gpkg, include, expected):
        """
        Test multiple fields
        """
        source = ntdb_zm_small['hydro_zm_a']
        target = Table(mem_gpkg, name='repeats')
        names = 'PART_ID', 'ENTITY', 'ENTITY_NAME', 'VALDATE', 'CODE'
        find_identical(source, target, fields=names, include_geometry=include)
        assert len(target) == expected
    # End test_multiple_columns method

    @mark.parametrize('include, expected', [
        (True, 0),
        (False, 231),
    ])
    def test_extent(self, ntdb_zm_small, mem_gpkg, include, expected):
        """
        Test extent
        """
        source = ntdb_zm_small['hydro_zm_a']
        target = Table(mem_gpkg, name='repeats')
        names = 'PART_ID', 'ENTITY', 'ENTITY_NAME', 'VALDATE', 'CODE'
        with Swap(Setting.EXTENT, Extent.from_bounds(-114.5, 51., -114.25, 51.25, crs=WGS84)):
            find_identical(source, target, fields=names, include_geometry=include)
        assert len(target) == expected
    # End test_extent method
# End TestFindIdentical class


class TestDeleteIdentical:
    """
    Test Delete Identical
    """
    @mark.parametrize('fc_name, include, pre_count, post_count', [
        ('point_p', True, 20, 10),
        ('point_p', False, 20, 2),
        ('multipoint_mp', True, 38, 9),
        ('multipoint_mp', False, 38, 9),
        ('linestring_l', True, 55, 20),
        ('linestring_l', False, 55, 12),
        ('multilinestring_ml', True, 54, 19),
        ('multilinestring_ml', False, 54, 10),
        ('polygon_a', True, 30, 21),
        ('polygon_a', False, 30, 11),
        ('multipolygon_ma', True, 36, 25),
        ('multipolygon_ma', False, 36, 15),
    ])
    def test_2d(self, identical, mem_gpkg, fc_name, include, pre_count, post_count):
        """
        Test delete identical
        """
        source = identical[fc_name].copy(fc_name, geopackage=mem_gpkg)
        assert len(source) == pre_count
        delete_identical(source, fields=[REASON], include_geometry=include)
        assert len(source) == post_count
    # End test_2d method

    def test_where_clause(self, identical, mem_gpkg):
        """
        Test where clause
        """
        source = identical['point_p'].copy('point_p', geopackage=mem_gpkg)
        delete_identical(source, fields=[REASON], include_geometry=True,
                         where_clause='fid <= 5')
        assert len(source) == 18
    # End test_where_clause method

    @mark.parametrize('include, count', [
        (True, 382),
        (False, 9),
    ])
    def test_multiple_columns(self, ntdb_zm_small, mem_gpkg, include, count):
        """
        Test multiple fields
        """
        name = 'hydro_zm_a'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        assert len(source) == 382
        names = 'PART_ID', 'ENTITY', 'ENTITY_NAME', 'VALDATE', 'CODE'
        delete_identical(source, fields=names, include_geometry=include)
        assert len(source) == count
    # End test_multiple_columns method

    @mark.parametrize('include, count', [
        (True, 382),
        (False, 151),
    ])
    def test_extent(self, ntdb_zm_small, mem_gpkg, include, count):
        """
        Test extent
        """
        name = 'hydro_zm_a'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        assert len(source) == 382
        names = 'PART_ID', 'ENTITY', 'ENTITY_NAME', 'VALDATE', 'CODE'
        with Swap(Setting.EXTENT, Extent.from_bounds(-114.5, 51., -114.25, 51.25, crs=WGS84)):
            delete_identical(source, fields=names, include_geometry=include)
        assert len(source) == count
    # End test_extent method
# End TestDeleteIdentical class


class TestSort:
    """
    Test sort
    """
    @mark.parametrize('sorts, orig_fid', [
        ([], 1),
        (Ascending('point_x'), 1475),
        ([Descending('point_x'), Ascending('feature_id')], 11674),
    ])
    def test_table(self, inputs, mem_gpkg, sorts, orig_fid):
        """
        Test table
        """
        source = inputs['xyzm_table']
        target = Table(mem_gpkg, name='xyzm_table_sort')
        tbl = sort(source, target, sort_fields=sorts)
        cursor = tbl.select([ORIG_FID], limit=1)
        assert cursor.fetchone() == (orig_fid,)
    # End test_table method

    def test_table_where_clause(self, inputs, mem_gpkg):
        """
        Test table where clause
        """
        source = inputs['xyzm_table']
        target = Table(mem_gpkg, name='xyzm_table_sort')
        tbl = sort(source, target, sort_fields=[], where_clause='fid <= 5')
        orig_fids = tbl.select([ORIG_FID]).fetchall()
        assert {fid for fid, in orig_fids} == {1, 2, 3, 4, 5}
    # End test_table_where_clause method

    @mark.parametrize('sorts, spatial_order, orig_fid', [
        ([], SpatialSortOption.NONE, 1),
        (Ascending('NAME'), SpatialSortOption.NONE, 16424),
        ([Descending('NAME'), Ascending('SYSTEM')], SpatialSortOption.NONE, 19839),
        ([], SpatialSortOption.UPPER_RIGHT_ASCENDING, 17891),
        ([], SpatialSortOption.LOWER_RIGHT_DESCENDING, 19650),
        (Ascending('NAME'), SpatialSortOption.UPPER_LEFT_ASCENDING, 17891),
        ([Descending('NAME'), Ascending('SYSTEM')], SpatialSortOption.LOWER_LEFT_DESCENDING, 19650),
    ])
    def test_feature_class(self, inputs, mem_gpkg, sorts, spatial_order, orig_fid):
        """
        Test feature class
        """
        source = inputs['river_p']
        target = FeatureClass(mem_gpkg, name='river_p_sort')
        fc = sort(source, target, sort_fields=sorts,
                  spatial_sort_option=spatial_order)
        cursor = fc.select([ORIG_FID], include_geometry=False, limit=1)
        assert cursor.fetchone() == (orig_fid,)
    # End test_feature_class method

    def test_feature_class_where_clause(self, inputs, mem_gpkg):
        """
        Test feature class where clause
        """
        source = inputs['river_p']
        target = FeatureClass(mem_gpkg, name='river_p_sort')
        fc = sort(source, target, sort_fields=[],
                  where_clause='fid <= 5')
        orig_fids = fc.select([ORIG_FID], include_geometry=False).fetchall()
        assert {fid for fid, in orig_fids} == {1, 2, 3, 4, 5}
    # End test_feature_class_where_clause method

    @mark.parametrize('sorts, spatial_order, orig_fid', [
        ([], SpatialSortOption.NONE, 1),
        (Ascending('NAME'), SpatialSortOption.NONE, 16424),
        ([Descending('NAME'), Ascending('SYSTEM')], SpatialSortOption.NONE, 19839),
        ([], SpatialSortOption.UPPER_RIGHT_ASCENDING, 17891),
        ([], SpatialSortOption.LOWER_RIGHT_DESCENDING, 19650),
        (Ascending('NAME'), SpatialSortOption.UPPER_LEFT_ASCENDING, 17891),
        ([Descending('NAME'), Ascending('SYSTEM')], SpatialSortOption.LOWER_LEFT_DESCENDING, 19650),
    ])
    def test_feature_class(self, inputs, mem_gpkg, sorts, spatial_order, orig_fid):
        """
        Test feature class
        """
        source = inputs['river_p']
        target = FeatureClass(mem_gpkg, name='river_p_sort')

        fc = sort(source, target, sort_fields=sorts,
                  spatial_sort_option=spatial_order)
        cursor = fc.select([ORIG_FID], include_geometry=False, limit=1)
        assert cursor.fetchone() == (orig_fid,)
    # End test_feature_class method

    @mark.zm
    @mark.parametrize('sorts, spatial_order, orig_fid', [
        ([], SpatialSortOption.NONE, 768),
        (Ascending('NAME'), SpatialSortOption.NONE, 6345),
        ([Descending('NAME'), Ascending('SYSTEM')], SpatialSortOption.NONE, 5625),
        ([], SpatialSortOption.UPPER_RIGHT_ASCENDING, 20055),
        ([], SpatialSortOption.LOWER_RIGHT_DESCENDING, 873),
        (Ascending('NAME'), SpatialSortOption.UPPER_LEFT_ASCENDING, 20055),
        ([Descending('NAME'), Ascending('SYSTEM')], SpatialSortOption.LOWER_LEFT_DESCENDING, 873),
    ])
    def test_extent(self, inputs, mem_gpkg, sorts, spatial_order, orig_fid):
        """
        Test extent
        """
        source = inputs['river_p']
        target = FeatureClass(mem_gpkg, name='river_p_sort')
        with (Swap(Setting.EXTENT, Extent.from_bounds(-180, 0, 0, 90, crs=WGS84)),
              Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED)):
            fc = sort(source, target, sort_fields=sorts,
                      spatial_sort_option=spatial_order)
            cursor = fc.select([ORIG_FID], include_geometry=False, limit=1)
            assert cursor.fetchone() == (orig_fid,)
            assert fc.has_z
            assert fc.has_m
    # End test_extent method
# End TestSort class


class TestAppend:
    """
    Test Append
    """
    @mark.parametrize('source_name, target_name, match_option, compare_option, throws, count', [
        ('airports_mp_p', 'airports_p', FieldMatchOption.TEST, FieldCompareOption.STRICT, True, 3500),
        ('airports_mp_p', 'airports_p', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.STRICT, False, 3500),
        ('airports_mp_p', 'airports_p', FieldMatchOption.NO_TEST, FieldCompareOption.STRICT, False, 7000),
        ('airports_mp_p', 'airports_p', FieldMatchOption.TEST, FieldCompareOption.COMPATIBLE, True, 3500),
        ('airports_mp_p', 'airports_p', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.COMPATIBLE, False, 3500),
        ('airports_mp_p', 'airports_p', FieldMatchOption.NO_TEST, FieldCompareOption.COMPATIBLE, False, 7000),
        ('airports_p', 'airports_p', FieldMatchOption.TEST, FieldCompareOption.STRICT, False, 7000),
        ('airports_p', 'airports_p', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.STRICT, False, 7000),
        ('airports_p', 'airports_p', FieldMatchOption.NO_TEST, FieldCompareOption.STRICT, False, 7000),
    ])
    def test_append_feature_class(self, world_features, mem_gpkg, source_name, target_name, match_option, compare_option, throws, count):
        """
        Test append using feature classes
        """
        source = world_features[source_name]
        target = world_features[target_name].copy(name=target_name, geopackage=mem_gpkg)
        if throws:
            with raises(SchemaCheckError):
                append(source, target, field_match_option=match_option,
                       field_compare_option=compare_option)
        else:
            append(source, target, field_match_option=match_option,
                   field_compare_option=compare_option)
        assert len(target) == count
    # End test_append_partial_match_feature_class method

    @mark.parametrize('source_name, target_name, match_option, compare_option, throws, count', [
        ('admin', 'disputed_boundaries', FieldMatchOption.TEST, FieldCompareOption.STRICT, True, 561),
        ('admin', 'disputed_boundaries', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.STRICT, False, 561),
        ('admin', 'disputed_boundaries', FieldMatchOption.NO_TEST, FieldCompareOption.STRICT, False, 6385),
        ('admin', 'disputed_boundaries', FieldMatchOption.TEST, FieldCompareOption.COMPATIBLE, True, 561),
        ('admin', 'disputed_boundaries', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.COMPATIBLE, False, 561),
        ('admin', 'disputed_boundaries', FieldMatchOption.NO_TEST, FieldCompareOption.COMPATIBLE, False, 6385),
        ('admin', 'admin', FieldMatchOption.TEST, FieldCompareOption.STRICT, False, 11648),
        ('admin', 'admin', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.STRICT, False, 11648),
        ('admin', 'admin', FieldMatchOption.NO_TEST, FieldCompareOption.STRICT, False, 11648),
    ])
    def test_append_table(self, world_tables, mem_gpkg, source_name, target_name, match_option, compare_option, throws, count):
        """
        Test append using tables
        """
        source = world_tables[source_name]
        target = world_tables[target_name].copy(name=target_name, geopackage=mem_gpkg)
        if throws:
            with raises(SchemaCheckError):
                append(source, target, field_match_option=match_option,
                       field_compare_option=compare_option)
        else:
            append(source, target, field_match_option=match_option,
                   field_compare_option=compare_option)
        assert len(target) == count
    # End test_append_table method

    @mark.parametrize('source_name, target_name, match_option, compare_option, count', [
        ('hydro_4617_a', 'hydro_a', FieldMatchOption.TEST, FieldCompareOption.STRICT, 764),
        ('hydro_4617_a', 'hydro_a', FieldMatchOption.NO_TEST, FieldCompareOption.STRICT, 764),
        ('hydro_4617_a', 'hydro_a', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.STRICT, 764),
        ('hydro_6654_z_a', 'hydro_a', FieldMatchOption.NO_TEST, FieldCompareOption.STRICT, 764),
        ('hydro_6654_z_a', 'hydro_a', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.STRICT, 382),
        ('hydro_lcc_a', 'hydro_4617_zm_a', FieldMatchOption.NO_TEST, FieldCompareOption.STRICT, 764),
        ('hydro_lcc_a', 'hydro_4617_zm_a', FieldMatchOption.TEST_AND_SKIP, FieldCompareOption.STRICT, 382),
    ])
    def test_zm_and_crs(self, ntdb_zm_small, mem_gpkg, source_name, target_name, match_option, compare_option, count):
        """
        Test ZM and CRS
        """
        source = ntdb_zm_small[source_name]
        target = ntdb_zm_small[target_name].copy(name=target_name, geopackage=mem_gpkg)
        append(source, target, field_match_option=match_option,
               field_compare_option=compare_option)
        assert len(target) == count
    # End test_zm_and_crs method
# End TestAppend class


if __name__ == '__main__':  # pragma: no cover
    pass
