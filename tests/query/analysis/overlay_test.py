# -*- coding: utf-8 -*-
"""
Test for Overlay Query Classes
"""


from fudgeo import FeatureClass, Field, Table
from fudgeo.enumeration import FieldType
from pytest import mark, param, approx
from shapely import Point
from shapely.strtree import STRtree

from spyops.crs.constant import WGS84
from spyops.environment import Extent
from spyops.environment.context import Swap
from spyops.environment.core import zm_config
from spyops.environment.enumeration import (
    OutputMOption, OutputZOption, Setting)
from spyops.query.analysis.overlay import (
    QueryCountOverlappingFeaturesLine, QueryCountOverlappingFeaturesPoint,
    QueryCountOverlappingFeaturesPolygon, QueryErase, QueryIntersectClassic,
    QueryIntersectPairwise, QuerySymmetricalDifferenceClassic,
    QuerySymmetricalDifferencePairwise, QueryUnionClassic, QueryUnionPairwise,
    QueryUpdate)
from spyops.shared.constant import EMPTY
from spyops.shared.element import copy_element
from spyops.shared.enumeration import AttributeOption, OutputTypeOption
from spyops.shared.field import (
    FC_COUNT, FEAT_COUNT, ORIG_FID, ORIG_NAME, OVERLAP_FID)


pytestmark = [mark.overlay, mark.query, mark.analysis]


class TestErase:
    """
    Test Query Erase
    """
    def test_extent(self, inputs, world_features, mem_gpkg):
        """
        Test extent
        """
        eraser = inputs['eraser_a']
        source = world_features['admin_a']
        target = FeatureClass(geopackage=mem_gpkg, name='test_target')
        query = QueryErase(source=source, operator=eraser, target=target, xy_tolerance=None)
        with Swap(Setting.EXTENT, Extent.from_feature_class(eraser)):
            assert '16.477' in query.select
            assert '(fid NOT IN ' in query.select_disjoint
            assert '(fid IN ' in query.select_disjoint
    # End test_extent method
# End TestErase class


class TestQueryIntersectPairwise:
    """
    Test Query Intersect Pairwise
    """
    @mark.parametrize('option, names', [
        (AttributeOption.ALL, 'geom "[WKBPolygon]", fid, ID, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW'),
        (AttributeOption.ONLY_FID, 'geom "[WKBPolygon]", fid'),
        (AttributeOption.SANS_FID, 'geom "[WKBPolygon]", ID, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW'),
    ])
    def test_field_names_and_count(self, inputs, world_features, mem_gpkg, option, names):
        """
        Test field names and count
        """
        operator = inputs['intersect_a']
        cites = world_features['cities_p']
        target = FeatureClass(geopackage=mem_gpkg, name='cities_1234_p')
        query = QueryIntersectPairwise(
            source=cites, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None,
            output_type_option=OutputTypeOption.SAME)
        *_, select = query._field_names_and_count(operator)
        assert select == names
    # End test_field_names_and_count method

    @mark.parametrize('option, names', [
        (AttributeOption.ALL, [
            'fid_admin_a', 'FEATURE_ID', 'PART_ID', 'NAME', 'COUNTRY',
            'ISO_CODE', 'ISO_CC', 'ISO_SUB', 'ADMINTYPE', 'DISPUTED', 'NOTES',
            'AUTONOMOUS', 'COUNTRYAFF', 'CONTINENT', 'LAND_TYPE', 'LAND_RANK',
            'fid_intersect_a', 'ID', 'NAME_1', 'WHEN', 'EXAMPLE_JSON', 'BOB',
            'NOT_NOW']),
        (AttributeOption.ONLY_FID, ['fid_admin_a', 'fid_intersect_a']),
        (AttributeOption.SANS_FID, [
            'FEATURE_ID', 'PART_ID', 'NAME', 'COUNTRY', 'ISO_CODE', 'ISO_CC',
            'ISO_SUB', 'ADMINTYPE', 'DISPUTED', 'NOTES', 'AUTONOMOUS',
            'COUNTRYAFF', 'CONTINENT', 'LAND_TYPE', 'LAND_RANK', 'ID', 'NAME_1',
            'WHEN', 'EXAMPLE_JSON', 'BOB', 'NOT_NOW']),
    ])
    def test_unique_fields(self, inputs, world_features, mem_gpkg, option, names):
        """
        Test field names and count
        """
        operator = inputs['intersect_a']
        admin = world_features['admin_a']
        target = FeatureClass(geopackage=mem_gpkg, name='adminaaaaaa')
        query = QueryIntersectPairwise(
            source=admin, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None,
            output_type_option=OutputTypeOption.SAME)
        fields = query._get_unique_fields()

        assert [f.name for f in fields] == names
    # End test_unique_fields method

    @mark.parametrize('option, names', [
        (AttributeOption.ALL, [
            'fid_intersect_a', 'ID', 'NAME', 'WHEN', 'EXAMPLE_JSON', 'BOB',
            'NOT_NOW', 'fid_intersect_a_1', 'ID_1', 'NAME_1', 'WHEN_1',
            'EXAMPLE_JSON_1', 'BOB_1', 'NOT_NOW_1']),
        (AttributeOption.ONLY_FID, ['fid_intersect_a', 'fid_intersect_a_1']),
    ])
    def test_unique_fields_same(self, inputs, world_features, mem_gpkg, option, names):
        """
        Test field names and count using same source and operator
        """
        admin = operator = inputs['intersect_a']
        target = FeatureClass(geopackage=mem_gpkg, name='adminaaaaaa')
        query = QueryIntersectPairwise(
            source=admin, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None,
            output_type_option=OutputTypeOption.SAME)
        fields = query._get_unique_fields()

        assert [f.name for f in fields] == names
    # End test_unique_fields_same method

    def test_target_empty(self, inputs, world_features, mem_gpkg):
        """
        Test target empty
        """
        operator = inputs['intersect_a']
        cites = world_features['cities_p']
        target = FeatureClass(geopackage=mem_gpkg, name='cities_____p')
        query = QueryIntersectPairwise(
            source=cites, target=target, operator=operator,
            attribute_option=AttributeOption.ALL, xy_tolerance=None,
            output_type_option=OutputTypeOption.SAME)
        assert isinstance(query.target_empty, FeatureClass)
        assert query.target_empty
        assert not len(query.target_empty)
        assert ' INTO cities_____p' in query.insert
    # End test_target_empty method

    def test_extent(self, world_features, inputs, mem_gpkg):
        """
        Test extent
        """
        operator = inputs['intersect_a']
        cites = world_features['cities_p']
        target = FeatureClass(geopackage=mem_gpkg, name='cities')
        query = QueryIntersectPairwise(
            source=cites, target=target, operator=operator,
            attribute_option=AttributeOption.ALL, xy_tolerance=None,
            output_type_option=OutputTypeOption.SAME)
        with Swap(Setting.EXTENT, Extent.from_bounds(7, 47, 16, 52, crs=WGS84)):
            assert ' 7.0 ' in query.select_source
            assert ' 52.0 ' in query.select_operator
    # End test_extent method
# End TestQueryIntersectPairwise class


class TestQueryIntersectClassic:
    """
    Test Query Intersect Classic
    """
    def test_planarize(self, inputs, mem_gpkg):
        """
        Test Planarize
        """
        query = QueryIntersectClassic(
            inputs['int_flavor_a'], target=None,
            operator=inputs['intersect_a'],
            attribute_option=AttributeOption.ALL, xy_tolerance=None,
            output_type_option=OutputTypeOption.SAME)
        source = query.source
        assert len(source) == 268
        operator = query.operator
        assert len(operator) == 9
    # End test_planarize method

    def test_insert_planarize(self, inputs, mem_gpkg):
        """
        Test Planarize
        """
        query = QueryIntersectClassic(
            inputs['int_flavor_a'],
            target=FeatureClass(geopackage=mem_gpkg, name='lmno'),
            operator=inputs['intersect_a'],
            attribute_option=AttributeOption.ALL, xy_tolerance=None,
            output_type_option=OutputTypeOption.SAME)
        assert 'INTO lmno(SHAPE, fid_int_flavor_a, id, fid_intersect_a,' in query.insert
    # End test_insert_planarize method

    def test_insert_general_planar(self, world_features, mem_gpkg):
        """
        Test insert statement when rolling through general planar
        """
        operator = world_features['cities_p']
        cites = world_features['cities_p']
        target = FeatureClass(geopackage=mem_gpkg, name='ceetees')
        query = QueryIntersectClassic(
            source=cites, target=target, operator=operator,
            attribute_option=AttributeOption.ALL, xy_tolerance=None,
            output_type_option=OutputTypeOption.SAME)
        assert ' INTO ceetees(SHAPE, fid_cities_p, CITY_NAME, GMI_ADMIN, ' in query.insert.strip()
    # End test_insert_general_planar method

    @mark.parametrize('option, names', [
        (AttributeOption.ALL, ['fid', 'SHAPE', 'fid_int_flavor_a', 'id', 'fid_intersect_a', 'ID_1', 'NAME', 'WHEN', 'EXAMPLE_JSON', 'BOB', 'NOT_NOW']),
        (AttributeOption.SANS_FID, ['fid', 'SHAPE', 'id', 'ID_1', 'NAME', 'WHEN', 'EXAMPLE_JSON', 'BOB', 'NOT_NOW']),
        (AttributeOption.ONLY_FID, ['fid', 'SHAPE', 'fid_int_flavor_a', 'fid_intersect_a'] ),
    ])
    def test_target_fields(self, inputs, mem_gpkg, option, names):
        """
        Test field names and count
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        query = QueryIntersectClassic(
            inputs['int_flavor_a'], target=target,
            operator=inputs['intersect_a'],
            attribute_option=option, xy_tolerance=None,
            output_type_option=OutputTypeOption.SAME)
        assert query.target.field_names == names
    # End test_target_fields method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'SELECT SHAPE "[WKBPolygon]", fid_int_flavor_a, id'),
        (AttributeOption.SANS_FID, 'SELECT SHAPE "[WKBPolygon]", id'),
        (AttributeOption.ONLY_FID, 'SELECT SHAPE "[WKBPolygon]", fid_int_flavor_a'),
    ])
    def test_select_source(self, inputs, mem_gpkg, option, sql):
        """
        Test source select sql
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        query = QueryIntersectClassic(
            inputs['int_flavor_a'], target=target,
            operator=inputs['intersect_a'],
            attribute_option=option, xy_tolerance=None,
            output_type_option=OutputTypeOption.SAME)
        assert sql in query.select
    # End test_select_source method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'SELECT SHAPE "[WKBPolygon]", fid_intersect_a, ID, NAME, "WHEN"'),
        (AttributeOption.SANS_FID, 'SELECT SHAPE "[WKBPolygon]", ID, NAME, "WHEN"'),
        (AttributeOption.ONLY_FID, 'SELECT SHAPE "[WKBPolygon]", fid_intersect_a'),
    ])
    def test_select_operator(self, inputs, mem_gpkg, option, sql):
        """
        Test operator select sql
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        query = QueryIntersectClassic(
            inputs['int_flavor_a'], target=target,
            operator=inputs['intersect_a'],
            attribute_option=option, xy_tolerance=None,
            output_type_option=OutputTypeOption.SAME)
        assert sql in query.select_operator
    # End test_select_operator method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, ' INTO all_target(SHAPE, fid_int_flavor_a, id, fid_intersect_a, ID_1'),
        (AttributeOption.SANS_FID, ' INTO sans_fid_target(SHAPE, id, ID_1, '),
        (AttributeOption.ONLY_FID, ' INTO only_fid_target(SHAPE, fid_int_flavor_a, fid_intersect_a)'),
    ])
    def test_insert(self, inputs, mem_gpkg, option, sql):
        """
        Test insert sql
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        query = QueryIntersectClassic(
            inputs['int_flavor_a'], target=target,
            operator=inputs['intersect_a'],
            attribute_option=option, xy_tolerance=None,
            output_type_option=OutputTypeOption.SAME)
        assert sql in query.insert
    # End test_insert method

    def test_extent(self, world_features, inputs, mem_gpkg):
        """
        Test extent
        """
        operator = inputs['intersect_a']
        cites = world_features['cities_p']
        target = FeatureClass(geopackage=mem_gpkg, name='cities')
        query = QueryIntersectClassic(
            source=cites, target=target, operator=operator,
            attribute_option=AttributeOption.ALL, xy_tolerance=None,
            output_type_option=OutputTypeOption.SAME)
        with Swap(Setting.EXTENT, Extent.from_bounds(7, 47, 16, 52, crs=WGS84)):
            assert ' 7.0 ' in query.select_source
            assert ' 52.0 ' in query.select_operator
    # End test_extent method
# End TestQueryIntersectClassic class


class TestQuerySymmetricalDifferencePairwise:
    """
    Test QuerySymmetricalDifferencePairwise
    """
    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'SELECT SHAPE "[WKBPolygon]", fid, ID'),
        (AttributeOption.ONLY_FID, 'SELECT SHAPE "[WKBPolygon]", fid'),
        (AttributeOption.SANS_FID, 'SELECT SHAPE "[WKBPolygon]", ID'),
    ])
    def test_disjoint_source(self, inputs, mem_gpkg, option, sql):
        """
        Test SQL from Disjoint Source
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = inputs['clipper_a']
        operator = inputs['intersect_a']
        query = QuerySymmetricalDifferencePairwise(
            source, target=target, operator=operator,
            attribute_option=option, where_clause=EMPTY, xy_tolerance=None)
        disjoint = query._disjoint_source
        assert sql in disjoint
        assert source.name in disjoint
    # End test_disjoint_source method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'SELECT geom "[WKBPolygon]", fid, ID, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW'),
        (AttributeOption.ONLY_FID, 'SELECT geom "[WKBPolygon]", fid'),
        (AttributeOption.SANS_FID, 'SELECT geom "[WKBPolygon]", ID, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW'),
    ])
    def test_disjoint_operator(self, inputs, mem_gpkg, option, sql):
        """
        Test SQL from Disjoint Operator
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = inputs['clipper_a']
        operator = inputs['intersect_a']
        query = QuerySymmetricalDifferencePairwise(
            source, target=target, operator=operator,
            attribute_option=option, where_clause=EMPTY, xy_tolerance=None)
        disjoint = query._disjoint_operator
        assert sql in disjoint
        assert operator.name in disjoint
    # End test_disjoint_operator method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'all_target(SHAPE, fid_clipper_a, ID'),
        (AttributeOption.ONLY_FID, 'only_fid_target(SHAPE, fid_clipper_a'),
        (AttributeOption.SANS_FID, 'sans_fid_target(SHAPE, ID'),
    ])
    def test_insert_source(self, inputs, mem_gpkg, option, sql):
        """
        Test SQL from Insert Source
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = inputs['clipper_a']
        operator = inputs['intersect_a']
        query = QuerySymmetricalDifferencePairwise(
            source, target=target, operator=operator,
            attribute_option=option, where_clause=EMPTY, xy_tolerance=None)
        insert = query._insert_source
        assert sql in insert
        assert target.name in insert
    # End test_insert_source method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'all_target(SHAPE, fid_intersect_a, ID_1, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW'),
        (AttributeOption.ONLY_FID, 'only_fid_target(SHAPE, fid_intersect_a'),
        (AttributeOption.SANS_FID, 'sans_fid_target(SHAPE, ID_1, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW'),
    ])
    def test_insert_operator(self, inputs, mem_gpkg, option, sql):
        """
        Test SQL from Insert Operator
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = inputs['clipper_a']
        operator = inputs['intersect_a']
        query = QuerySymmetricalDifferencePairwise(
            source, target=target, operator=operator,
            attribute_option=option, where_clause=EMPTY, xy_tolerance=None)
        insert = query._insert_operator
        assert sql in insert
        assert target.name in insert
    # End test_insert_operator method

    def test_extent(self, inputs, mem_gpkg):
        """
        Test extent
        """
        operator = inputs['intersect_a']
        source = inputs['clipper_a']
        target = FeatureClass(geopackage=mem_gpkg, name='ttt')
        query = QuerySymmetricalDifferencePairwise(
            source=source, target=target, operator=operator,
            attribute_option=AttributeOption.ALL, where_clause=EMPTY,
            xy_tolerance=None)
        with Swap(Setting.EXTENT, Extent.from_bounds(7, 47, 16, 52, crs=WGS84)):
            assert ' 7.0 ' in query.select_source
            assert ' 52.0 ' in query.select_operator
    # End test_extent method

    @mark.zm
    @mark.parametrize('fc_name, count', [
        ('hydro_a', 88),
        ('hydro_m_a', 88),
        ('hydro_z_a', 88),
        ('hydro_zm_a', 88),
        ('structures_a', 30),
        ('structures_m_a', 30),
        ('structures_z_a', 30),
        ('structures_zm_a', 30),
        ('structures_m_ma', 10),
        ('structures_z_ma', 10),
        ('structures_zm_ma', 10),
    ])
    @mark.parametrize('op_name', [
        'grid_a',
        param('grid_m_a', marks=mark.large),
        param('grid_z_a', marks=mark.large),
        'grid_zm_a',
    ])
    @mark.parametrize('output_z', [
        param(OutputZOption.SAME, marks=mark.large),
        OutputZOption.ENABLED,
        param(OutputZOption.DISABLED, marks=mark.large),
    ])
    @mark.parametrize('output_m', [
        param(OutputMOption.SAME, marks=mark.large),
        OutputMOption.ENABLED,
        param(OutputMOption.DISABLED, marks=mark.large),
    ])
    def test_target_full_disjoint_query(self, grid_index, ntdb_zm_tile, mem_gpkg,
                                        fc_name, count, op_name,
                                        output_z, output_m):
        """
        Test target full, exercising process disjoint and handling
        different ZM dimensions
        """
        option = AttributeOption.ALL
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = copy_element(
            ntdb_zm_tile[fc_name], target=FeatureClass(mem_gpkg, fc_name),
            where_clause="""DATANAME IN ('082O01-1', '082O01-2')""")
        source.add_spatial_index()
        operator = copy_element(
            grid_index[op_name], target=FeatureClass(mem_gpkg, op_name),
            where_clause="""DATANAME = '082O01-6'""")
        operator.add_spatial_index()
        with (Swap(Setting.OUTPUT_Z_OPTION, output_z),
              Swap(Setting.OUTPUT_M_OPTION, output_m)):
            zm = zm_config(source, operator)
            query = QuerySymmetricalDifferencePairwise(
                source, target=target, operator=operator,
                attribute_option=option, where_clause=EMPTY, xy_tolerance=None)
            full = query.target_full
        assert full.has_z == zm.z_enabled
        assert full.has_m == zm.m_enabled
        assert full.count == count
    # End test_target_full_disjoint_query method
# End TestQuerySymmetricalDifferencePairwise class


class TestQuerySymmetricalDifferenceClassic:
    """
    Test QuerySymmetricalDifferenceClassic
    """
    def test_extent(self, inputs, mem_gpkg):
        """
        Test extent
        """
        operator = inputs['intersect_a']
        source = inputs['clipper_a']
        target = FeatureClass(geopackage=mem_gpkg, name='ttt')
        query = QuerySymmetricalDifferenceClassic(
            source=source, target=target, operator=operator,
            attribute_option=AttributeOption.ALL, xy_tolerance=None)
        with Swap(Setting.EXTENT, Extent.from_bounds(7, 47, 16, 52, crs=WGS84)):
            assert ' 7.0 ' in query.select_source
            assert ' 52.0 ' in query.select_operator
    # End test_extent method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'SELECT SHAPE "[WKBPolygon]", fid_clipper_a, ID'),
        (AttributeOption.ONLY_FID, 'SELECT SHAPE "[WKBPolygon]", fid_clipper_a'),
        (AttributeOption.SANS_FID, 'SELECT SHAPE "[WKBPolygon]", ID'),
    ])
    def test_disjoint_source(self, inputs, mem_gpkg, option, sql):
        """
        Test SQL from Disjoint Source
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = inputs['clipper_a']
        operator = inputs['intersect_a']
        query = QuerySymmetricalDifferenceClassic(
            source, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None)
        disjoint = query._disjoint_source
        assert sql in disjoint
        assert source.name in disjoint
    # End test_disjoint_source method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'SELECT SHAPE "[WKBPolygon]", fid_intersect_a, ID, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW'),
        (AttributeOption.ONLY_FID, 'SELECT SHAPE "[WKBPolygon]", fid_intersect_a'),
        (AttributeOption.SANS_FID, 'SELECT SHAPE "[WKBPolygon]", ID, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW'),
    ])
    def test_disjoint_operator(self, inputs, mem_gpkg, option, sql):
        """
        Test SQL from Disjoint Operator
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = inputs['clipper_a']
        operator = inputs['intersect_a']
        query = QuerySymmetricalDifferenceClassic(
            source, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None)
        disjoint = query._disjoint_operator
        assert sql in disjoint
        assert operator.name in disjoint
    # End test_disjoint_operator method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'all_target(SHAPE, fid_clipper_a, ID'),
        (AttributeOption.ONLY_FID, 'only_fid_target(SHAPE, fid_clipper_a'),
        (AttributeOption.SANS_FID, 'sans_fid_target(SHAPE, ID'),
    ])
    def test_insert_source(self, inputs, mem_gpkg, option, sql):
        """
        Test SQL from Insert Source
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = inputs['clipper_a']
        operator = inputs['intersect_a']
        query = QuerySymmetricalDifferenceClassic(
            source, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None)
        insert = query._insert_source
        assert sql in insert
        assert target.name in insert
    # End test_insert_source method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'all_target(SHAPE, fid_intersect_a, ID_1, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW'),
        (AttributeOption.ONLY_FID, 'only_fid_target(SHAPE, fid_intersect_a'),
        (AttributeOption.SANS_FID, 'sans_fid_target(SHAPE, ID_1, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW'),
    ])
    def test_insert_operator(self, inputs, mem_gpkg, option, sql):
        """
        Test SQL from Insert Operator
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = inputs['clipper_a']
        operator = inputs['intersect_a']
        query = QuerySymmetricalDifferenceClassic(
            source, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None)
        insert = query._insert_operator
        assert sql in insert
        assert target.name in insert
    # End test_insert_operator method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'SELECT SHAPE "[WKBPoint]", fid_cities_p, CITY_NAME, GMI_ADMIN'),
        (AttributeOption.ONLY_FID, 'SELECT SHAPE "[WKBPoint]", fid_cities_p'),
        (AttributeOption.SANS_FID, 'SELECT SHAPE "[WKBPoint]", CITY_NAME, GMI_ADMIN'),
    ])
    def test_disjoint_source_general(self, world_features, mem_gpkg, option, sql):
        """
        Test SQL from Disjoint Source where general planar is used
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = world_features['cities_p']
        operator = world_features['airports_p']
        query = QuerySymmetricalDifferenceClassic(
            source, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None)
        disjoint = query._disjoint_source
        assert sql in disjoint
        assert source.name in disjoint
    # End test_disjoint_source_general method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'SELECT SHAPE "[WKBPoint]", fid_airports_p, ISO_CC, Name, ICAO,'),
        (AttributeOption.ONLY_FID, 'SELECT SHAPE "[WKBPoint]", fid_airports_p'),
        (AttributeOption.SANS_FID, 'SELECT SHAPE "[WKBPoint]", ISO_CC, Name, ICAO,'),
    ])
    def test_disjoint_operator_general(self, world_features, mem_gpkg, option, sql):
        """
        Test SQL from Disjoint Operator where general planar is used
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = world_features['cities_p']
        operator = world_features['airports_p']
        query = QuerySymmetricalDifferenceClassic(
            source, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None)
        disjoint = query._disjoint_operator
        assert sql in disjoint
        assert operator.name in disjoint
    # End test_disjoint_operator_general method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'all_target(SHAPE, fid_cities_p, CITY_NAME, GMI_ADMIN'),
        (AttributeOption.ONLY_FID, 'only_fid_target(SHAPE, fid_cities_p'),
        (AttributeOption.SANS_FID, 'sans_fid_target(SHAPE, CITY_NAME, GMI_ADMIN'),
    ])
    def test_insert_source_general(self, world_features, mem_gpkg, option, sql):
        """
        Test SQL from Insert Source where general planar is used
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = world_features['cities_p']
        operator = world_features['airports_p']
        query = QuerySymmetricalDifferenceClassic(
            source, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None)
        insert = query._insert_source
        assert sql in insert
        assert target.name in insert
    # End test_insert_source_general method

    @mark.parametrize('option, sql', [
        (AttributeOption.ALL, 'all_target(SHAPE, fid_airports_p, ISO_CC, Name, ICAO,'),
        (AttributeOption.ONLY_FID, 'only_fid_target(SHAPE, fid_airports_p'),
        (AttributeOption.SANS_FID, 'sans_fid_target(SHAPE, ISO_CC, Name, ICAO,'),
    ])
    def test_insert_operator_general(self, world_features, mem_gpkg, option, sql):
        """
        Test SQL from Insert Operator where general planar is used
        """
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = world_features['cities_p']
        operator = world_features['airports_p']
        query = QuerySymmetricalDifferenceClassic(
            source, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None)
        insert = query._insert_operator
        assert sql in insert
        assert target.name in insert
    # End test_insert_operator_general method

    @mark.zm
    @mark.parametrize('fc_name, count', [
        ('hydro_a', 88),
        ('hydro_m_a', 88),
        ('hydro_z_a', 88),
        ('hydro_zm_a', 88),
        ('structures_a', 34),
        ('structures_m_a', 34),
        ('structures_z_a', 34),
        ('structures_zm_a', 34),
        ('structures_m_ma', 34),
        ('structures_z_ma', 34),
        ('structures_zm_ma', 34),
    ])
    @mark.parametrize('op_name', [
        'grid_a',
        param('grid_m_a', marks=mark.large),
        param('grid_z_a', marks=mark.large),
        'grid_zm_a',
    ])
    @mark.parametrize('output_z', [
        param(OutputZOption.SAME, marks=mark.large),
        OutputZOption.ENABLED,
        param(OutputZOption.DISABLED, marks=mark.large),
    ])
    @mark.parametrize('output_m', [
        param(OutputMOption.SAME, marks=mark.large),
        OutputMOption.ENABLED,
        param(OutputMOption.DISABLED, marks=mark.large),
    ])
    def test_target_full_disjoint_query(self, grid_index, ntdb_zm_tile, mem_gpkg, fc_name,
                                        count, op_name, output_z, output_m):
        """
        Test target full, exercising process disjoint and handling
        different ZM dimensions
        """
        option = AttributeOption.ALL
        target = FeatureClass(geopackage=mem_gpkg, name=f'{str(option)}_target')
        source = copy_element(
            ntdb_zm_tile[fc_name], target=FeatureClass(mem_gpkg, fc_name),
            where_clause="""DATANAME IN ('082O01-1', '082O01-2')""")
        source.add_spatial_index()
        operator = copy_element(
            grid_index[op_name], target=FeatureClass(mem_gpkg, op_name),
            where_clause="""DATANAME = '082O01-6'""")
        operator.add_spatial_index()
        with (Swap(Setting.OUTPUT_Z_OPTION, output_z),
              Swap(Setting.OUTPUT_M_OPTION, output_m)):
            zm = zm_config(source, operator)
            query = QuerySymmetricalDifferenceClassic(
                source, target=target, operator=operator,
                attribute_option=option, xy_tolerance=None)
            full = query.target_full
        assert full.has_z == zm.z_enabled
        assert full.has_m == zm.m_enabled
        assert full.count == count
    # End test_target_full_disjoint_query method
# End TestQuerySymmetricalDifferenceClassic class


class TestQueryUnionPairwise:
    """
    Test QueryUnionPairwise
    """
    def test_extent(self, inputs, mem_gpkg):
        """
        Test extent
        """
        operator = inputs['intersect_a']
        source = inputs['clipper_a']
        target = FeatureClass(geopackage=mem_gpkg, name='ttt')
        query = QueryUnionPairwise(
            source=source, target=target, operator=operator,
            attribute_option=AttributeOption.ALL, xy_tolerance=None)
        with Swap(Setting.EXTENT, Extent.from_bounds(7, 47, 16, 52, crs=WGS84)):
            assert ' 7.0 ' in query.select_source
            assert ' 52.0 ' in query.select_operator
    # End test_extent method

    @mark.parametrize('option, names', [
        (AttributeOption.ALL, 'geom "[WKBPolygon]", fid, ID, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW'),
        (AttributeOption.ONLY_FID, 'geom "[WKBPolygon]", fid'),
        (AttributeOption.SANS_FID, 'geom "[WKBPolygon]", ID, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW'),
    ])
    def test_field_names_and_count(self, inputs, world_features, mem_gpkg, option, names):
        """
        Test field names and count
        """
        operator = inputs['intersect_a']
        admin = world_features['admin_a']
        target = FeatureClass(geopackage=mem_gpkg, name='admin_target_a')
        query = QueryUnionPairwise(
            source=admin, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None)
        *_, select = query._field_names_and_count(operator)
        assert select == names
    # End test_field_names_and_count method

    @mark.parametrize('option, names', [
        (AttributeOption.ALL, [
            'fid_admin_a', 'FEATURE_ID', 'PART_ID', 'NAME', 'COUNTRY',
            'ISO_CODE', 'ISO_CC', 'ISO_SUB', 'ADMINTYPE', 'DISPUTED', 'NOTES',
            'AUTONOMOUS', 'COUNTRYAFF', 'CONTINENT', 'LAND_TYPE', 'LAND_RANK',
            'fid_intersect_a', 'ID', 'NAME_1', 'WHEN', 'EXAMPLE_JSON', 'BOB',
            'NOT_NOW']),
        (AttributeOption.ONLY_FID, ['fid_admin_a', 'fid_intersect_a']),
        (AttributeOption.SANS_FID, [
            'FEATURE_ID', 'PART_ID', 'NAME', 'COUNTRY', 'ISO_CODE', 'ISO_CC',
            'ISO_SUB', 'ADMINTYPE', 'DISPUTED', 'NOTES', 'AUTONOMOUS',
            'COUNTRYAFF', 'CONTINENT', 'LAND_TYPE', 'LAND_RANK', 'ID', 'NAME_1',
            'WHEN', 'EXAMPLE_JSON', 'BOB', 'NOT_NOW']),
    ])
    def test_unique_fields(self, inputs, world_features, mem_gpkg, option, names):
        """
        Test field names and count
        """
        operator = inputs['intersect_a']
        admin = world_features['admin_a']
        target = FeatureClass(geopackage=mem_gpkg, name='admin_target_a')
        query = QueryUnionPairwise(
            source=admin, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None)
        fields = query._get_unique_fields()

        assert [f.name for f in fields] == names
    # End test_unique_fields method

    @mark.parametrize('option, names', [
        (AttributeOption.ALL, [
            'fid_intersect_a', 'ID', 'NAME', 'WHEN', 'EXAMPLE_JSON', 'BOB',
            'NOT_NOW', 'fid_intersect_a_1', 'ID_1', 'NAME_1', 'WHEN_1',
            'EXAMPLE_JSON_1', 'BOB_1', 'NOT_NOW_1']),
        (AttributeOption.ONLY_FID, ['fid_intersect_a', 'fid_intersect_a_1']),
    ])
    def test_unique_fields_same(self, inputs, world_features, mem_gpkg, option, names):
        """
        Test field names and count using same source and operator
        """
        admin = operator = inputs['intersect_a']
        target = FeatureClass(geopackage=mem_gpkg, name='admin_target_a')
        query = QueryUnionPairwise(
            source=admin, target=target, operator=operator,
            attribute_option=option, xy_tolerance=None)
        fields = query._get_unique_fields()
        assert [f.name for f in fields] == names
    # End test_unique_fields_same method

    def test_target_empty(self, inputs, world_features, mem_gpkg):
        """
        Test target empty, should be same object as target input
        """
        operator = inputs['intersect_a']
        admin = world_features['admin_a']
        target = FeatureClass(geopackage=mem_gpkg, name='admin_target_a')
        query = QueryUnionPairwise(
            source=admin, target=target, operator=operator,
            attribute_option=AttributeOption.ALL, xy_tolerance=None)
        assert isinstance(query.target_empty, FeatureClass)
        assert not query.target_empty.exists
        assert query.target_empty is target
        assert ' INTO admin_target_a' in query.insert
    # End test_target_empty method

    def test_input_fid(self, inputs, world_features, mem_gpkg):
        """
        Test Input FID values
        """
        operator = inputs['intersect_a']
        admin = world_features['admin_a']
        target = FeatureClass(geopackage=mem_gpkg, name='admin_target_a')
        query = QueryUnionPairwise(
            source=admin, target=target, operator=operator,
            attribute_option=AttributeOption.ALL, xy_tolerance=None)
        assert query.input_fid_source.name == 'fid'
        assert query.input_fid_operator.name == 'fid'
    # End test_input_fid method
# End TestQueryUnionPairwise class


class TestQueryUnionClassic:
    """
    Test QueryUnionClassic
    """
    def test_extent(self, inputs, mem_gpkg):
        """
        Test extent
        """
        operator = inputs['intersect_a']
        source = inputs['clipper_a']
        target = FeatureClass(geopackage=mem_gpkg, name='ttt')
        query = QueryUnionClassic(
            source=source, target=target, operator=operator,
            attribute_option=AttributeOption.ALL, xy_tolerance=None,
            source_fid=Field('a', data_type=FieldType.integer),
            operator_fid=Field('b', data_type=FieldType.integer))
        with Swap(Setting.EXTENT, Extent.from_bounds(7, 47, 16, 52, crs=WGS84)):
            assert ' 7.0 ' in query.select_source
            assert ' 52.0 ' in query.select_operator
    # End test_extent method

    def test_input_fid(self, inputs, world_features, mem_gpkg):
        """
        Test Input FID values
        """
        operator = inputs['intersect_a']
        admin = world_features['admin_a']
        target = FeatureClass(geopackage=mem_gpkg, name='admin_target_a')
        query = QueryUnionClassic(
            source=admin, source_fid=Field('asdf', data_type=FieldType.integer),
            operator=operator, operator_fid=Field('lmno', data_type=FieldType.integer),
            target=target,
            attribute_option=AttributeOption.ALL, xy_tolerance=None)
        assert query.input_fid_source.name == 'asdf'
        assert query.input_fid_operator.name == 'lmno'
    # End test_input_fid method
# End TestQueryUnionClassic class


class TestQueryCountOverlappingFeaturesPolygon:
    """
    Test Query Count Overlapping Features Polygon
    """
    def test_get_unique_fields(self):
        """
        Test get unique fields
        """
        query = QueryCountOverlappingFeaturesPolygon([None], None, 1, None, None)
        assert query._get_unique_fields() == (FEAT_COUNT, FC_COUNT)
    # End test_get_unique_fields method

    def test_overlap_table_not_set(self):
        """
        Test overlap table, not set
        """
        query = QueryCountOverlappingFeaturesPolygon([None], None, 1, None, None)
        assert query.overlap_table is None
    # End test_overlap_table_not_set method

    def test_overlap_table(self, mem_gpkg):
        """
        Test overlap table, not set
        """
        table = Table(name='test', geopackage=mem_gpkg)
        query = QueryCountOverlappingFeaturesPolygon([None], None, 1, table, None)
        assert query.overlap_table is not None
        assert table
        assert not len(table)
        assert table.fields[1:] == [OVERLAP_FID, ORIG_FID, ORIG_NAME]
    # End test_overlap_table method
# End TestQueryCountOverlappingFeaturesPolygon class


class TestQueryCountOverlappingFeaturesLine:
    """
    Test Query Count Overlapping Features Line
    """
    def test_get_unique_fields(self):
        """
        Test get unique fields
        """
        query = QueryCountOverlappingFeaturesLine([None], None, 1, None, None)
        assert query._get_unique_fields() == (FEAT_COUNT, FC_COUNT)
    # End test_get_unique_fields method

    def test_overlap_table_not_set(self):
        """
        Test overlap table, not set
        """
        query = QueryCountOverlappingFeaturesLine([None], None, 1, None, None)
        assert query.overlap_table is None
    # End test_overlap_table_not_set method

    def test_overlap_table(self, mem_gpkg):
        """
        Test overlap table
        """
        table = Table(name='test', geopackage=mem_gpkg)
        query = QueryCountOverlappingFeaturesLine([None], None, 1, table, None)
        assert query.overlap_table is not None
        assert table
        assert not len(table)
        assert table.fields[1:] == [OVERLAP_FID, ORIG_FID, ORIG_NAME]
    # End test_overlap_table method

    @mark.parametrize('grid_size, expected', [
        (0, 1.1337e-8),
        (None, 1.1337e-8),
        (1, 1),
        (0.001, 0.001),
    ])
    def test_get_within_distance(self, ntdb_zm_small, grid_size, expected):
        """
        Test get within distance
        """
        fc = ntdb_zm_small['transmission_l']
        query = QueryCountOverlappingFeaturesLine([fc], None, 1, None, None)
        tree = STRtree([Point(-110, 45), Point(-112, 50)])
        distance = query._get_within_distance(tree, grid_size)
        assert approx(distance, abs=5e-12) == expected
    # End test_get_within_distance method
# End TestQueryCountOverlappingFeaturesLine class


class TestQueryCountOverlappingFeaturesPoint:
    """
    Test Query Count Overlapping Features Point
    """
    def test_get_unique_fields(self):
        """
        Test get unique fields
        """
        query = QueryCountOverlappingFeaturesPoint([None], None, 1, None, None)
        assert query._get_unique_fields() == (FEAT_COUNT, FC_COUNT)
    # End test_get_unique_fields method

    def test_overlap_table_not_set(self):
        """
        Test overlap table, not set
        """
        query = QueryCountOverlappingFeaturesPoint([None], None, 1, None, None)
        assert query.overlap_table is None
    # End test_overlap_table_not_set method

    def test_overlap_table(self, mem_gpkg):
        """
        Test overlap table
        """
        table = Table(name='test', geopackage=mem_gpkg)
        query = QueryCountOverlappingFeaturesPoint([None], None, 1, table, None)
        assert query.overlap_table is not None
        assert table
        assert not len(table)
        assert table.fields[1:] == [OVERLAP_FID, ORIG_FID, ORIG_NAME]
    # End test_overlap_table method

    @mark.parametrize('grid_size, expected', [
        (0, 1.1337e-8),
        (None, 1.1337e-8),
        (1, 1),
        (0.001, 0.001),
    ])
    def test_get_within_distance(self, ntdb_zm_small, grid_size, expected):
        """
        Test get within distance
        """
        fc = ntdb_zm_small['transmission_p']
        query = QueryCountOverlappingFeaturesPoint([fc], None, 1, None, None)
        tree = STRtree([Point(-110, 45), Point(-112, 50)])
        distance = query._get_within_distance(tree, grid_size)
        assert approx(distance, abs=5e-12) == expected
    # End test_get_within_distance method
# End TestQueryCountOverlappingFeaturesPoint class


class TestQueryUpdate:
    """
    Test Query Update
    """
    @mark.parametrize('src_name, op_name, expected', [
        ('intersect_holes_a', 'intersect_holes_a', ['ID', 'NAME', 'WHEN', 'EXAMPLE_JSON', 'BOB', 'NOT_NOW']),
        ('intersect_holes_a', 'intersect_holes_shifted_a', ['ID', 'NAME', 'NOT_NOW']),
        ('intersect_holes_a', 'intersect_sans_attr_a', []),
    ])
    def test_get_element_fields(self, inputs, mem_gpkg, src_name, op_name, expected):
        """
        Test get element fields
        """
        source = inputs[src_name]
        operator = inputs[op_name]
        target = FeatureClass(mem_gpkg, name='test')
        query = QueryUpdate(source, operator=operator, target=target, xy_tolerance=None)
        fields = query._get_element_fields(source)
        assert [f.name for f in fields] == expected
    # End test_get_element_fields method

    @mark.parametrize('src_name, op_name, expected', [
        ('intersect_holes_a', 'intersect_holes_a', 'SELECT geom "[WKBPolygon]", ID, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW'),
        ('intersect_holes_a', 'intersect_holes_shifted_a', 'SELECT geom "[WKBPolygon]", ID, NAME, NOT_NOW'),
        ('intersect_holes_a', 'intersect_sans_attr_a', 'SELECT geom "[WKBPolygon]"'),
    ])
    def test_select_operator(self, inputs, mem_gpkg, src_name, op_name, expected):
        """
        Test select operator
        """
        source = inputs[src_name]
        operator = inputs[op_name]
        target = FeatureClass(mem_gpkg, name='test')
        query = QueryUpdate(source, operator=operator, target=target, xy_tolerance=None)
        sql = query.select_operator
        assert sql.strip().startswith(expected)
    # End test_select_operator method

    @mark.parametrize('src_name, op_name, expected', [
        ('intersect_holes_a', 'intersect_holes_a', 'test(SHAPE, ID, NAME, "WHEN", EXAMPLE_JSON, BOB, NOT_NOW)'),
        ('intersect_holes_a', 'intersect_holes_shifted_a', 'test(SHAPE, ID, NAME, NOT_NOW)'),
        ('intersect_holes_a', 'intersect_sans_attr_a', 'test(SHAPE)'),
    ])
    def test_insert(self, inputs, mem_gpkg, src_name, op_name, expected):
        """
        Test insert
        """
        source = inputs[src_name]
        operator = inputs[op_name]
        target = FeatureClass(mem_gpkg, name='test')
        query = QueryUpdate(source, operator=operator, target=target, xy_tolerance=None)
        sql = query.insert
        assert expected in sql
    # End test_insert method
# End TestQueryUpdate class


if __name__ == '__main__':  # pragma: no cover
    pass
