# -*- coding: utf-8 -*-
"""
Tests for Generalization Data Management
"""


from fudgeo import FeatureClass
from fudgeo.enumeration import GeometryOption, ShapeType
from pyproj import CRS
from pytest import approx, mark, param
from shapely import get_coordinates

from spyops.crs.constant import EPSG, ESRI, WGS84
from spyops.environment import Extent, OutputMOption, OutputZOption, Setting
from spyops.environment.context import Swap
from spyops.environment.core import zm_config
from spyops.geometry.format import to_shapely
from spyops.management import dissolve, eliminate, eliminate_polygon_part
from spyops.shared.enumeration import (
    EliminateConditionOption, EliminateMergeOption)
from spyops.shared.stats import Average, Concatenate, First, Last, Mode
from spyops.unit.area import SquareMetres
from tests.util import UseGrids, needs_tolerance_change

pytestmark = [mark.management, mark.generalization]


class TestDissolve:
    """
    Test Dissolve
    """
    @mark.slow
    @mark.parametrize('fc_name, as_multi_part, count', [
        ('admin_a', True, 313),
        ('admin_a', False, 208_366),
        ('admin_mp_a', True, 313),
        ('admin_mp_a', False, 208_366),
    ])
    def test_polygon(self, world_features, mem_gpkg, fc_name, as_multi_part, count):
        """
        Test dissolve using polygons
        """
        source = world_features[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=fc_name)
        fields = 'CONTINENT', 'COUNTRY', 'DISPUTED'
        stats = (First('LAND_TYPE'), Last('LAND_TYPE'), Mode('LAND_RANK'),
                 Concatenate('LAND_RANK'))
        result = dissolve(
            source, target=target, group_fields=fields, statistics=stats,
            as_multi_part=as_multi_part)
        assert result.is_multi_part is as_multi_part
        assert len(result) == count
    # End test_polygon method

    def test_polygon_where_clause(self, world_features, mem_gpkg):
        """
        Test dissolve using a where clause
        """
        source = world_features['admin_a']
        target = FeatureClass(geopackage=mem_gpkg, name='admin_a_dissolved')
        fields = 'CONTINENT', 'COUNTRY', 'DISPUTED'
        result = dissolve(
            source, target=target, group_fields=fields,
            where_clause="COUNTRY = 'Australia'")
        assert len(result) == 1
        _, country = result.select(['COUNTRY']).fetchall()[0]
        assert country == 'Australia'
    # End test_polygon_where_clause method

    @mark.parametrize('fc_name, as_multi_part, count', [
        ('admin_a', True, 20),
        ('admin_a', False, 51),
        ('admin_mp_a', True, 20),
        ('admin_mp_a', False, 86),
    ])
    @mark.parametrize('xy_tolerance', [
        None,
        param(0.000_001, marks=mark.slow),
    ])
    def test_polygon_extent(self, world_features, mem_gpkg, fc_name, as_multi_part, count, xy_tolerance):
        """
        Test dissolve using polygons and Extent
        """
        source = world_features[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=fc_name)
        fields = 'CONTINENT', 'COUNTRY', 'DISPUTED'
        stats = (First('LAND_TYPE'), Last('LAND_TYPE'), Mode('LAND_RANK'),
                 Concatenate('LAND_RANK'))
        with Swap(Setting.EXTENT, Extent.from_bounds(-12.5, 7, 15, 27, crs=WGS84)):
            result = dissolve(
                source, target=target, group_fields=fields, statistics=stats,
                as_multi_part=as_multi_part, xy_tolerance=xy_tolerance)
        assert result.is_multi_part is as_multi_part
        assert len(result) == count
    # End test_polygon_extent method

    @mark.parametrize('fc_name, as_multi_part, count', [
        ('airports_p', True, 191),
        ('airports_p', False, 3500),
        ('airports_mp_p', True, 191),
        ('airports_mp_p', False, 3500),
    ])
    @mark.parametrize('xy_tolerance', [
        None,
        0.000_001,
    ])
    def test_point(self, world_features, mem_gpkg, fc_name, as_multi_part, count, xy_tolerance):
        """
        Test dissolve using points
        """
        source = world_features[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=fc_name)
        fields = 'ISO_CC',
        stats = Average(source.primary_key_field),
        result = dissolve(
            source, target=target, group_fields=fields, statistics=stats,
            as_multi_part=as_multi_part, xy_tolerance=xy_tolerance)
        assert result.is_multi_part is as_multi_part
        assert len(result) == count
    # End test_point method

    @mark.parametrize('fc_name, as_multi_part, count', [
        ('airports_p', True, 11),
        ('airports_p', False, 28),
        ('airports_mp_p', True, 15),
        ('airports_mp_p', False, 1917),
    ])
    @mark.parametrize('xy_tolerance', [
        None,
        0.000_001,
    ])
    def test_point_extent(self, world_features, mem_gpkg, fc_name, as_multi_part, count, xy_tolerance):
        """
        Test dissolve using points and Extent
        """
        source = world_features[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=fc_name)
        fields = 'ISO_CC',
        stats = Average(source.primary_key_field),
        with Swap(Setting.EXTENT, Extent.from_bounds(-12.5, 7, 15, 27, crs=WGS84)):
            result = dissolve(
                source, target=target, group_fields=fields, statistics=stats,
                as_multi_part=as_multi_part, xy_tolerance=xy_tolerance)
        assert result.is_multi_part is as_multi_part
        assert len(result) == count
    # End test_point_extent method

    @mark.slow
    @mark.parametrize('fc_name, as_multi_part, count', [
        ('roads_l', True, 198),
        ('roads_l', False, 106_132),
        ('roads_mp_l', True, 198),
        ('roads_mp_l', False, 106_132),
    ])
    def test_line(self, world_features, mem_gpkg, fc_name, as_multi_part, count):
        """
        Test dissolve using lines
        """
        source = world_features[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=fc_name)
        fields = 'ISO_CC',
        stats = Average(source.primary_key_field),
        result = dissolve(
            source, target=target, group_fields=fields, statistics=stats,
            as_multi_part=as_multi_part)
        assert result.is_multi_part is as_multi_part
        assert len(result) == count
    # End test_line method

    @mark.slow
    @mark.parametrize('fc_name, fields, as_multi_part, count', [
        ('road_seg_l', ('NID',), True, 336_572),
        ('road_seg_l', ('TRAFFICDIR',), True, 4),
        ('road_seg_l', ('PAVSTATUS',), True, 2),
        ('road_seg_l', ('REVDATE',), True, 159),
        ('road_seg_l', ('PAVSTATUS', 'TRAFFICDIR'), True, 8),
        ('road_seg_l', ('NID',), False, 336_588),
        ('road_seg_l', ('TRAFFICDIR',), False, 273_533),
        ('road_seg_l', ('PAVSTATUS',), False, 351_384),
        ('road_seg_l', ('REVDATE',), False, 266_528),
        ('road_seg_l', ('PAVSTATUS', 'TRAFFICDIR'), False, 290_489),
    ])
    def test_line_nrn(self, nrn_geopackage, mem_gpkg, fc_name, fields, as_multi_part, count):
        """
        Test dissolve using lines and NRN dataset
        """
        source = nrn_geopackage[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=fc_name)
        result = dissolve(
            source, target=target, group_fields=fields, statistics=[],
            as_multi_part=as_multi_part)
        assert result.is_multi_part is as_multi_part
        assert len(result) == count
    # End test_line_nrn method

    @mark.slow
    @mark.parametrize('fc_name, fields, as_multi_part, count', [
        ('junction_p', ('NID',), True, 255_559),
        ('junction_p', ('JUNCTYPE',), True, 4),
        ('junction_p', ('REVDATE',), True, 156),
        ('junction_p', ('JUNCTYPE', 'REVDATE'), True, 336),
    ])
    def test_point_nrn(self, nrn_geopackage, mem_gpkg, fc_name, fields, as_multi_part, count):
        """
        Test dissolve using points and NRN dataset
        """
        source = nrn_geopackage[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=fc_name)
        result = dissolve(
            source, target=target, group_fields=fields, statistics=[],
            as_multi_part=as_multi_part)
        assert result.is_multi_part is as_multi_part
        assert len(result) == count
    # End test_point_nrn method

    @mark.parametrize('fc_name, as_multi_part, count', [
        ('roads_l', True, 18),
        ('roads_l', False, 1109),
        param('roads_mp_l', True, 23, marks=mark.slow),
        param('roads_mp_l', False, 28_236, marks=mark.slow),
    ])
    @mark.parametrize('xy_tolerance', [
        0.000_001,
    ])
    def test_line_extent(self, world_features, mem_gpkg, fc_name, as_multi_part, count, xy_tolerance):
        """
        Test dissolve using lines and Extent
        """
        source = world_features[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=fc_name)
        fields = 'ISO_CC',
        stats = Average(source.primary_key_field),
        with Swap(Setting.EXTENT, Extent.from_bounds(-12.5, 7, 15, 27, crs=WGS84)):
            result = dissolve(
                source, target=target, group_fields=fields, statistics=stats,
                as_multi_part=as_multi_part, xy_tolerance=xy_tolerance)
        assert result.is_multi_part is as_multi_part
        assert len(result) == count
    # End test_line_extent method

    @mark.zm
    @mark.transform
    @mark.parametrize('fc_name, auth_name, srs_id, flag, extent, count', [
        ('hydro_4617_a', EPSG, 2955, False, (674655.0625, 5653054.0, 710481.625, 5681614.0), 6),
        ('hydro_4617_zm_a', EPSG, 2955, False, (674655.0625, 5653054.0, 710481.625, 5681614.0), 6),
        ('transmission_4617_m_l', EPSG, 2955, False, (674555.1875, 5652839.5, 710282.9375, 5681615.5), 4),
        ('transmission_4617_z_l', EPSG, 2955, False, (674555.1875, 5652839.5, 710282.9375, 5681615.5), 4),
        ('toponymy_4617_m_p', EPSG, 2955, False, (675601.0, 5653706.5, 710185.125, 5681412.0), 1),
        ('toponymy_4617_z_p', EPSG, 2955, False, (675601.0, 5653706.5, 710185.125, 5681412.0), 1),
        ('hydro_4617_a', ESRI, 102179, False, (35000.796875, 5647522.5, 70211.8828125, 5675482.0), 6),
        ('hydro_4617_zm_a', ESRI, 102179, False, (35000.796875, 5647522.5, 70211.8828125, 5675482.0), 6),
        ('transmission_4617_m_l', ESRI, 102179, False, (34973.9453125, 5647476.0, 70037.765625, 5675522.0), 4),
        ('transmission_4617_z_l', ESRI, 102179, False, (34973.9453125, 5647476.0, 70037.765625, 5675522.0), 4),
        ('toponymy_4617_m_p', ESRI, 102179, False, (35596.453125, 5647816.0, 70112.4921875, 5675320.0), 1),
        ('toponymy_4617_z_p', ESRI, 102179, False, (35596.453125, 5647816.0, 70112.4921875, 5675320.0), 1),
        ('hydro_4617_a', ESRI, 102179, True, (34997.60546875, 5647514.0, 70209.1640625, 5675475.0), 6),
        ('hydro_4617_zm_a', ESRI, 102179, True, (34997.60546875, 5647514.0, 70209.1640625, 5675475.0), 6),
        ('transmission_4617_m_l', ESRI, 102179, True, (34970.6953125, 5647467.0, 70035.03125, 5675514.0), 4),
        ('transmission_4617_z_l', ESRI, 102179, True, (34970.6953125, 5647467.0, 70035.03125, 5675514.0), 4),
        ('toponymy_4617_m_p', ESRI, 102179, True, (35593.41796875, 5647808.0, 70109.640625, 5675312.5), 1),
        ('toponymy_4617_z_p', ESRI, 102179, True, (35593.41796875, 5647808.0, 70109.640625, 5675312.5), 1),
    ])
    @mark.parametrize('output_z', [
        OutputZOption.SAME,
        param(OutputZOption.ENABLED, marks=mark.large),
        param(OutputZOption.DISABLED, marks=mark.large),
    ])
    @mark.parametrize('output_m', [
        OutputMOption.SAME,
        param(OutputMOption.ENABLED, marks=mark.large),
        param(OutputMOption.DISABLED, marks=mark.large),
    ])
    def test_output_crs(self, ntdb_zm_small, mem_gpkg, fc_name, auth_name,
                        srs_id, flag, extent, count, output_z, output_m):
        """
        Test select with output CRS and different input spatial reference systems
        """
        source = ntdb_zm_small[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=fc_name)
        fields = 'ENTITY', 'ENTITY_NAME', 'DATANAME'
        stats = Average('ACCURACY'),
        crs = CRS.from_authority(auth_name=auth_name, code=srs_id)
        with (Swap(Setting.OUTPUT_COORDINATE_SYSTEM, crs),
              Swap(Setting.OUTPUT_Z_OPTION, output_z),
              Swap(Setting.OUTPUT_M_OPTION, output_m),
              Swap(Setting.Z_VALUE, 123.456),
              UseGrids(flag)):
            zm = zm_config(source)
            result = dissolve(
                source, target=target, group_fields=fields, statistics=stats)
            assert result.spatial_reference_system.srs_id == srs_id
            assert result.spatial_reference_system.org_coord_sys_id == srs_id
            assert len(result) == count
            if needs_tolerance_change():
                tol = 1
            else:
                tol = 0.001
            assert approx(result.extent, abs=tol) == extent
            assert result.has_z == zm.z_enabled
            assert result.has_m == zm.m_enabled
    # End test_output_crs method

    @mark.zm
    def test_environment_settings(self, world_features, mem_gpkg):
        """
        Test dissolve using extent and analysis settings
        """
        source = world_features['admin_a']
        target = FeatureClass(geopackage=mem_gpkg, name='admin_settings_a')
        crs = CRS.from_epsg(3857)
        extent = Extent.from_bounds(-12.5, 7, 15, 27, crs=WGS84)
        with (Swap(Setting.EXTENT, extent),
              Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED),
              Swap(Setting.Z_VALUE, 123.456),
              Swap(Setting.OUTPUT_COORDINATE_SYSTEM, crs)):
            result = dissolve(
                source, target=target,
                group_fields=('CONTINENT', 'COUNTRY', 'DISPUTED'))
        assert len(result) == 20
        assert result.spatial_reference_system.srs_id == 3857
        assert result.has_z
        assert result.has_m
    # End test_environment_settings method
# End TestDissolve class


class TestEliminate:
    """
    Test Eliminate
    """
    @mark.parametrize('name, is_gcs', [
        ('hydro_a', True),
        ('hydro_6654_zm_a', False)
    ])
    @mark.parametrize('merge_option', [
        EliminateMergeOption.AREA_SMALLEST,
        EliminateMergeOption.AREA_LARGEST,
        EliminateMergeOption.LENGTH_SHORTEST,
        EliminateMergeOption.LENGTH_LONGEST,
    ])
    @mark.parametrize('xy_tolerance', [
        None,
        0,
        0.001,
    ])
    def test_feature_class(self, ntdb_zm_small, mem_gpkg, name, is_gcs, merge_option, xy_tolerance):
        """
        Test eliminating islands from a polygon feature class
        """
        if is_gcs and xy_tolerance:
            xy_tolerance /= 1000
        source = ntdb_zm_small[name]
        target = FeatureClass(geopackage=mem_gpkg, name='hydro_elim_a')
        fc = eliminate(
            source, target=target, expression="ENTITY = 'Island'",
            merge_option=merge_option, xy_tolerance=xy_tolerance)
        assert fc.name == target.name
        assert len(fc) < len(source)
        island_count = fc.geopackage.connection.execute(
            'SELECT COUNT(*) FROM hydro_elim_a WHERE ENTITY = ?',
            ('Island',)).fetchone()[0]
        assert island_count == 0
    # End test_feature_class method

    @mark.zm
    def test_environment_settings(self, ntdb_zm_small, mem_gpkg):
        """
        Test eliminate using extent and analysis settings
        """
        source = ntdb_zm_small['hydro_a']
        target = FeatureClass(geopackage=mem_gpkg, name='hydro_settings_a')
        crs = CRS.from_epsg(3857)
        extent = Extent.from_bounds(-114.4, 51.05, -114.2, 51.2, crs=WGS84)
        with (Swap(Setting.EXTENT, extent),
              Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED),
              Swap(Setting.Z_VALUE, 123.456),
              Swap(Setting.OUTPUT_COORDINATE_SYSTEM, crs)):
            result = eliminate(
                source, target=target, expression="ENTITY = 'Island'",
                merge_option=EliminateMergeOption.LENGTH_LONGEST)
        assert len(result) == 121
        assert result.spatial_reference_system.srs_id == 3857
        assert result.has_z
        assert result.has_m
    # End test_environment_settings method
# End TestEliminate class


class TestEliminatePolygonPart:
    """
    Test Eliminate Polygon Part
    """
    @mark.parametrize('fc_name, shape_type, srs_id, has_z, has_m', [
        ('hydro_a', ShapeType.polygon, 4617, False, False),
        param('hydro_lcc_a', ShapeType.polygon, 102002, False, False, marks=mark.large),
        param('hydro_utm11_zm_a', ShapeType.polygon, 2955, True, True, marks=mark.large),
        param('structures_a', ShapeType.polygon, 4617, False, False, marks=mark.large),
        param('structures_10tm_a', ShapeType.polygon, 102179, False, False, marks=mark.large),
        param('structures_6654_ma', ShapeType.multi_polygon, 6654, False, False, marks=mark.large),
        ('structures_10tm_z_ma', ShapeType.multi_polygon, 102179, True, False),
    ])
    @mark.parametrize('condition', [
        EliminateConditionOption.AREA,
        EliminateConditionOption.PERCENT,
        EliminateConditionOption.AREA_AND_PERCENT,
        EliminateConditionOption.AREA_OR_PERCENT,
    ])
    @mark.parametrize('area', [
        SquareMetres(0),
        SquareMetres(1000),
        '1 hectare',
    ])
    @mark.parametrize('percentage', [
        0,
        25,
        50,
    ])
    @mark.parametrize('contained_only', [
        True,
        False,
    ])
    def test_feature_class(self, ntdb_zm_small, mem_gpkg, fc_name,
                           shape_type, srs_id, has_z, has_m, condition, area,
                           percentage, contained_only):
        """
        Test polygon elimination with polygon and multipolygon feature classes
        in geographic and projected coordinate systems
        """
        source = ntdb_zm_small[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name='output_fc')
        result = eliminate_polygon_part(
            source, target, condition=condition, area=area,
            percentage=percentage, contained_only=contained_only)
        assert result.name == target.name
        assert len(result) == len(source)
        assert result.shape_type is shape_type
        assert result.spatial_reference_system.srs_id == srs_id
        assert result.has_z is has_z
        assert result.has_m is has_m
    # End test_feature_class method

    def test_output_crs(self, ntdb_zm_small, mem_gpkg):
        """
        Test polygon elimination with output CRS and Z/M enabled
        """
        source = ntdb_zm_small['hydro_a']
        target = FeatureClass(geopackage=mem_gpkg, name='output_fc')
        crs = CRS.from_authority(auth_name=EPSG, code=2955)
        with (Swap(Setting.OUTPUT_COORDINATE_SYSTEM, crs),
              Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED),
              Swap(Setting.Z_VALUE, 123.456)):
            result = eliminate_polygon_part(
                source, target, condition=EliminateConditionOption.AREA,
                area=SquareMetres(0), percentage=0, contained_only=False)
        assert result.spatial_reference_system.srs_id == 2955
        assert result.has_z
        assert result.has_m
    # End test_output_crs method
# End TestEliminatePolygonPart class


if __name__ == '__main__':  # pragma: no cover
    pass
