# -*- coding: utf-8 -*-
"""
Tests for Generalization
"""


from fudgeo import FeatureClass, Field
from fudgeo.enumeration import FieldType
from pyproj import CRS
from pytest import mark

from spyops.cartography import (
    simplify_line, simplify_polygon, smooth_line,
    smooth_polygon)
from spyops.unit.linear import Meters
from spyops.environment import OutputMOption, OutputZOption, Setting
from spyops.environment.context import Swap
from spyops.management import add_field, calculate_geometry_attributes
from spyops.shared.enumeration import GeometryAttribute, SmoothAlgorithmOption


class TestSimplifyLine:
    """
    Test Simplify Line
    """
    @mark.parametrize('tolerance', [
        0,
        Meters(50),
        0.0001
    ])
    @mark.parametrize('xy_tolerance', [
        0,
        None,
        0.0001
    ])
    def test_xy_tolerance(self, mem_gpkg, ntdb_zm_small, tolerance, xy_tolerance):
        """
        Test simplify line using xy tolerance
        """
        name = 'topography_l'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = FeatureClass(mem_gpkg, 'output_fc')
        field = Field('POINT_COUNT', data_type=FieldType.integer)
        add_field(source, fields=[field])
        attr = GeometryAttribute.POINT_COUNT
        calculate_geometry_attributes(
            source, field=field, geometry_attribute=attr)
        sql = """SELECT SUM(POINT_COUNT) FROM {}"""
        with source.geopackage.connection as cin:
            cursor = cin.execute(sql.format(source.name))
            start_count, = cursor.fetchone()
        simplify_line(source, target=target, tolerance=tolerance,
                      xy_tolerance=xy_tolerance)
        calculate_geometry_attributes(
            target, field=field, geometry_attribute=attr)
        with source.geopackage.connection as cin:
            cursor = cin.execute(sql.format(target.name))
            end_count, = cursor.fetchone()
        assert start_count > end_count
    # End test_xy_tolerance method

    @mark.zm
    @mark.parametrize('fc_name', [
        'topography_l',
        'topography_m_l',
        'topography_z_l',
        'topography_zm_l',
        'transmission_10tm_m_ml',
        'transmission_10tm_ml',
        'transmission_10tm_zm_ml',
        'transmission_10tm_z_ml',
    ])
    def test_output_crs_and_zm(self, mem_gpkg, ntdb_zm_small, fc_name):
        """
        Test output CRS and ZM
        """
        source = ntdb_zm_small[fc_name].copy(fc_name, geopackage=mem_gpkg)
        target = FeatureClass(mem_gpkg, 'output_fc')
        epsg_code = 6654
        with (Swap(Setting.OUTPUT_COORDINATE_SYSTEM, CRS(epsg_code)),
              Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED)):
            simplify_line(source, target=target, tolerance=Meters(100))
            assert target.has_z
            assert target.has_m
            assert target.spatial_reference_system.srs_id == epsg_code
    # End test_output_crs_and_zm method
# End TestSimplifyLine class


class TestSimplifyPolygon:
    """
    Test Simplify Polygon
    """
    @mark.parametrize('tolerance', [
        0,
        Meters(50),
        0.0001
    ])
    def test_xy_tolerance(self, mem_gpkg, ntdb_zm_small, tolerance):
        """
        Test simplify line using xy tolerance
        """
        name = 'hydro_lcc_zm_a'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = FeatureClass(mem_gpkg, 'output_fc')
        field = Field('POINT_COUNT', data_type=FieldType.integer)
        add_field(source, fields=[field])
        attr = GeometryAttribute.POINT_COUNT
        calculate_geometry_attributes(
            source, field=field, geometry_attribute=attr)
        sql = """SELECT SUM(POINT_COUNT) FROM {}"""
        with source.geopackage.connection as cin:
            cursor = cin.execute(sql.format(source.name))
            start_count, = cursor.fetchone()
        simplify_polygon(source, target=target, tolerance=tolerance)
        calculate_geometry_attributes(
            target, field=field, geometry_attribute=attr)
        with source.geopackage.connection as cin:
            cursor = cin.execute(sql.format(target.name))
            end_count, = cursor.fetchone()
        if not tolerance:
            assert start_count == end_count
        else:
            assert start_count > end_count
    # End test_xy_tolerance method

    @mark.zm
    @mark.parametrize('fc_name', [
        'hydro_4617_a',
        'hydro_6654_zm_a',
        'hydro_lcc_z_a',
        'hydro_utm11_m_a',
        'structures_6654_zm_ma',
    ])
    def test_output_crs_and_zm(self, mem_gpkg, ntdb_zm_small, fc_name):
        """
        Test output CRS and ZM
        """
        source = ntdb_zm_small[fc_name].copy(fc_name, geopackage=mem_gpkg)
        target = FeatureClass(mem_gpkg, 'output_fc')
        epsg_code = 6654
        with (Swap(Setting.OUTPUT_COORDINATE_SYSTEM, CRS(epsg_code)),
              Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED)):
            simplify_polygon(source, target=target, tolerance=Meters(100))
            assert target.has_z
            assert target.has_m
            assert target.spatial_reference_system.srs_id == epsg_code
    # End test_output_crs_and_zm method
# End TestSimplifyPolygon class


class TestSmoothLine:
    """
    Test Smooth Line
    """
    @mark.parametrize('tolerance', [
        0,
        Meters(50),
        0.0001
    ])
    @mark.parametrize('xy_tolerance', [
        0,
        None,
        0.0000001
    ])
    def test_xy_tolerance(self, mem_gpkg, ntdb_zm_small, tolerance, xy_tolerance):
        """
        Test smooth line using xy tolerance
        """
        name = 'topography_l'
        source = ntdb_zm_small[name].copy(
            name, geopackage=mem_gpkg, where_clause="""FID < 50""")
        target = FeatureClass(mem_gpkg, 'output_fc')
        field = Field('POINT_COUNT', data_type=FieldType.integer)
        add_field(source, fields=[field])
        attr = GeometryAttribute.POINT_COUNT
        calculate_geometry_attributes(
            source, field=field, geometry_attribute=attr)
        sql = """SELECT SUM(POINT_COUNT) FROM {}"""
        with source.geopackage.connection as cin:
            cursor = cin.execute(sql.format(source.name))
            start_count, = cursor.fetchone()
        smooth_line(source, target=target, tolerance=tolerance,
                    xy_tolerance=xy_tolerance)
        calculate_geometry_attributes(
            target, field=field, geometry_attribute=attr)
        with source.geopackage.connection as cin:
            cursor = cin.execute(sql.format(target.name))
            end_count, = cursor.fetchone()
        assert start_count <= end_count
    # End test_xy_tolerance method

    @mark.zm
    @mark.parametrize('fc_name', [
        'topography_l',
        'topography_m_l',
        'topography_z_l',
        'topography_zm_l',
        'transmission_10tm_m_ml',
        'transmission_10tm_ml',
        'transmission_10tm_zm_ml',
        'transmission_10tm_z_ml',
    ])
    def test_output_crs_and_zm(self, mem_gpkg, ntdb_zm_small, fc_name):
        """
        Test output CRS and ZM
        """
        source = ntdb_zm_small[fc_name].copy(
            fc_name, geopackage=mem_gpkg, where_clause="""FID < 50""")
        target = FeatureClass(mem_gpkg, 'output_fc')
        epsg_code = 6654
        with (Swap(Setting.OUTPUT_COORDINATE_SYSTEM, CRS(epsg_code)),
              Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED)):
            smooth_line(source, target=target, tolerance=Meters(100))
            assert target.has_z
            assert target.has_m
            assert target.spatial_reference_system.srs_id == epsg_code
    # End test_output_crs_and_zm method
# End TestSmoothLine class


class TestSmoothPolygon:
    """
    Test Smooth Polygon
    """
    @mark.parametrize('tolerance', [
        0,
        Meters(50),
        0.0001
    ])
    @mark.parametrize('xy_tolerance', [
        0,
        None,
        0.0000001
    ])
    def test_xy_tolerance(self, mem_gpkg, ntdb_zm_small, tolerance, xy_tolerance):
        """
        Test smooth polygon using xy tolerance
        """
        name = 'hydro_a'
        source = ntdb_zm_small[name].copy(
            name, geopackage=mem_gpkg, where_clause="""FID < 50""")
        target = FeatureClass(mem_gpkg, 'output_fc')
        field = Field('POINT_COUNT', data_type=FieldType.integer)
        add_field(source, fields=[field])
        attr = GeometryAttribute.POINT_COUNT
        calculate_geometry_attributes(
            source, field=field, geometry_attribute=attr)
        sql = """SELECT SUM(POINT_COUNT) FROM {}"""
        with source.geopackage.connection as cin:
            cursor = cin.execute(sql.format(source.name))
            start_count, = cursor.fetchone()
        smooth_polygon(source, target=target, tolerance=tolerance,
                       xy_tolerance=xy_tolerance)
        calculate_geometry_attributes(
            target, field=field, geometry_attribute=attr)
        with source.geopackage.connection as cin:
            cursor = cin.execute(sql.format(target.name))
            end_count, = cursor.fetchone()
        assert start_count <= end_count
    # End test_xy_tolerance method

    @mark.zm
    @mark.parametrize('fc_name', [
        'hydro_4617_a',
        'hydro_4617_m_a',
        'hydro_4617_z_a',
        'hydro_4617_zm_a',
        'structures_6654_ma',
        'structures_6654_z_ma',
        'structures_6654_zm_ma',
        'structures_6654_m_ma',
    ])
    @mark.parametrize('option', [
        SmoothAlgorithmOption.PAEK,
        SmoothAlgorithmOption.BEZIER,
    ])
    def test_output_crs_and_zm(self, mem_gpkg, ntdb_zm_small, fc_name, option):
        """
        Test output CRS and ZM
        """
        source = ntdb_zm_small[fc_name].copy(
            fc_name, geopackage=mem_gpkg, where_clause="""FID < 50""")
        target = FeatureClass(mem_gpkg, 'output_fc')
        epsg_code = 6654
        with (Swap(Setting.OUTPUT_COORDINATE_SYSTEM, CRS(epsg_code)),
              Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED)):
            smooth_polygon(source, algorithm_option=option,
                           target=target, tolerance=Meters(100))
            assert target.has_z
            assert target.has_m
            assert target.spatial_reference_system.srs_id == epsg_code
    # End test_output_crs_and_zm method
# End TestSmoothPolygon class


if __name__ == '__main__':  # pragma: no cover
    pass
