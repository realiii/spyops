# -*- coding: utf-8 -*-
"""
Tests for Proximity
"""


from bottleneck import nanmean
from fudgeo import FeatureClass, Table
from fudgeo.geometry.linestring import LineString
from numpy import array
from pyproj import CRS
from pytest import mark, param, approx

from spyops.analysis import (
    buffer, create_thiessen_polygons, generate_near_table, multiple_buffer,
    near)
from spyops.analysis.proximity import generate_origin_destination_links
from spyops.crs.constant import WGS84
from spyops.unit.enumeration import DistanceUnit, LengthUnit
from spyops.unit.linear import DecimalDegrees, Kilometers, Meters, Miles
from spyops.environment import Extent, OutputMOption, OutputZOption, Setting
from spyops.environment.context import Swap
from spyops.shared.enumeration import (
    BufferTypeOption, DissolveOption, SearchRadiusOption, SideOption)
from spyops.shared.field import NEAR_DIST, NEAR_FC, NEAR_FID, ORIG_FID

pytestmark = [mark.proximity, mark.analysis]


def _single_feature_where_clause(source):
    """
    Where clause selecting the first source feature
    """
    source_fid, = source.select(
        include_primary=True, include_geometry=False).fetchone()
    field = source.primary_key_field.escaped_name
    return source_fid, f'{field} = {source_fid}'


class TestBuffer:
    """
    Test Buffer
    """
    @mark.parametrize('fc_name, distance, expected', [
        ('admin_a', Kilometers(12.345), 6),
        ('admin_a', DecimalDegrees(1.2345), 6),
        ('admin_a', 'NUM_DIST', 6),
        param('admin_a', 'LIN_UNIT', 6, marks=mark.large),
        param('admin_a', 'ANG_UNIT', 6, marks=mark.large),
        ('admin_a', 'MIX_UNIT', 6),
        param('admin_mp_a', Kilometers(12.345), 6, marks=mark.slow),
        param('admin_mp_a', DecimalDegrees(1.2345), 6, marks=mark.slow),
        param('admin_mp_a', 'NUM_DIST', 6, marks=mark.slow),
        param('admin_mp_a', 'LIN_UNIT', 6, marks=mark.slow),
        param('admin_mp_a', 'ANG_UNIT', 6, marks=mark.slow),
        param('admin_mp_a', 'MIX_UNIT', 6, marks=mark.slow),
        param('admin_lcc_na_a', Kilometers(12.345), 6, marks=mark.slow),
        param('admin_lcc_na_a', DecimalDegrees(1.2345), 6, marks=mark.slow),
        param('admin_lcc_na_a', 'NUM_DIST', 6, marks=mark.slow),
        param('admin_lcc_na_a', 'LIN_UNIT', 6, marks=mark.slow),
        param('admin_lcc_na_a', 'ANG_UNIT', 6, marks=mark.slow),
        param('admin_lcc_na_a', 'MIX_UNIT', 6, marks=mark.slow),
        param('admin_lcc_na_mp_a', Kilometers(12.345), 6, marks=mark.slow),
        param('admin_lcc_na_mp_a', DecimalDegrees(1.2345), 6, marks=mark.slow),
        param('admin_lcc_na_mp_a', 'NUM_DIST', 6, marks=mark.slow),
        param('admin_lcc_na_mp_a', 'LIN_UNIT', 6, marks=mark.slow),
        param('admin_lcc_na_mp_a', 'ANG_UNIT', 6, marks=mark.slow),
        param('admin_lcc_na_mp_a', 'MIX_UNIT', 6, marks=mark.slow),
    ])
    @mark.parametrize('buffer_type', [
        param(BufferTypeOption.PLANAR, marks=mark.large),
        BufferTypeOption.GEODESIC,
    ])
    @mark.parametrize('side_option', [
        SideOption.FULL,
        param(SideOption.ONLY_OUTSIDE, marks=mark.large),
    ])
    def test_list_polygon(self, mem_gpkg, buffering, fc_name, distance, expected, buffer_type, side_option):
        """
        Test Dissolve List for Polygon
        """
        fields = 'COUNTRY', 'ADMINTYPE', 'LAND_RANK'
        source = buffering[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_buffer')
        with Swap(Setting.EXTENT, Extent.from_bounds(-145, 45, -90, 85, crs=WGS84)):
            result = buffer(
                source, target=target, distance=distance,
                buffer_type=buffer_type, side_option=side_option,
                dissolve_option=DissolveOption.LIST, group_fields=fields)
            assert len(result) == expected
    # End test_list_polygon method

    def test_sans_attr(self, mem_gpkg, buffering):
        """
        Test Polygon with no Attributes
        """
        source = buffering['admin_sans_attr_a']
        target = FeatureClass(geopackage=mem_gpkg, name=f'sans_all_buffer')
        with Swap(Setting.EXTENT, Extent.from_bounds(-145, 45, -90, 85, crs=WGS84)):
            result = buffer(
                source, target=target, distance=Meters(1234.5),
                buffer_type=BufferTypeOption.PLANAR, side_option=SideOption.FULL,
                dissolve_option=DissolveOption.ALL)
            assert len(result) == 1

        target = FeatureClass(geopackage=mem_gpkg, name=f'sans_none_buffer')
        with Swap(Setting.EXTENT, Extent.from_bounds(-145, 45, -90, 85, crs=WGS84)):
            result = buffer(
                source, target=target, distance=Meters(1234.5),
                buffer_type=BufferTypeOption.PLANAR, side_option=SideOption.FULL,
                dissolve_option=DissolveOption.NONE)
            assert len(result) == 11
    # End test_sans_attr method

    @mark.zm
    @mark.parametrize('fc_name, distance, extent', [
        ('admin_a', Kilometers(12.345), (-2318644.25, 1008274.1875, -765862.3125, 2723458.75)),
        ('roads_l', Miles(12.345), (-1406919.0, 1003453.0, -872218.0625, 1636588.625)),
        ('airports_p', Meters(20_000), (-1377437.125, 984348.8125, -979955.375, 1559509.375)),
    ])
    @mark.parametrize('buffer_type', [
        BufferTypeOption.PLANAR,
        BufferTypeOption.GEODESIC,
    ])
    def test_output_settings(self, mem_gpkg, buffering, fc_name, distance, extent, buffer_type):
        """
        Test Buffering with Z output and M output + reprojecting features
        """
        source = buffering[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_buffer')
        with (Swap(Setting.EXTENT, Extent.from_bounds(-116, 48, -110, 54, crs=WGS84)),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED),
              Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.Z_VALUE, 123.456),
              Swap(Setting.OUTPUT_COORDINATE_SYSTEM, CRS.from_authority('ESRI', 102009))):
            result = buffer(
                source, target=target, distance=distance,
                buffer_type=buffer_type, side_option=SideOption.FULL,
                dissolve_option=DissolveOption.NONE)
            assert result.has_z
            assert result.has_m
            assert result.spatial_reference_system.srs_id == 102009
            assert approx(result.extent, abs=1) == extent
    # End test_output_settings method

    @mark.parametrize('fc_name, distance, expected', [
        ('roads_l', Kilometers(12.345), 4),
        ('roads_l', DecimalDegrees(1.2345), 4),
        ('roads_l', 'NUM_DIST', 4),
        param('roads_l', 'LIN_UNIT', 4, marks=mark.large),
        param('roads_l', 'ANG_UNIT', 4, marks=mark.large),
        ('roads_l', 'MIX_UNIT', 4),
    ])
    @mark.parametrize('buffer_type', [
        param(BufferTypeOption.PLANAR, marks=mark.large),
        BufferTypeOption.GEODESIC,
    ])
    @mark.parametrize('side_option', [
        SideOption.FULL,
        param(SideOption.LEFT, marks=mark.large),
        param(SideOption.RIGHT, marks=mark.large),
    ])
    def test_list_line(self, mem_gpkg, buffering, fc_name, distance, expected, buffer_type, side_option):
        """
        Test Dissolve List for line
        """
        fields = 'ISO_CC', 'RANK'
        source = buffering[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_buffer')
        with Swap(Setting.EXTENT, Extent.from_bounds(27, 45, 56, 70, crs=WGS84)):
            result = buffer(
                source, target=target, distance=distance,
                buffer_type=buffer_type, side_option=side_option,
                dissolve_option=DissolveOption.LIST, group_fields=fields)
            assert len(result) == expected
    # End test_list_line method

    @mark.parametrize('fc_name, distance, expected', [
        param('airports_p', Meters(200), 101, marks=mark.large),
        param('airports_p', DecimalDegrees(0.01), 101, marks=mark.large),
        param('airports_p', 'NUM_DIST', 101, marks=mark.large),
        param('airports_p', 'LIN_UNIT', 101, marks=mark.large),
        param('airports_p', 'ANG_UNIT', 101, marks=mark.large),
        param('airports_p', 'MIX_UNIT', 101, marks=mark.large),
        param('airports_mp_p', Meters(200), 4, marks=mark.large),
        param('airports_mp_p', DecimalDegrees(0.01), 4, marks=mark.large),
        param('airports_mp_p', 'NUM_DIST', 4, marks=mark.large),
        param('airports_mp_p', 'LIN_UNIT', 4, marks=mark.large),
        param('airports_mp_p', 'ANG_UNIT', 4, marks=mark.large),
        param('airports_mp_p', 'MIX_UNIT', 4, marks=mark.large),
        ('airports_lcc_na_p', Meters(200), 103),
        ('airports_lcc_na_p', DecimalDegrees(0.01), 103),
        ('airports_lcc_na_p', 'NUM_DIST', 103),
        ('airports_lcc_na_p', 'LIN_UNIT', 103),
        ('airports_lcc_na_p', 'ANG_UNIT', 103),
        ('airports_lcc_na_p', 'MIX_UNIT', 103),
        param('airports_lcc_na_mp_p', Meters(200), 3, marks=mark.large),
        param('airports_lcc_na_mp_p', DecimalDegrees(0.01), 3, marks=mark.large),
        param('airports_lcc_na_mp_p', 'NUM_DIST', 3, marks=mark.large),
        param('airports_lcc_na_mp_p', 'LIN_UNIT', 3, marks=mark.large),
        param('airports_lcc_na_mp_p', 'ANG_UNIT', 3, marks=mark.large),
        param('airports_lcc_na_mp_p', 'MIX_UNIT', 3, marks=mark.large),
    ])
    @mark.parametrize('buffer_type', [
        param(BufferTypeOption.PLANAR, marks=mark.large),
        BufferTypeOption.GEODESIC,
    ])
    def test_list_point(self, mem_gpkg, buffering, fc_name, distance, expected, buffer_type):
        """
        Test Dissolve List Point
        """
        if 'mp' in fc_name:
            fields = 'ISO_CC'
        else:
            fields = 'ISO_CC', 'IATA'
        source = buffering[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_buffer')
        with Swap(Setting.EXTENT, Extent.from_bounds(-145, 45, -90, 85, crs=WGS84)):
            result = buffer(
                source, target=target, distance=distance,
                buffer_type=buffer_type, side_option=SideOption.FULL,
                dissolve_option=DissolveOption.LIST, group_fields=fields)
            assert len(result) == expected
    # End test_list_point method

    @mark.parametrize('fc_name, distance', [
        ('admin_a', Kilometers(12.345)),
        ('admin_a', DecimalDegrees(1.2345)),
        ('admin_a', 'NUM_DIST'),
        param('admin_a', 'LIN_UNIT', marks=mark.large),
        param('admin_a', 'ANG_UNIT', marks=mark.large),
        ('admin_a', 'MIX_UNIT'),
        param('admin_mp_a', Kilometers(12.345), marks=mark.slow),
        param('admin_mp_a', DecimalDegrees(1.2345), marks=mark.slow),
        param('admin_mp_a', 'NUM_DIST', marks=mark.slow),
        param('admin_mp_a', 'LIN_UNIT', marks=mark.slow),
        param('admin_mp_a', 'ANG_UNIT', marks=mark.slow),
        param('admin_mp_a', 'MIX_UNIT', marks=mark.slow),
        param('admin_lcc_na_a', Kilometers(12.345), marks=mark.slow),
        param('admin_lcc_na_a', DecimalDegrees(1.2345), marks=mark.slow),
        param('admin_lcc_na_a', 'NUM_DIST', marks=mark.slow),
        param('admin_lcc_na_a', 'LIN_UNIT', marks=mark.slow),
        param('admin_lcc_na_a', 'ANG_UNIT', marks=mark.slow),
        param('admin_lcc_na_a', 'MIX_UNIT', marks=mark.slow),
        param('admin_lcc_na_mp_a', Kilometers(12.345), marks=mark.slow),
        param('admin_lcc_na_mp_a', DecimalDegrees(1.2345), marks=mark.slow),
        param('admin_lcc_na_mp_a', 'NUM_DIST', marks=mark.slow),
        param('admin_lcc_na_mp_a', 'LIN_UNIT', marks=mark.slow),
        param('admin_lcc_na_mp_a', 'ANG_UNIT', marks=mark.slow),
        param('admin_lcc_na_mp_a', 'MIX_UNIT', marks=mark.slow),
    ])
    @mark.parametrize('buffer_type', [
        param(BufferTypeOption.PLANAR, marks=mark.large),
        BufferTypeOption.GEODESIC,
    ])
    @mark.parametrize('side_option', [
        SideOption.FULL,
        param(SideOption.ONLY_OUTSIDE, marks=mark.large),
    ])
    def test_all_polygon(self, mem_gpkg, buffering, fc_name, distance, buffer_type, side_option):
        """
        Test Dissolve All for Polygon
        """
        source = buffering[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_buffer')
        with Swap(Setting.EXTENT, Extent.from_bounds(-145, 45, -90, 85, crs=WGS84)):
            result = buffer(
                source, target=target, distance=distance,
                buffer_type=buffer_type, side_option=side_option,
                dissolve_option=DissolveOption.ALL)
            assert len(result) == 1
    # End test_all_polygon method

    @mark.parametrize('fc_name, distance', [
        ('roads_l', Kilometers(12.345)),
        ('roads_l', DecimalDegrees(1.2345)),
        ('roads_l', 'NUM_DIST'),
        param('roads_l', 'LIN_UNIT', marks=mark.large),
        param('roads_l', 'ANG_UNIT', marks=mark.large),
        ('roads_l', 'MIX_UNIT'),
    ])
    @mark.parametrize('buffer_type', [
        param(BufferTypeOption.PLANAR, marks=mark.large),
        BufferTypeOption.GEODESIC,
    ])
    @mark.parametrize('side_option', [
        SideOption.FULL,
        param(SideOption.LEFT, marks=mark.large),
        param(SideOption.RIGHT, marks=mark.large),
    ])
    def test_all_line(self, mem_gpkg, buffering, fc_name, distance, buffer_type, side_option):
        """
        Test Dissolve All for line
        """
        source = buffering[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_buffer')
        with Swap(Setting.EXTENT, Extent.from_bounds(27, 45, 56, 70, crs=WGS84)):
            result = buffer(
                source, target=target, distance=distance,
                buffer_type=buffer_type, side_option=side_option,
                dissolve_option=DissolveOption.ALL)
            assert len(result) == 1
    # End test_all_line method

    @mark.parametrize('fc_name, distance', [
        param('airports_p', Meters(200), marks=mark.large),
        param('airports_p', DecimalDegrees(0.01), marks=mark.large),
        param('airports_p', 'NUM_DIST', marks=mark.large),
        param('airports_p', 'LIN_UNIT', marks=mark.large),
        param('airports_p', 'ANG_UNIT', marks=mark.large),
        param('airports_p', 'MIX_UNIT', marks=mark.large),
        param('airports_mp_p', Meters(200), marks=mark.large),
        param('airports_mp_p', DecimalDegrees(0.01), marks=mark.large),
        param('airports_mp_p', 'NUM_DIST', marks=mark.large),
        param('airports_mp_p', 'LIN_UNIT', marks=mark.large),
        param('airports_mp_p', 'ANG_UNIT', marks=mark.large),
        param('airports_mp_p', 'MIX_UNIT', marks=mark.large),
        ('airports_lcc_na_p', Meters(200)),
        ('airports_lcc_na_p', DecimalDegrees(0.01)),
        ('airports_lcc_na_p', 'NUM_DIST'),
        ('airports_lcc_na_p', 'LIN_UNIT'),
        ('airports_lcc_na_p', 'ANG_UNIT'),
        ('airports_lcc_na_p', 'MIX_UNIT'),
        param('airports_lcc_na_mp_p', Meters(200), marks=mark.large),
        param('airports_lcc_na_mp_p', DecimalDegrees(0.01), marks=mark.large),
        param('airports_lcc_na_mp_p', 'NUM_DIST', marks=mark.large),
        param('airports_lcc_na_mp_p', 'LIN_UNIT', marks=mark.large),
        param('airports_lcc_na_mp_p', 'ANG_UNIT', marks=mark.large),
        param('airports_lcc_na_mp_p', 'MIX_UNIT', marks=mark.large),
    ])
    @mark.parametrize('buffer_type', [
        param(BufferTypeOption.PLANAR, marks=mark.large),
        BufferTypeOption.GEODESIC,
    ])
    def test_all_point(self, mem_gpkg, buffering, fc_name, distance, buffer_type):
        """
        Test Dissolve All Point
        """
        source = buffering[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_buffer')
        with Swap(Setting.EXTENT, Extent.from_bounds(-145, 45, -90, 85, crs=WGS84)):
            result = buffer(
                source, target=target, distance=distance,
                buffer_type=buffer_type, side_option=SideOption.FULL,
                dissolve_option=DissolveOption.ALL)
            assert len(result) == 1
    # End test_all_point method

    @mark.parametrize('fc_name, distance, expected', [
        ('admin_a', Kilometers(12.345), 488),
        ('admin_a', DecimalDegrees(1.2345), 488),
        ('admin_a', 'NUM_DIST', 488),
        param('admin_a', 'LIN_UNIT', 488, marks=mark.large),
        param('admin_a', 'ANG_UNIT', 488, marks=mark.large),
        ('admin_a', 'MIX_UNIT', 488),
        param('admin_mp_a', Kilometers(12.345), 11, marks=mark.slow),
        param('admin_mp_a', DecimalDegrees(1.2345), 11, marks=mark.slow),
        param('admin_mp_a', 'NUM_DIST', 11, marks=mark.slow),
        param('admin_mp_a', 'LIN_UNIT', 11, marks=mark.slow),
        param('admin_mp_a', 'ANG_UNIT', 11, marks=mark.slow),
        param('admin_mp_a', 'MIX_UNIT', 11, marks=mark.slow),
        param('admin_lcc_na_a', Kilometers(12.345), 474, marks=mark.slow),
        param('admin_lcc_na_a', DecimalDegrees(1.2345), 474, marks=mark.slow),
        param('admin_lcc_na_a', 'NUM_DIST', 474, marks=mark.slow),
        param('admin_lcc_na_a', 'LIN_UNIT', 474, marks=mark.slow),
        param('admin_lcc_na_a', 'ANG_UNIT', 474, marks=mark.slow),
        param('admin_lcc_na_a', 'MIX_UNIT', 474, marks=mark.slow),
        param('admin_lcc_na_mp_a', Kilometers(12.345), 11, marks=mark.slow),
        param('admin_lcc_na_mp_a', DecimalDegrees(1.2345), 11, marks=mark.slow),
        param('admin_lcc_na_mp_a', 'NUM_DIST', 11, marks=mark.slow),
        param('admin_lcc_na_mp_a', 'LIN_UNIT', 11, marks=mark.slow),
        param('admin_lcc_na_mp_a', 'ANG_UNIT', 11, marks=mark.slow),
        param('admin_lcc_na_mp_a', 'MIX_UNIT', 11, marks=mark.slow),
    ])
    @mark.parametrize('buffer_type', [
        param(BufferTypeOption.PLANAR, marks=mark.large),
        BufferTypeOption.GEODESIC,
    ])
    @mark.parametrize('side_option', [
        SideOption.FULL,
        param(SideOption.ONLY_OUTSIDE, marks=mark.large),
    ])
    def test_none_polygon(self, mem_gpkg, buffering, fc_name, distance, expected, buffer_type, side_option):
        """
        Test Dissolve None for Polygon
        """
        source = buffering[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_buffer')
        with Swap(Setting.EXTENT, Extent.from_bounds(-145, 45, -90, 85, crs=WGS84)):
            result = buffer(
                source, target=target, distance=distance,
                buffer_type=buffer_type, side_option=side_option,
                dissolve_option=DissolveOption.NONE)
            assert len(result) == expected
    # End test_none_polygon method

    @mark.parametrize('side_option, buffer_type, fc_name, distance, expected', [
        param(SideOption.FULL, BufferTypeOption.PLANAR, 'roads_l', Kilometers(12.345), 807, marks=mark.large),
        param(SideOption.FULL, BufferTypeOption.PLANAR, 'roads_l', DecimalDegrees(1.2345), 807, marks=mark.large),
        param(SideOption.FULL, BufferTypeOption.PLANAR, 'roads_l', 'NUM_DIST', 807, marks=mark.large),
        param(SideOption.FULL, BufferTypeOption.PLANAR, 'roads_l', 'LIN_UNIT', 807, marks=mark.large),
        param(SideOption.FULL, BufferTypeOption.PLANAR, 'roads_l', 'ANG_UNIT', 807, marks=mark.large),
        param(SideOption.FULL, BufferTypeOption.PLANAR, 'roads_l', 'MIX_UNIT', 807, marks=mark.large),
        param(SideOption.LEFT, BufferTypeOption.PLANAR, 'roads_l', Kilometers(12.345), 807, marks=mark.large),
        param(SideOption.LEFT, BufferTypeOption.PLANAR, 'roads_l', DecimalDegrees(1.2345), 803, marks=mark.large),
        param(SideOption.LEFT, BufferTypeOption.PLANAR, 'roads_l', 'NUM_DIST', 805, marks=mark.large),
        param(SideOption.LEFT, BufferTypeOption.PLANAR, 'roads_l', 'LIN_UNIT', 807, marks=mark.large),
        param(SideOption.LEFT, BufferTypeOption.PLANAR, 'roads_l', 'ANG_UNIT', 803, marks=mark.large),
        param(SideOption.LEFT, BufferTypeOption.PLANAR, 'roads_l', 'MIX_UNIT', 804, marks=mark.large),
        param(SideOption.RIGHT, BufferTypeOption.PLANAR, 'roads_l', Kilometers(12.345), 807, marks=mark.large),
        param(SideOption.RIGHT, BufferTypeOption.PLANAR, 'roads_l', DecimalDegrees(1.2345), 803, marks=mark.large),
        param(SideOption.RIGHT, BufferTypeOption.PLANAR, 'roads_l', 'NUM_DIST', 805, marks=mark.large),
        param(SideOption.RIGHT, BufferTypeOption.PLANAR, 'roads_l', 'LIN_UNIT', 807, marks=mark.large),
        param(SideOption.RIGHT, BufferTypeOption.PLANAR, 'roads_l', 'ANG_UNIT', 803, marks=mark.large),
        param(SideOption.RIGHT, BufferTypeOption.PLANAR, 'roads_l', 'MIX_UNIT', 804, marks=mark.large),
        (SideOption.FULL, BufferTypeOption.GEODESIC, 'roads_l', Kilometers(12.345), 807),
        (SideOption.FULL, BufferTypeOption.GEODESIC, 'roads_l', DecimalDegrees(1.2345), 807),
        (SideOption.FULL, BufferTypeOption.GEODESIC, 'roads_l', 'NUM_DIST', 807),
        (SideOption.FULL, BufferTypeOption.GEODESIC, 'roads_l', 'LIN_UNIT', 807),
        (SideOption.FULL, BufferTypeOption.GEODESIC, 'roads_l', 'ANG_UNIT', 807),
        (SideOption.FULL, BufferTypeOption.GEODESIC, 'roads_l', 'MIX_UNIT', 807),
        param(SideOption.LEFT, BufferTypeOption.GEODESIC, 'roads_l', Kilometers(12.345), 807, marks=mark.large),
        (SideOption.LEFT, BufferTypeOption.GEODESIC, 'roads_l', DecimalDegrees(1.2345), 801),
        (SideOption.LEFT, BufferTypeOption.GEODESIC, 'roads_l', 'NUM_DIST', 804),
        param(SideOption.LEFT, BufferTypeOption.GEODESIC, 'roads_l', 'LIN_UNIT', 807, marks=mark.large),
        (SideOption.LEFT, BufferTypeOption.GEODESIC, 'roads_l', 'ANG_UNIT', 804),
        (SideOption.LEFT, BufferTypeOption.GEODESIC, 'roads_l', 'MIX_UNIT', 804),
        param(SideOption.RIGHT, BufferTypeOption.GEODESIC, 'roads_l', Kilometers(12.345), 807, marks=mark.large),
        (SideOption.RIGHT, BufferTypeOption.GEODESIC, 'roads_l', DecimalDegrees(1.2345), 801),
        (SideOption.RIGHT, BufferTypeOption.GEODESIC, 'roads_l', 'NUM_DIST', 804),
        param(SideOption.RIGHT, BufferTypeOption.GEODESIC, 'roads_l', 'LIN_UNIT', 807, marks=mark.large),
        (SideOption.RIGHT, BufferTypeOption.GEODESIC, 'roads_l', 'ANG_UNIT', 804),
        (SideOption.RIGHT, BufferTypeOption.GEODESIC, 'roads_l', 'MIX_UNIT', 804),
    ])
    def test_none_line(self, mem_gpkg, buffering, side_option, buffer_type, fc_name, distance, expected):
        """
        Test Dissolve None for line
        """
        source = buffering[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_buffer')
        with Swap(Setting.EXTENT, Extent.from_bounds(27, 45, 56, 70, crs=WGS84)):
            result = buffer(
                source, target=target, distance=distance,
                buffer_type=buffer_type, side_option=side_option,
                dissolve_option=DissolveOption.NONE)
            assert len(result) == expected
    # End test_none_line method

    @mark.parametrize('fc_name, distance, expected', [
        param('airports_p', Meters(200), 182, marks=mark.large),
        param('airports_p', DecimalDegrees(0.01), 182, marks=mark.large),
        param('airports_p', 'NUM_DIST', 182, marks=mark.large),
        param('airports_p', 'LIN_UNIT', 182, marks=mark.large),
        param('airports_p', 'ANG_UNIT', 182, marks=mark.large),
        param('airports_p', 'MIX_UNIT', 182, marks=mark.large),
        param('airports_mp_p', Meters(200), 4, marks=mark.large),
        param('airports_mp_p', DecimalDegrees(0.01), 4, marks=mark.large),
        param('airports_mp_p', 'NUM_DIST', 4, marks=mark.large),
        param('airports_mp_p', 'LIN_UNIT', 4, marks=mark.large),
        param('airports_mp_p', 'ANG_UNIT', 4, marks=mark.large),
        param('airports_mp_p', 'MIX_UNIT', 4, marks=mark.large),
        ('airports_lcc_na_p', Meters(200), 202),
        ('airports_lcc_na_p', DecimalDegrees(0.01), 202),
        ('airports_lcc_na_p', 'NUM_DIST', 202),
        ('airports_lcc_na_p', 'LIN_UNIT', 202),
        ('airports_lcc_na_p', 'ANG_UNIT', 202),
        ('airports_lcc_na_p', 'MIX_UNIT', 202),
        param('airports_lcc_na_mp_p', Meters(200), 3, marks=mark.large),
        param('airports_lcc_na_mp_p', DecimalDegrees(0.01), 3, marks=mark.large),
        param('airports_lcc_na_mp_p', 'NUM_DIST', 3, marks=mark.large),
        param('airports_lcc_na_mp_p', 'LIN_UNIT', 3, marks=mark.large),
        param('airports_lcc_na_mp_p', 'ANG_UNIT', 3, marks=mark.large),
        param('airports_lcc_na_mp_p', 'MIX_UNIT', 3, marks=mark.large),
    ])
    @mark.parametrize('buffer_type', [
        param(BufferTypeOption.PLANAR, marks=mark.large),
        BufferTypeOption.GEODESIC,
    ])
    def test_none_point(self, mem_gpkg, buffering, fc_name, distance, expected, buffer_type):
        """
        Test Dissolve None Point
        """
        source = buffering[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_buffer')
        with Swap(Setting.EXTENT, Extent.from_bounds(-145, 45, -90, 85, crs=WGS84)):
            result = buffer(
                source, target=target, distance=distance,
                buffer_type=buffer_type, side_option=SideOption.FULL,
                dissolve_option=DissolveOption.NONE)
            assert len(result) == expected
    # End test_none_point method

    def test_where_clause(self, mem_gpkg, buffering):
        """
        Test where clause
        """
        source = buffering['admin_a']
        _, where_clause = _single_feature_where_clause(source)
        target = FeatureClass(geopackage=mem_gpkg, name='buffer')
        result = buffer(
            source, target=target, distance=Kilometers(12.345),
            buffer_type=BufferTypeOption.GEODESIC,
            dissolve_option=DissolveOption.NONE, where_clause=where_clause)
        assert len(result) == 1
    # End test_where_clause method
# End TestBuffer class


class TestMultipleBuffer:
    """
    Test Multiple Buffer
    """
    @mark.parametrize('overlap, only, distances, expected', [
        (True, True, [-20, -10, 0, 10, 20, 35, 50], 24),
        (True, False, [-20, -10, 0, 10, 20, 35, 50], 28),
        (False, True, [-20, -10, 0, 10, 20, 35, 50], 6),
        (False, False, [-20, -10, 0, 10, 20, 35, 50], 7),
        (True, True, [-20, -10], 8),
        (True, False, [-20, -10], 12),
        (False, True, [-20, -10], 2),
        (False, False, [-20, -10], 3),
        (True, True, [10, 20, 35, 50], 16),
        (True, False, [10, 20, 35, 50], 16),
        (False, True, [10, 20, 35, 50], 4),
        (False, False, [10, 20, 35, 50], 4),
    ])
    @mark.parametrize('field_name', [
        'buffer_distance',
        None
    ])
    def test_polygons(self, mem_gpkg, buffering, overlap, only, distances, expected, field_name):
        """
        Test polygons
        """
        source = buffering['mb_boxes_a']
        target = FeatureClass(mem_gpkg, name=f'mb_boxes_buffer_a')
        result = multiple_buffer(
            source, target=target, distance_unit=DistanceUnit.KILOMETERS,
            distances=distances, buffer_type=BufferTypeOption.GEODESIC,
            overlapping=overlap, only_outside=only, field_name=field_name)
        assert not result.has_z
        assert not result.has_m
        assert len(result) == expected
    # End test_polygons method

    @mark.parametrize('overlap, only, distances, expected', [
        (True, True, [-20, -10, 0, 10, 20, 35, 50], 64),
        (True, False, [-20, -10, 0, 10, 20, 35, 50], 64),
        (False, True, [-20, -10, 0, 10, 20, 35, 50], 4),
        (False, False, [-20, -10, 0, 10, 20, 35, 50], 4),
        (True, True, [-20, -10], 0),
        (True, False, [-20, -10], 0),
        (False, True, [-20, -10], 0),
        (False, False, [-20, -10], 0),
        (True, True, [10, 20, 35, 50], 64),
        (True, False, [10, 20, 35, 50], 64),
        (False, True, [10, 20, 35, 50], 4),
        (False, False, [10, 20, 35, 50], 4),
    ])
    @mark.parametrize('field_name', [
        'buffer_distance',
        None
    ])
    def test_lines(self, mem_gpkg, buffering, overlap, only, distances, expected, field_name):
        """
        Test lines
        """
        source = buffering['mb_lines_l']
        target = FeatureClass(mem_gpkg, name=f'mb_lines_buffer_a')
        result = multiple_buffer(
            source, target=target, distance_unit=DistanceUnit.KILOMETERS,
            distances=distances, buffer_type=BufferTypeOption.GEODESIC,
            overlapping=overlap, only_outside=only, field_name=field_name)
        assert not result.has_z
        assert not result.has_m
        assert len(result) == expected
    # End test_lines method

    @mark.parametrize('overlap, only, distances, expected', [
        (True, True, [-20, -10, 0, 10, 20, 35, 50], 184),
        (True, False, [-20, -10, 0, 10, 20, 35, 50], 184),
        (False, True, [-20, -10, 0, 10, 20, 35, 50], 4),
        (False, False, [-20, -10, 0, 10, 20, 35, 50], 4),
        (True, True, [-20, -10], 0),
        (True, False, [-20, -10], 0),
        (False, True, [-20, -10], 0),
        (False, False, [-20, -10], 0),
        (True, True, [10, 20, 35, 50], 184),
        (True, False, [10, 20, 35, 50], 184),
        (False, True, [10, 20, 35, 50], 4),
        (False, False, [10, 20, 35, 50], 4),
    ])
    @mark.parametrize('field_name', [
        'buffer_distance',
        None
    ])
    def test_points(self, mem_gpkg, buffering, overlap, only, distances, expected, field_name):
        """
        Test points
        """
        source = buffering['mb_points_p']
        target = FeatureClass(mem_gpkg, name=f'mb_points_buffer_a')
        result = multiple_buffer(
            source, target=target, distance_unit=DistanceUnit.KILOMETERS,
            distances=distances, buffer_type=BufferTypeOption.GEODESIC,
            overlapping=overlap, only_outside=only, field_name=field_name)
        assert not result.has_z
        assert not result.has_m
        assert len(result) == expected
    # End test_points method

    @mark.zm
    @mark.parametrize('fc_name, extent', [
        ('mb_boxes_a', (-1525279.375, 1374077.125, -962867.9375, 1991558.375)),
        ('mb_lines_l', (-1686072.875, 1209916.375, -909135.4375, 1753811.125)),
        ('mb_points_p', (-1993130.625, 1041480.75, -758687.0625, 1959262.5)),
    ])
    @mark.parametrize('overlap', [
        True, False
    ])
    @mark.parametrize('only', [
        True, False
    ])
    def test_output_settings(self, mem_gpkg, buffering, fc_name, extent, overlap, only):
        """
        Test Buffering with Z output and M output + reprojecting features
        """
        source = buffering[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_buffer')
        with (Swap(Setting.EXTENT, Extent.from_bounds(-120, 35, -100, 60, crs=WGS84)),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED),
              Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.Z_VALUE, 123.456),
              Swap(Setting.OUTPUT_COORDINATE_SYSTEM, CRS.from_authority('ESRI', 102009))):
            result = multiple_buffer(
                source, target=target, distance_unit=DistanceUnit.MILES,
                distances=[5, 10, 20], buffer_type=BufferTypeOption.PLANAR,
                overlapping=overlap, only_outside=only,)
            assert result.has_z
            assert result.has_m
            assert result.spatial_reference_system.srs_id == 102009
            assert approx(result.extent, abs=1) == extent
    # End test_output_settings method

    def test_where_clause(self, mem_gpkg, buffering):
        """
        Test where clause
        """
        source = buffering['mb_points_p']
        source_fid, where_clause = _single_feature_where_clause(source)
        target = FeatureClass(geopackage=mem_gpkg, name='multiple_buffer')
        result = multiple_buffer(
            source, target=target, distance_unit=DistanceUnit.KILOMETERS,
            distances=[10, 20], buffer_type=BufferTypeOption.GEODESIC,
            overlapping=True, where_clause=where_clause)
        assert len(result) == 2
        orig_fids = result.select(ORIG_FID, include_geometry=False).fetchall()
        assert {fid for fid, in orig_fids} == {source_fid}
    # End test_where_clause method
# End TestMultipleBuffer class


class TestCreateThiessenPolygons:
    """
    Test Create Thiessen Polygons
    """
    @mark.parametrize('fc_name, tol, include, count, field_count', [
        ('structures_p', None, False, 3912, 3),
        ('structures_utm11_p', None, False, 3912, 3),
        ('structures_4617_p', None, False, 3912, 3),
        ('structures_6654_p', None, False, 3912, 3),
        ('structures_zm_p', None, False, 3912, 3),
        ('structures_utm11_zm_p', None, False, 3912, 3),
        ('structures_4617_zm_p', None, False, 3912, 3),
        ('structures_6654_zm_p', None, False, 3912, 3),
        ('structures_p', None, True, 3912, 11),
        ('structures_utm11_p', None, True, 3912, 11),
        ('structures_4617_p', None, True, 3912, 12),
        ('structures_6654_p', None, True, 3912, 11),
        ('structures_zm_p', None, True, 3912, 11),
        ('structures_utm11_zm_p', None, True, 3912, 11),
        ('structures_4617_zm_p', None, True, 3912, 11),
        ('structures_6654_zm_p', None, True, 3912, 11),
        ('structures_p', 0.001, True, 3566, 11),
        ('structures_utm11_p', 50, True, 3813, 11),
        ('structures_4617_p', 0.001, True, 3566, 12),
        ('structures_6654_p', 30, True, 3907, 11),
        ('structures_zm_p', 0.001, True, 3566, 11),
        ('structures_utm11_zm_p', 50, True, 3813, 11),
        ('structures_4617_zm_p', 0.001, True, 3566, 11),
        ('structures_6654_zm_p', 30, True, 3907, 11),
    ])
    def test_points(self, ntdb_zm_small, mem_gpkg, fc_name, tol, include, count, field_count):
        """
        Test points
        """
        source = ntdb_zm_small[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_a')
        result = create_thiessen_polygons(
            source, target=target, include_attributes=include, xy_tolerance=tol)
        assert result.has_z == source.has_z
        assert result.has_m == target.has_m
        assert len(result) == count
        assert len(result.fields) == field_count
    # End test_points method

    @mark.parametrize('fc_name, tol, include, count, field_count', [
        ('toponymy_10tm_mp', None, False, 142, 3),
        ('toponymy_10tm_m_mp', None, False, 142, 3),
        ('toponymy_10tm_z_mp', None, False, 142, 3),
        ('toponymy_10tm_zm_mp', None, False, 142, 3),
        ('toponymy_6654_mp', None, False, 142, 3),
        ('toponymy_6654_m_mp', None, False, 142, 3),
        ('toponymy_6654_z_mp', None, False, 142, 3),
        ('toponymy_6654_zm_mp', None, False, 142, 3),
        ('toponymy_mp', None, False, 142, 3),
        ('toponymy_m_mp', None, False, 142, 3),
        ('toponymy_z_mp', None, False, 142, 3),
        ('toponymy_zm_mp', None, False, 142, 3),
        ('transmission_m_mp', None, False, 11, 3),
        ('transmission_mp', None, False, 11, 3),
        ('transmission_z_mp', None, False, 11, 3),
        ('transmission_zm_mp', None, False, 11, 3),
        ('toponymy_10tm_mp', None, True, 142, 11),
        ('toponymy_10tm_m_mp', None, True, 142, 11),
        ('toponymy_10tm_z_mp', None, True, 142, 11),
        ('toponymy_10tm_zm_mp', None, True, 142, 11),
        ('toponymy_6654_mp', None, True, 142, 11),
        ('toponymy_6654_m_mp', None, True, 142, 11),
        ('toponymy_6654_z_mp', None, True, 142, 11),
        ('toponymy_6654_zm_mp', None, True, 142, 11),
        ('toponymy_mp', None, True, 142, 12),
        ('toponymy_m_mp', None, True, 142, 12),
        ('toponymy_z_mp', None, True, 142, 12),
        ('toponymy_zm_mp', None, True, 142, 12),
        ('transmission_m_mp', None, True, 11, 10),
        ('transmission_mp', None, True, 11, 10),
        ('transmission_z_mp', None, True, 11, 10),
        ('transmission_zm_mp', None, True, 11, 10),
        ('toponymy_10tm_mp', 50, True, 140, 11),
        ('toponymy_10tm_m_mp', 50, True, 140, 11),
        ('toponymy_10tm_z_mp', 50, True, 140, 11),
        ('toponymy_10tm_zm_mp', 50, True, 140, 11),
        ('toponymy_6654_mp', 30, True, 141, 11),
        ('toponymy_6654_m_mp', 30, True, 141, 11),
        ('toponymy_6654_z_mp', 30, True, 141, 11),
        ('toponymy_6654_zm_mp', 30, True, 141, 11),
        ('toponymy_mp', 0.001, True, 140, 12),
        ('toponymy_m_mp', 0.001, True, 140, 12),
        ('toponymy_z_mp', 0.001, True, 140, 12),
        ('toponymy_zm_mp', 0.001, True, 140, 12),
        ('transmission_m_mp', 0.001, True, 11, 10),
        ('transmission_mp', 0.001, True, 11, 10),
        ('transmission_z_mp', 0.001, True, 11, 10),
        ('transmission_zm_mp', 0.001, True, 11, 10),
    ])
    def test_multi_points(self, ntdb_zm_small, mem_gpkg, fc_name, tol, include, count, field_count):
        """
        Test multi points
        """
        source = ntdb_zm_small[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_a')
        result = create_thiessen_polygons(
            source, target=target, include_attributes=include, xy_tolerance=tol)
        assert result.has_z == source.has_z
        assert result.has_m == target.has_m
        assert len(result) == count
        assert len(result.fields) == field_count
    # End test_multi_points method

    @mark.zm
    @mark.parametrize('fc_name', [
        'toponymy_10tm_mp',
        'toponymy_10tm_m_mp',
        'toponymy_10tm_z_mp',
        'toponymy_10tm_zm_mp',
        'structures_p',
        'structures_m_p',
        'structures_z_p',
        'structures_zm_p',
    ])
    def test_settings(self, ntdb_zm_small, mem_gpkg, fc_name):
        """
        Test settings
        """
        source = ntdb_zm_small[fc_name]
        target = FeatureClass(geopackage=mem_gpkg, name=f'{fc_name}_a')
        with (Swap(Setting.EXTENT, Extent.from_bounds(-120, 35, -100, 60, crs=WGS84)),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED),
              Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.Z_VALUE, 123.456),
              Swap(Setting.OUTPUT_COORDINATE_SYSTEM, CRS.from_authority('ESRI', 102009))):
            result = create_thiessen_polygons(source, target=target)
            assert result.has_z
            assert result.has_m
            assert result.extent != source.extent
    # End test_settings method

    def test_where_clause(self, ntdb_zm_small, mem_gpkg):
        """
        Test where clause
        """
        source = ntdb_zm_small['structures_p']
        source_fids = [
            fid for fid, in source.select(
                include_primary=True, include_geometry=False).fetchmany(10)]
        field = source.primary_key_field.escaped_name
        where_clause = f'{field} IN ({", ".join(map(str, source_fids))})'
        target = FeatureClass(geopackage=mem_gpkg, name='thiessen')
        result = create_thiessen_polygons(
            source, target=target, include_attributes=True,
            where_clause=where_clause)
        orig_fids = result.select(ORIG_FID, include_geometry=False).fetchall()
        assert orig_fids
        assert {fid for fid, in orig_fids} <= set(source_fids)
        assert len(result) < len(source)
    # End test_where_clause method
# End TestCreateThiessenPolygons class


class TestNear:
    """
    Test Near
    """
    def test_source_operator_same(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source and operator are same feature class
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        assert len(source.fields) == 10
        fc = near(source, operator=source)
        assert fc is source
        assert len(fc.fields) == 19
        cursor = fc.select(NEAR_FID, include_geometry=False, include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 142
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
        assert len({frozenset(pairs) for pairs in data}) == 96
    # End test_source_operator_same method

    def test_source_point_operator_line(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source point and operator line
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['transmission_l']
        assert len(source.fields) == 10
        fc = near(source, operator=operator)
        assert fc is source
        assert len(fc.fields) == 19
        cursor = fc.select(NEAR_FID, include_geometry=False,
                           include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 142
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_point_operator_line method

    def test_source_line_operator_point(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source line and operator point
        """
        name = 'transmission_l'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['toponymy_p']
        assert len(source.fields) == 12
        fc = near(source, operator=operator)
        assert fc is source
        assert len(fc.fields) == 21
        cursor = fc.select(NEAR_FID, include_geometry=False,
                           include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 66
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_line_operator_point method

    def test_source_line_operator_mix(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source line and operator mix of geometries and crs
        """
        name = 'transmission_10tm_l'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        names = 'toponymy_6654_p', 'structures_lcc_p', 'structures_a'
        operators = [ntdb_zm_small[name] for name in names]
        assert len(source.fields) == 12
        fc = near(source, operator=operators)
        assert fc is source
        assert len(fc.fields) == 21
        cursor = fc.select([NEAR_FID, NEAR_FC], include_geometry=False,
                           include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 66
        oid, nid, fcs = zip(*data)
        assert None not in oid
        assert None not in nid
        assert None not in fcs
        assert set(fcs) == {'structures_lcc_p', 'structures_a', 'toponymy_6654_p'}
    # End test_source_line_operator_mix method

    @mark.parametrize('unit, expected', [
        (LengthUnit.METERS, 1084.3),
        (LengthUnit.FEET, 3557.4),
    ])
    def test_length_unit(self, ntdb_zm_small, mem_gpkg, unit, expected):
        """
        Test length unit
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        fc = near(source, operator=source, length_unit=unit)
        cursor = fc.select(NEAR_DIST, include_geometry=False)
        distances = [d for d, in cursor.fetchall()]
        assert approx(nanmean(distances), abs=1) == expected
    # End test_length_unit method

    @mark.parametrize('radius, option, expected', [
        (Meters(500), SearchRadiusOption.PLANAR, 290.08),
        (Meters(500), SearchRadiusOption.GEODESIC, 290.38),
        (DecimalDegrees(0.005), SearchRadiusOption.PLANAR, 197.8),
        (DecimalDegrees(0.005), SearchRadiusOption.GEODESIC, 198),
    ])
    def test_radius(self, ntdb_zm_small, mem_gpkg, radius, option, expected):
        """
        Test radius and option
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        fc = near(source, operator=source, search_radius=radius,
                  search_option=option)
        cursor = fc.select(NEAR_DIST, include_geometry=False)
        distances = array([d for d, in cursor.fetchall()], dtype=float)
        assert approx(nanmean(distances), abs=1) == expected
    # End test_radius method

    def test_where_clause(self, ntdb_zm_small, mem_gpkg):
        """
        Test where clause
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        source_fid, where_clause = _single_feature_where_clause(source)
        fc = near(
            source, operator=ntdb_zm_small[name], where_clause=where_clause)
        cursor = fc.select(
            NEAR_FID, include_geometry=False, include_primary=True)
        results = [(fid, near_fid) for fid, near_fid in cursor.fetchall()
                   if near_fid is not None]
        assert len(results) == 1
        assert results[0][0] == source_fid
    # End test_where_clause method
# End TestNear class


class TestGenerateNearTableFindNearest:
    """
    Test Generate Near Table -- using Nearest e.g. closest_count=1
    """
    def test_source_operator_same(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source and operator are same feature class
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(source, operator=source, target=target)
        assert len(tbl.fields) == 11
        cursor = tbl.select(NEAR_FID, include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 142
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
        assert len({frozenset(pairs) for pairs in data}) == 96
    # End test_source_operator_same method

    def test_where_clause(self, ntdb_zm_small, mem_gpkg):
        """
        Test where clause
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        source_fid, where_clause = _single_feature_where_clause(source)
        target = Table(name='gnt', geopackage=mem_gpkg)
        result = generate_near_table(
            source, operator=ntdb_zm_small[name], target=target,
            where_clause=where_clause)
        data = result.select([ORIG_FID, NEAR_FID]).fetchall()
        assert len(data) == 1
        assert data[0][0] == source_fid
    # End test_where_clause method

    def test_source_point_operator_line(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source point and operator line
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['transmission_l']
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(source, operator=operator, target=target)
        assert len(tbl.fields) == 11
        cursor = tbl.select(NEAR_FID, include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 142
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_point_operator_line method

    def test_source_line_operator_point(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source line and operator point
        """
        name = 'transmission_l'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['toponymy_p']
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(source, operator=operator, target=target)
        assert len(tbl.fields) == 11
        cursor = tbl.select(NEAR_FID, include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 66
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_line_operator_point method

    def test_source_line_operator_mix(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source line and operator mix of geometries and crs
        """
        name = 'transmission_10tm_l'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        names = 'toponymy_6654_p', 'structures_lcc_p', 'structures_a'
        operators = [ntdb_zm_small[name] for name in names]
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(source, operator=operators, target=target)
        assert len(tbl.fields) == 11
        cursor = tbl.select([NEAR_FID, NEAR_FC], include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 66
        oid, nid, fcs = zip(*data)
        assert None not in oid
        assert None not in nid
        assert None not in fcs
        assert set(fcs) == {'structures_lcc_p', 'structures_a', 'toponymy_6654_p'}
    # End test_source_line_operator_mix method

    @mark.parametrize('unit, expected', [
        (LengthUnit.METERS, 1084.3),
        (LengthUnit.FEET, 3557.4),
    ])
    def test_length_unit(self, ntdb_zm_small, mem_gpkg, unit, expected):
        """
        Test length unit
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(source, operator=source, target=target, length_unit=unit)
        assert len(tbl) == len(source)
        cursor = tbl.select(NEAR_DIST)
        distances = [d for d, in cursor.fetchall()]
        assert approx(nanmean(distances), abs=1) == expected
    # End test_length_unit method

    @mark.parametrize('radius, option, expected', [
        (Meters(500), SearchRadiusOption.PLANAR, 290.08),
        (Meters(500), SearchRadiusOption.GEODESIC, 290.38),
        (DecimalDegrees(0.005), SearchRadiusOption.PLANAR, 197.8),
        (DecimalDegrees(0.005), SearchRadiusOption.GEODESIC, 198),
    ])
    def test_radius(self, ntdb_zm_small, mem_gpkg, radius, option, expected):
        """
        Test radius and option
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(source, operator=source, target=target,
                                  search_radius=radius, search_option=option)
        cursor = tbl.select(NEAR_DIST)
        distances = array([d for d, in cursor.fetchall()], dtype=float)
        assert approx(nanmean(distances), abs=1) == expected
    # End test_radius method
# End TestGenerateNearTableFindNearest class


class TestGenerateNearTableFindAll:
    """
    Test Generate Near Table -- Find All e.g. closest_count=None
    """
    def test_source_operator_same(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source and operator are same feature class
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(
            source, operator=source, target=target, closest_count=None)
        assert len(tbl.fields) == 11
        cursor = tbl.select(NEAR_FID, include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 142**2
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
        assert len({frozenset(pairs) for pairs in data}) == 20162
    # End test_source_operator_same method

    def test_source_point_operator_line(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source point and operator line
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['transmission_l']
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(
            source, operator=operator, target=target, closest_count=None)
        assert len(tbl.fields) == 11
        cursor = tbl.select(NEAR_FID, include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 142 * 66
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_point_operator_line method

    def test_source_line_operator_point(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source line and operator point
        """
        name = 'transmission_l'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['toponymy_p']
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(
            source, operator=operator, target=target, closest_count=None)
        assert len(tbl.fields) == 11
        cursor = tbl.select(NEAR_FID, include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 66 * 142
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_line_operator_point method

    @mark.slow
    def test_source_line_operator_mix(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source line and operator mix of geometries and crs
        """
        name = 'transmission_10tm_l'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        names = 'toponymy_6654_p', 'structures_lcc_p', 'structures_a'
        operators = [ntdb_zm_small[name] for name in names]
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(
            source, operator=operators, target=target, closest_count=None)
        assert len(tbl.fields) == 11
        cursor = tbl.select([NEAR_FID, NEAR_FC], include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 363_462
        oid, nid, fcs = zip(*data)
        assert None not in oid
        assert None not in nid
        assert None not in fcs
        assert set(fcs) == {'structures_lcc_p', 'structures_a', 'toponymy_6654_p'}
    # End test_source_line_operator_mix method

    @mark.parametrize('unit, expected', [
        (LengthUnit.METERS, 10214.4),
        (LengthUnit.FEET, 33512.1),
    ])
    def test_length_unit(self, ntdb_zm_small, mem_gpkg, unit, expected):
        """
        Test length unit
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(
            source, operator=source, target=target, length_unit=unit,
            closest_count=None)
        assert len(tbl) == len(source)**2
        cursor = tbl.select(NEAR_DIST)
        distances = [d for d, in cursor.fetchall()]
        assert approx(nanmean(distances), abs=1) == expected
    # End test_length_unit method

    @mark.parametrize('radius, option, count, expected', [
        (Meters(500), SearchRadiusOption.PLANAR, 178, 57.6),
        (Meters(500), SearchRadiusOption.GEODESIC, 178, 57.6),
        (DecimalDegrees(0.005), SearchRadiusOption.PLANAR, 166, 26.7),
        (DecimalDegrees(0.005), SearchRadiusOption.GEODESIC, 166, 26.7),
    ])
    def test_radius(self, ntdb_zm_small, mem_gpkg, radius, option, count, expected):
        """
        Test radius and option
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(
            source, operator=source, target=target,
            search_radius=radius, search_option=option,
            closest_count=None)
        assert len(tbl) == count
        cursor = tbl.select(NEAR_DIST)
        distances = array([d for d, in cursor.fetchall()], dtype=float)
        assert approx(nanmean(distances), abs=1) == expected
    # End test_radius method
# End TestGenerateNearTableFindAll class


class TestGenerateNearTableFindNNearest:
    """
    Test Generate Near Table -- Find N Nearest e.g. closest_count=5
    """
    def test_source_operator_same(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source and operator are same feature class
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(
            source, operator=source, target=target, closest_count=5)
        assert len(tbl.fields) == 11
        cursor = tbl.select(NEAR_FID, include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 142 * 5
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
        assert len({frozenset(pairs) for pairs in data}) == 710
    # End test_source_operator_same method

    def test_source_point_operator_line(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source point and operator line
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['transmission_l']
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(
            source, operator=operator, target=target, closest_count=5)
        assert len(tbl.fields) == 11
        cursor = tbl.select(NEAR_FID, include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 142 * 5
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_point_operator_line method

    def test_source_line_operator_point(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source line and operator point
        """
        name = 'transmission_l'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['toponymy_p']
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(
            source, operator=operator, target=target, closest_count=5)
        assert len(tbl.fields) == 11
        cursor = tbl.select(NEAR_FID, include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 66 * 5
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_line_operator_point method

    def test_source_line_operator_mix(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source line and operator mix of geometries and crs
        """
        name = 'transmission_10tm_l'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        names = 'toponymy_6654_p', 'structures_lcc_p', 'structures_a'
        operators = [ntdb_zm_small[name] for name in names]
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(
            source, operator=operators, target=target, closest_count=5)
        assert len(tbl.fields) == 11
        cursor = tbl.select([NEAR_FID, NEAR_FC], include_primary=True)
        data = cursor.fetchall()
        assert len(data) == 66 * 5
        oid, nid, fcs = zip(*data)
        assert None not in oid
        assert None not in nid
        assert None not in fcs
        assert set(fcs) == {'structures_lcc_p', 'structures_a', 'toponymy_6654_p'}
    # End test_source_line_operator_mix method

    @mark.parametrize('unit, expected', [
        (LengthUnit.METERS, 1464.2),
        (LengthUnit.FEET, 4803.9),
    ])
    def test_length_unit(self, ntdb_zm_small, mem_gpkg, unit, expected):
        """
        Test length unit
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(
            source, operator=source, target=target, length_unit=unit,
            closest_count=5)
        assert len(tbl) == len(source) * 5
        cursor = tbl.select(NEAR_DIST)
        distances = [d for d, in cursor.fetchall()]
        assert approx(nanmean(distances), abs=1) == expected
    # End test_length_unit method

    @mark.parametrize('radius, option, count, expected', [
        (Meters(1500), SearchRadiusOption.PLANAR, 529, 686.2),
        (Meters(1500), SearchRadiusOption.GEODESIC, 529, 686.2),
        (DecimalDegrees(0.01), SearchRadiusOption.PLANAR, 308, 354.1),
        (DecimalDegrees(0.01), SearchRadiusOption.GEODESIC, 308, 354.1),
    ])
    def test_radius(self, ntdb_zm_small, mem_gpkg, radius, option, count, expected):
        """
        Test radius and option
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = Table(name='gnt', geopackage=mem_gpkg)
        tbl = generate_near_table(
            source, operator=source, target=target,
            search_radius=radius, search_option=option,
            closest_count=5)
        assert len(tbl) == count
        cursor = tbl.select(NEAR_DIST)
        distances = array([d for d, in cursor.fetchall()], dtype=float)
        assert approx(nanmean(distances), abs=1) == expected
    # End test_radius method
# End TestGenerateNearTableFindNNearest class


class TestGenerateOriginDestinationLinksFindNearest:
    """
    Test Generate Origin Destination Links -- using Nearest e.g. closest_count=1
    """
    def test_source_operator_same(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source and operator are same feature class
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        fc = generate_origin_destination_links(
            source, operator=source, target=target)
        assert len(fc.fields) == 12
        cursor = fc.select(NEAR_FID, include_primary=True, include_geometry=False)
        data = cursor.fetchall()
        assert len(data) == 142
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
        assert len({frozenset(pairs) for pairs in data}) == 96
    # End test_source_operator_same method

    def test_where_clause(self, ntdb_zm_small, mem_gpkg):
        """
        Test where clause
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        source_fid, where_clause = _single_feature_where_clause(source)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        result = generate_origin_destination_links(
            source, operator=ntdb_zm_small['transmission_l'], target=target,
            where_clause=where_clause)
        data = result.select(
            [ORIG_FID, NEAR_FID], include_geometry=False).fetchall()
        assert len(data) == 1
        assert data[0][0] == source_fid
    # End test_where_clause method

    @mark.parametrize('field_name', [
        'ENTITY_NAME',
        'CODE',
    ])
    def test_source_operator_same_field(self, ntdb_zm_small, mem_gpkg, field_name):
        """
        Test when source and operator are same feature class and using field
        """
        name = 'structures_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        fc = generate_origin_destination_links(
            source, operator=source, target=target,
            source_field=field_name, operator_field=field_name)
        assert len(fc.fields) == 13
        cursor = fc.select(NEAR_FID, include_primary=True, include_geometry=False)
        data = cursor.fetchall()
        assert len(data) == 3909
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
        assert len({frozenset(pairs) for pairs in data}) == 3904
    # End test_source_operator_same_field method

    def test_source_point_operator_line(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source point and operator line
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['transmission_l']
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        fc = generate_origin_destination_links(source, operator=operator, target=target)
        assert len(fc.fields) == 12
        cursor = fc.select(NEAR_FID, include_primary=True, include_geometry=False)
        data = cursor.fetchall()
        assert len(data) == 142
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_point_operator_line method

    def test_source_line_operator_point(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source line and operator point
        """
        name = 'transmission_l'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['toponymy_p']
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        fc = generate_origin_destination_links(source, operator=operator, target=target)
        assert len(fc.fields) == 12
        cursor = fc.select(NEAR_FID, include_primary=True, include_geometry=False)
        data = cursor.fetchall()
        assert len(data) == 66
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_line_operator_point method

    @mark.parametrize('src_name', [
        'transmission_10tm_l',
        'transmission_10tm_zm_l',
    ])
    @mark.parametrize('op_name, count', [
        ('toponymy_6654_p', 66),
        ('structures_lcc_p', 66),
        ('structures_a', 56),
    ])
    def test_source_line_operator_mix(self, ntdb_zm_small, mem_gpkg, src_name, op_name, count):
        """
        Test when source line and operator mix of geometries and crs
        """
        source = ntdb_zm_small[src_name].copy(src_name, geopackage=mem_gpkg)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        fc = generate_origin_destination_links(
            source, operator=ntdb_zm_small[op_name], target=target)
        assert len(fc.fields) == 12
        cursor = fc.select([NEAR_FID, NEAR_FC], include_primary=True)
        data = cursor.fetchall()
        assert len(data) == count
        geoms, oid, nid, fcs = zip(*data)
        assert all(isinstance(g, LineString) for g in geoms)
        assert None not in oid
        assert None not in nid
        assert None not in fcs
        assert set(fcs) == {op_name}
        assert fc.spatial_reference_system.srs_id == 102179
        assert not fc.has_z
        assert not fc.has_m
    # End test_source_line_operator_mix method

    @mark.parametrize('unit, expected', [
        (LengthUnit.METERS, 1084.3),
        (LengthUnit.FEET, 3557.4),
    ])
    def test_length_unit(self, ntdb_zm_small, mem_gpkg, unit, expected):
        """
        Test length unit
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        fc = generate_origin_destination_links(source, operator=source, target=target, length_unit=unit)
        assert len(fc) == len(source)
        cursor = fc.select(NEAR_DIST, include_geometry=False)
        distances = [d for d, in cursor.fetchall()]
        assert approx(nanmean(distances), abs=1) == expected
    # End test_length_unit method

    @mark.parametrize('radius, option, expected', [
        (Meters(500), SearchRadiusOption.PLANAR, 290.08),
        (Meters(500), SearchRadiusOption.GEODESIC, 290.38),
        (DecimalDegrees(0.005), SearchRadiusOption.PLANAR, 197.8),
        (DecimalDegrees(0.005), SearchRadiusOption.GEODESIC, 198),
    ])
    def test_radius(self, ntdb_zm_small, mem_gpkg, radius, option, expected):
        """
        Test radius and option
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        fc = generate_origin_destination_links(
            source, operator=source, target=target,
            search_radius=radius, search_option=option)
        cursor = fc.select(NEAR_DIST, include_geometry=False)
        distances = array([d for d, in cursor.fetchall()], dtype=float)
        assert approx(nanmean(distances), abs=1) == expected
    # End test_radius method
# End TestGenerateOriginDestinationLinksFindNearest class


class TestGenerateOriginDestinationLinksFindAll:
    """
    Test Generate Origin Destination Links -- Find All e.g. closest_count=None
    """
    def test_source_operator_same(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source and operator are same feature class
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        tbl = generate_origin_destination_links(
            source, operator=source, target=target, closest_count=None)
        assert len(tbl.fields) == 12
        cursor = tbl.select(NEAR_FID, include_primary=True, include_geometry=False)
        data = cursor.fetchall()
        assert len(data) == 20022
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
        assert len({frozenset(pairs) for pairs in data}) == 20021
    # End test_source_operator_same method

    @mark.parametrize('field_name', [
        'ENTITY_NAME',
        'CODE',
    ])
    def test_source_operator_same_field(self, ntdb_zm_small, mem_gpkg, field_name):
        """
        Test when source and operator are same feature class and using field
        """
        name = 'structures_p'
        source = ntdb_zm_small[name].copy(
            name, geopackage=mem_gpkg, where_clause='OBJECTID <= 20')
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        fc = generate_origin_destination_links(
            source, operator=source, target=target, closest_count=None,
            source_field=field_name, operator_field=field_name)
        assert len(fc.fields) == 13
        cursor = fc.select(NEAR_FID, include_primary=True, include_geometry=False)
        data = cursor.fetchall()
        assert len(data) == 90
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
        assert len({frozenset(pairs) for pairs in data}) == 89
    # End test_source_operator_same_field method

    def test_source_point_operator_line(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source point and operator line
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['transmission_l']
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        tbl = generate_origin_destination_links(
            source, operator=operator, target=target, closest_count=None)
        assert len(tbl.fields) == 12
        cursor = tbl.select(NEAR_FID, include_primary=True, include_geometry=False)
        data = cursor.fetchall()
        assert len(data) == 142 * 66
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_point_operator_line method

    def test_source_line_operator_point(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source line and operator point
        """
        name = 'transmission_l'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['toponymy_p']
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        tbl = generate_origin_destination_links(
            source, operator=operator, target=target, closest_count=None)
        assert len(tbl.fields) == 12
        cursor = tbl.select(NEAR_FID, include_primary=True, include_geometry=False)
        data = cursor.fetchall()
        assert len(data) == 66 * 142
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_line_operator_point method

    @mark.parametrize('src_name', [
        'transmission_10tm_l',
        'transmission_10tm_zm_l',
    ])
    @mark.parametrize('op_name, count', [
        ('toponymy_6654_p', 9372),
        param('structures_lcc_p', 258192, marks=mark.slow),
        param('structures_a', 95883, marks=mark.slow),
    ])
    def test_source_line_operator_mix(self, ntdb_zm_small, mem_gpkg, src_name, op_name, count):
        """
        Test when source line and operator mix of geometries and crs
        """
        source = ntdb_zm_small[src_name].copy(src_name, geopackage=mem_gpkg)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        fc = generate_origin_destination_links(
            source, operator=ntdb_zm_small[op_name], target=target,
            closest_count=None)
        assert len(fc.fields) == 12
        cursor = fc.select([NEAR_FID, NEAR_FC], include_primary=True)
        data = cursor.fetchall()
        assert len(data) == count
        geoms, oid, nid, fcs = zip(*data)
        assert all(isinstance(g, LineString) for g in geoms)
        assert None not in oid
        assert None not in nid
        assert None not in fcs
        assert set(fcs) == {op_name}
        assert fc.spatial_reference_system.srs_id == 102179
        assert not fc.has_z
        assert not fc.has_m
    # End test_source_line_operator_mix method

    @mark.parametrize('unit, expected', [
        (LengthUnit.METERS, 10286.9),
        (LengthUnit.FEET, 33749.7),
    ])
    def test_length_unit(self, ntdb_zm_small, mem_gpkg, unit, expected):
        """
        Test length unit
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        tbl = generate_origin_destination_links(
            source, operator=source, target=target, length_unit=unit,
            closest_count=None)
        assert len(tbl) == 20022
        cursor = tbl.select(NEAR_DIST, include_geometry=False)
        distances = [d for d, in cursor.fetchall()]
        assert approx(nanmean(distances), abs=1) == expected
    # End test_length_unit method

    @mark.parametrize('radius, option, count, expected', [
        (Meters(500), SearchRadiusOption.PLANAR, 36, 284.9),
        (Meters(500), SearchRadiusOption.GEODESIC, 36, 285.2),
        (DecimalDegrees(0.005), SearchRadiusOption.PLANAR, 24, 184.8),
        (DecimalDegrees(0.005), SearchRadiusOption.GEODESIC, 24, 185.0),
    ])
    def test_radius(self, ntdb_zm_small, mem_gpkg, radius, option, count, expected):
        """
        Test radius and option
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        tbl = generate_origin_destination_links(
            source, operator=source, target=target,
            search_radius=radius, search_option=option,
            closest_count=None)
        assert len(tbl) == count
        cursor = tbl.select(NEAR_DIST, include_geometry=False)
        distances = array([d for d, in cursor.fetchall()], dtype=float)
        assert approx(nanmean(distances), abs=1) == expected
    # End test_radius method
# End TestGenerateOriginDestinationLinksFindAll class


class TestGenerateOriginDestinationLinksFindNNearest:
    """
    Test Generate Origin Destination Links -- Find N Nearest e.g. closest_count=5
    """
    def test_source_operator_same(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source and operator are same feature class
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        tbl = generate_origin_destination_links(
            source, operator=source, target=target, closest_count=5)
        assert len(tbl.fields) == 12
        cursor = tbl.select(NEAR_FID, include_primary=True, include_geometry=False)
        data = cursor.fetchall()
        assert len(data) == 142 * 5
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
        assert len({frozenset(pairs) for pairs in data}) == 709
    # End test_source_operator_same method

    @mark.parametrize('field_name', [
        'ENTITY_NAME',
        'CODE',
    ])
    def test_source_operator_same_field(self, ntdb_zm_small, mem_gpkg, field_name):
        """
        Test when source and operator are same feature class and using field
        """
        name = 'structures_p'
        source = ntdb_zm_small[name].copy(
            name, geopackage=mem_gpkg, where_clause='OBJECTID <= 100')
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        fc = generate_origin_destination_links(
            source, operator=source, target=target, closest_count=5,
            source_field=field_name, operator_field=field_name)
        assert len(fc.fields) == 13
        cursor = fc.select(NEAR_FID, include_primary=True, include_geometry=False)
        data = cursor.fetchall()
        assert len(data) == 458
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
        assert len({frozenset(pairs) for pairs in data}) == 457
    # End test_source_operator_same_field method

    def test_source_point_operator_line(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source point and operator line
        """
        name = 'toponymy_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['transmission_l']
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        tbl = generate_origin_destination_links(
            source, operator=operator, target=target, closest_count=5)
        assert len(tbl.fields) == 12
        cursor = tbl.select(NEAR_FID, include_primary=True, include_geometry=False)
        data = cursor.fetchall()
        assert len(data) == 142 * 5
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_point_operator_line method

    def test_source_line_operator_point(self, ntdb_zm_small, mem_gpkg):
        """
        Test when source line and operator point
        """
        name = 'transmission_l'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        operator = ntdb_zm_small['toponymy_p']
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        tbl = generate_origin_destination_links(
            source, operator=operator, target=target, closest_count=5)
        assert len(tbl.fields) == 12
        cursor = tbl.select(NEAR_FID, include_primary=True, include_geometry=False)
        data = cursor.fetchall()
        assert len(data) == 66 * 5
        oid, nid = zip(*data)
        assert None not in oid
        assert None not in nid
    # End test_source_line_operator_point method

    @mark.parametrize('src_name', [
        'transmission_10tm_l',
        'transmission_10tm_zm_l',
    ])
    @mark.parametrize('op_name, count', [
        ('toponymy_6654_p', 330),
        ('structures_lcc_p', 330),
        ('structures_a', 330),
    ])
    def test_source_line_operator_mix(self, ntdb_zm_small, mem_gpkg, src_name, op_name, count):
        """
        Test when source line and operator mix of geometries and crs
        """
        source = ntdb_zm_small[src_name].copy(src_name, geopackage=mem_gpkg)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        fc = generate_origin_destination_links(
            source, operator=ntdb_zm_small[op_name], target=target,
            closest_count=5)
        assert len(fc.fields) == 12
        cursor = fc.select([NEAR_FID, NEAR_FC], include_primary=True)
        data = cursor.fetchall()
        assert len(data) == count
        geoms, oid, nid, fcs = zip(*data)
        assert all(isinstance(g, LineString) for g in geoms)
        assert None not in oid
        assert None not in nid
        assert None not in fcs
        assert set(fcs) == {op_name}
        assert fc.spatial_reference_system.srs_id == 102179
        assert not fc.has_z
        assert not fc.has_m
    # End test_source_line_operator_mix method

    @mark.parametrize('unit, expected', [
        (LengthUnit.METERS, 2016.6),
        (LengthUnit.FEET, 6616.2),
    ])
    def test_length_unit(self, ntdb_zm_small, mem_gpkg, unit, expected):
        """
        Test length unit
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        tbl = generate_origin_destination_links(
            source, operator=source, target=target, length_unit=unit,
            closest_count=5)
        assert len(tbl) == len(source) * 5
        cursor = tbl.select(NEAR_DIST, include_geometry=False)
        distances = [d for d, in cursor.fetchall()]
        assert approx(nanmean(distances), abs=1) == expected
    # End test_length_unit method

    @mark.parametrize('radius, option, count, expected', [
        (Meters(1500), SearchRadiusOption.PLANAR, 456, 983.3),
        (Meters(1500), SearchRadiusOption.GEODESIC, 456, 984.2),
        (DecimalDegrees(0.01), SearchRadiusOption.PLANAR, 170, 661.4),
        (DecimalDegrees(0.01), SearchRadiusOption.GEODESIC, 170, 662.0),
    ])
    def test_radius(self, ntdb_zm_small, mem_gpkg, radius, option, count, expected):
        """
        Test radius and option
        """
        name = 'toponymy_10tm_p'
        source = ntdb_zm_small[name].copy(name, geopackage=mem_gpkg)
        target = FeatureClass(name='gnt', geopackage=mem_gpkg)
        tbl = generate_origin_destination_links(
            source, operator=source, target=target,
            search_radius=radius, search_option=option,
            closest_count=5)
        assert len(tbl) == count
        cursor = tbl.select(NEAR_DIST, include_geometry=False)
        distances = array([d for d, in cursor.fetchall()], dtype=float)
        assert approx(nanmean(distances), abs=1) == expected
    # End test_radius method
# End TestGenerateOriginDestinationLinksFindNNearest class


if __name__ == '__main__':  # pragma: no cover
    pass
