# -*- coding: utf-8 -*-
"""
Tests for the Sampling Query Classes
"""

from math import log, nan
from warnings import catch_warnings, simplefilter

from fudgeo import FeatureClass, Field
from fudgeo.enumeration import FieldType, ShapeType
from numpy import cumsum, isfinite
from pyproj import CRS
from pytest import approx, mark, raises
from shapely.geometry.linestring import LineString
from shapely.geometry.multilinestring import MultiLineString
from shapely.geometry.multipolygon import MultiPolygon
from shapely.geometry.point import Point
from shapely.geometry.polygon import Polygon
from shapely.measurement import length

from spyops.crs.constant import WGS84
from spyops.environment import OutputMOption, OutputZOption, Setting
from spyops.environment.context import Swap
from spyops.geometry.fish import fishnet_lines
from spyops.unit.linear import DecimalDegrees, Feet, Kilometres, Metres
from spyops.crs.util import crs_from_srs
from spyops.geometry.convert import GEOMETRY_AS_MULTILINE
from spyops.geometry.util import get_geoms
from spyops.query.management.sampling import (
    QueryCreateFishnet,
    QueryGeneratePointsAlongLinesDistance,
    QueryGeneratePointsAlongLinesField, QueryGeneratePointsAlongLinesPercentage,
    QueryGenerateRectanglesAlongLinesDistance,
    QueryGenerateRectanglesAlongLinesField,
    QueryGenerateRectanglesAlongLinesPercentage,
    QueryGenerateTransectsAlongLinesDistance,
    QueryGenerateTransectsAlongLinesField,
    QueryGenerateTransectsAlongLinesPercentage, QuerySubsetFeatures)
from spyops.shared.enumeration import (
    DistanceTypeOption, FishnetGeometryType, SubsetSizeOption)
from spyops.shared.exception import DistanceCalculationWarning


pytestmark = [mark.sampling, mark.query, mark.management]


class TestQueryCreateFishnet:
    """
    Test Query Create Fishnet
    """
    def test_cell_dimensions_are_converted_to_crs_units(self, mem_gpkg):
        """
        Test cell dimensions are converted from meters to CRS units.
        """
        crs = CRS.from_epsg(2263)
        cell_dim = Metres(100.)
        query = QueryCreateFishnet(
            target=FeatureClass(mem_gpkg, name='fishnet'),
            coordinate_system=crs,
            origin=Point(1000000, 200000),
            y_axis=Point(1000000, 200100), cell_width=cell_dim,
            cell_height=cell_dim, rows=1, columns=1, corner=None,
            geometry_type=FishnetGeometryType.POLYGON)
        geometries = query.build_features()
        geometry, = [geometry for geometry, _ in geometries]
        expected_dimension = cell_dim.metres / crs.axis_info[0].unit_conversion_factor
        x_min, y_min, x_max, y_max = geometry.bounds
        assert approx(expected_dimension, abs=0.1) == x_max - x_min
        assert approx(expected_dimension, abs=0.1) == y_max - y_min
    # End test_cell_dimensions_are_converted_to_crs_units method

    def test_build_features(self, mem_gpkg):
        """
        Test building fishnet features
        """
        target = FeatureClass(mem_gpkg, name='fishnet')
        query = QueryCreateFishnet(
            target=target,
            coordinate_system=CRS.from_epsg(26911),
            origin=Point(500000, 5500000), y_axis=Point(500000, 5500100),
            cell_width=Metres(100), cell_height=Metres(100), rows=2, columns=2,
            corner=None, geometry_type=FishnetGeometryType.POLYGON)
        assert query.source is None
        assert query.target is not target
        assert query.target is query.target_empty
        assert query.target.name == target.name
        assert len(query.target) == 0
        features = query.build_features()
        assert len(features) == 4
        assert all(not attrs for _, attrs in features)
        assert query._get_target_shape_type() == ShapeType.polygon
        assert crs_from_srs(query.spatial_reference_system).to_epsg() == 26911
    # End test_build_features method

    def test_build_features_with_missing_cell_dimensions(self, mem_gpkg):
        """
        Test cell dimensions are derived when they are None.
        """
        query = QueryCreateFishnet(
            target=FeatureClass(mem_gpkg, name='fishnet'),
            coordinate_system=CRS.from_epsg(26911),
            origin=Point(500000, 5500000), y_axis=Point(500000, 5500100),
            cell_width=None, cell_height=None, rows=2, columns=2,
            corner=Point(500200, 5500200),
            geometry_type=FishnetGeometryType.POLYGON)
        assert len(query.build_features()) == 4
    # End test_build_features_with_missing_cell_dimensions method

    def test_source_transformer(self, mem_gpkg):
        """
        Test source transformer
        """
        with Swap(Setting.OUTPUT_COORDINATE_SYSTEM, WGS84):
            query = QueryCreateFishnet(
                target=FeatureClass(mem_gpkg, name='fishnet'),
                coordinate_system=CRS.from_epsg(26911),
                origin=Point(500000, 5500000),
                y_axis=Point(500000, 5500100), cell_width=Metres(100),
                cell_height=Metres(100), rows=2, columns=2, corner=None,
                geometry_type=FishnetGeometryType.POLYGON)
            assert query.source_transformer is not None
            features = query.build_features()
        assert all(-180 <= geom.bounds[0] <= 180 for geom, _ in features)
        assert all(-90 <= geom.bounds[1] <= 90 for geom, _ in features)
    # End test_source_transformer method

    def test_build_polyline_features(self, mem_gpkg):
        """
        Test building fishnet line features
        """
        query = QueryCreateFishnet(
            target=FeatureClass(mem_gpkg, name='fishnet'),
            coordinate_system=CRS.from_epsg(26911),
            origin=Point(500000, 5500000), y_axis=Point(500000, 5500100),
            cell_width=Metres(100), cell_height=Metres(100), rows=2, columns=2,
            corner=None, geometry_type=FishnetGeometryType.POLYLINE)
        assert query.fisher is fishnet_lines
        features = query.build_features()
        assert len(features) == 6
        assert query._get_target_shape_type() == ShapeType.linestring
    # End test_build_polyline_features method

    @mark.parametrize(('z_option', 'm_option', 'expected'), (
        (OutputZOption.ENABLED, OutputMOption.DISABLED, (True, False)),
        (OutputZOption.DISABLED, OutputMOption.ENABLED, (False, True)),
        (OutputZOption.DISABLED, OutputMOption.DISABLED, (False, False))))
    def test_target_dimensions_follow_analysis_settings(
            self, mem_gpkg, z_option, m_option, expected):
        """
        Test target dimensions follow the analysis settings.
        """
        target = FeatureClass(mem_gpkg, name='fishnet')
        with (Swap(Setting.OUTPUT_Z_OPTION, z_option),
              Swap(Setting.OUTPUT_M_OPTION, m_option)):
            query = QueryCreateFishnet(
                target=target, coordinate_system=CRS.from_epsg(26911),
                origin=Point(500000, 5500000),
                y_axis=Point(500000, 5500100), cell_width=Metres(100),
                cell_height=Metres(100), rows=2, columns=2, corner=None,
                geometry_type=FishnetGeometryType.POLYGON)
            assert tuple(query._has_zm) == expected
            assert query.zm_config.z_enabled == expected[0]
            assert query.zm_config.m_enabled == expected[1]
            assert (query.geometry_config.caster is not None) == any(expected)
            result = query.target
        assert result.has_z == expected[0]
        assert result.has_m == expected[1]
    # End test_target_dimensions_follow_analysis_settings method
# End TestQueryCreateFishnet class


class TestQueryGeneratePointsAlongLinesPercentage:
    """
    Test Query Generate Points Along Lines using Percentage
    """
    @staticmethod
    def _get_query(ntdb_zm_small):
        source = ntdb_zm_small['transmission_l']
        return QueryGeneratePointsAlongLinesPercentage(
            source, target=None, placement=33, include_ends=False,
            where_clause='', distance_type=DistanceTypeOption.GEODESIC)
    # End _get_query method

    def test_is_2d(self, ntdb_zm_small):
        """
        Test is 2D
        """
        assert self._get_query(ntdb_zm_small)._is_2d
    # End test_is_2d method

    def test_get_unique_fields(self, ntdb_zm_small):
        """
        Test get unique fields
        """
        query = self._get_query(ntdb_zm_small)
        assert [f.name for f in query._get_unique_fields()] == ['ORIG_FID', 'SEQ_NUM', 'ALONG']
    # End test_get_unique_fields method

    def test_get_select_fields(self, ntdb_zm_small):
        """
        Test get select fields
        """
        query = self._get_query(ntdb_zm_small)
        assert [f.name for f in query._get_select_fields(query.source)] == ['fid', 'fid']
    # End test_get_select_fields method

    def test_get_target_shape_type(self, ntdb_zm_small):
        """
        Test get target shape type
        """
        query = self._get_query(ntdb_zm_small)
        assert query._get_target_shape_type() == ShapeType.point
    # End test_get_target_shape_type method

    def test_field_names_and_count(self, ntdb_zm_small):
        """
        Test field names and count
        """
        query = self._get_query(ntdb_zm_small)
        count, insert, select = query._field_names_and_count(query.source)
        assert count == 4
        assert insert == 'SHAPE, ORIG_FID, SEQ_NUM, ALONG'
        assert select == 'SHAPE "[WKBLineString]", fid, fid'
    # End test_field_names_and_count method

    @mark.parametrize('name, distance_type, expected', [
        ('transmission_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', DistanceTypeOption.PLANAR, DistanceTypeOption.PLANAR),
    ])
    def test_distance_type(self, ntdb_zm_small, name, distance_type, expected):
        """
        Test distance type
        """
        source = ntdb_zm_small[name]
        query = QueryGeneratePointsAlongLinesPercentage(
            source, target=None, placement=0.5, include_ends=False,
            where_clause='', distance_type=distance_type)
        assert query.distance_type == expected
    # End test_distance_type method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (6.6, 13.2, 19.8)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (6.6, 13.2, 19.8)),
        (ShapeType.multi_linestring, MultiLineString(
            [LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (6.6, 13.2, 19.8)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (6.6, 13.2, 19.8)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (6.6, 13.2, 19.8)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]), (13.2, 26.4, 39.6)),
    ])
    def test_get_values(self, ntdb_zm_small, shape_type, geom, expected):
        """
        Test get values
        """
        query = self._get_query(ntdb_zm_small)
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=None)
        assert approx(result, abs=0.1) == expected
    # End test_get_values method

    @mark.parametrize('placement, expected', [
        (10, 0),
        (nan, 1),
        (0, 1),
        (-10, 1),
        (100, 1),
        (110, 1),
    ])
    def test_get_values_counter(self, placement, expected):
        """
        Test get values, checking counter is incremented
        """
        query = QueryGeneratePointsAlongLinesPercentage(
            None, target=None, placement=placement,
            include_ends=False, where_clause='',
            distance_type=DistanceTypeOption.GEODESIC)
        query._get_values([], total_length=123, crs=WGS84, distance=None)
        assert query._counter == expected
    # End test_get_values_counter method

    def test_show_warning(self, ntdb_zm_small):
        """
        Test show warning
        """
        query = self._get_query(ntdb_zm_small)
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            query.show_warning()
            assert len(ws) == 0
        query._counter = 1
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            query.show_warning()
            assert len(ws) == 1
            w, = ws
            assert issubclass(w.category, DistanceCalculationWarning)
    # End test_show_warning method

    def test_insert(self, ntdb_zm_small, mem_gpkg,):
        """
        Test insert
        """
        source = ntdb_zm_small['transmission_l']
        target = FeatureClass(mem_gpkg, 'output_fc')
        query = QueryGeneratePointsAlongLinesPercentage(
            source, target=target, placement=33, include_ends=False,
            where_clause='', distance_type=DistanceTypeOption.GEODESIC)
        assert 'INTO output_fc(SHAPE, ORIG_FID, SEQ_NUM, ALONG)' in query.insert
    # End test_insert method

    @mark.parametrize('distance_type, name, expected', [
        (DistanceTypeOption.PLANAR, 'transmission_10tm_l', (129.27, 258.55, 387.82, 389.22, 778.44, 1167.66, 61.99, 123.99, 185.98, 2102.54, 4205.08, 6307.61)),
        (DistanceTypeOption.PLANAR, 'transmission_10tm_m_l', (129.27, 258.55, 387.82, 389.22, 778.44, 1167.66, 61.99, 123.99, 185.98, 2102.54, 4205.08, 6307.61)),
        (DistanceTypeOption.PLANAR, 'transmission_10tm_z_l', (129.27, 258.55, 387.82, 389.22, 778.44, 1167.66, 61.99, 123.99, 185.98, 2102.54, 4205.08, 6307.61)),
        (DistanceTypeOption.PLANAR, 'transmission_10tm_zm_l', (129.27, 258.55, 387.82, 389.22, 778.44, 1167.66, 61.99, 123.99, 185.98, 2102.54, 4205.08, 6307.61)),
        (DistanceTypeOption.PLANAR, 'transmission_6654_l', (129.38, 258.75, 388.13, 389.54, 779.08, 1168.62, 62.04, 124.09, 186.13, 2104.27, 4208.54, 6312.81)),
        (DistanceTypeOption.PLANAR, 'transmission_6654_m_l', (129.38, 258.75, 388.13, 389.54, 779.08, 1168.62, 62.04, 124.09, 186.13, 2104.27, 4208.54, 6312.81)),
        (DistanceTypeOption.PLANAR, 'transmission_6654_z_l', (129.38, 258.75, 388.13, 389.54, 779.08, 1168.62, 62.04, 124.09, 186.13, 2104.27, 4208.54, 6312.81)),
        (DistanceTypeOption.PLANAR, 'transmission_6654_zm_l', (129.38, 258.75, 388.13, 389.54, 779.08, 1168.62, 62.04, 124.09, 186.13, 2104.27, 4208.54, 6312.81)),
        (DistanceTypeOption.PLANAR, 'transmission_utm11_l', (129.38, 258.75, 388.13, 389.54, 779.08, 1168.62, 62.04, 124.09, 186.13, 2104.27, 4208.54, 6312.81)),
        (DistanceTypeOption.PLANAR, 'transmission_utm11_m_l', (129.38, 258.75, 388.13, 389.54, 779.08, 1168.62, 62.04, 124.09, 186.13, 2104.27, 4208.54, 6312.81)),
        (DistanceTypeOption.PLANAR, 'transmission_utm11_z_l', (129.38, 258.75, 388.13, 389.54, 779.08, 1168.62, 62.04, 124.09, 186.13, 2104.27, 4208.54, 6312.81)),
        (DistanceTypeOption.PLANAR, 'transmission_utm11_zm_l', (129.38, 258.75, 388.13, 389.54, 779.08, 1168.62, 62.04, 124.09, 186.13, 2104.27, 4208.54, 6312.81)),
        (DistanceTypeOption.GEODESIC, 'transmission_10tm_l', (129.42, 258.84, 388.26, 389.66, 779.33, 1169.00, 62.06, 124.12, 186.18, 2104.18, 4208.37, 6312.56)),
        (DistanceTypeOption.GEODESIC, 'transmission_10tm_m_l', (129.42, 258.84, 388.26, 389.66, 779.33, 1169.00, 62.06, 124.12, 186.18, 2104.18, 4208.37, 6312.56)),
        (DistanceTypeOption.GEODESIC, 'transmission_10tm_z_l', (129.42, 258.84, 388.26, 389.66, 779.33, 1169.00, 62.06, 124.12, 186.18, 2104.18, 4208.37, 6312.56)),
        (DistanceTypeOption.GEODESIC, 'transmission_10tm_zm_l', (129.42, 258.84, 388.26, 389.66, 779.33, 1169.00, 62.06, 124.12, 186.18, 2104.18, 4208.37, 6312.56)),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53)),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_m_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53)),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_z_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53)),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_zm_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53)),
        (DistanceTypeOption.GEODESIC, 'transmission_utm11_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53)),
        (DistanceTypeOption.GEODESIC, 'transmission_utm11_m_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53)),
        (DistanceTypeOption.GEODESIC, 'transmission_utm11_z_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53)),
        (DistanceTypeOption.GEODESIC, 'transmission_utm11_zm_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53)),
    ])
    def test_generate_features_projected(self, ntdb_zm_small, mem_gpkg, distance_type, name, expected):
        """
        Test generate_features using projected source
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        placement = 33
        include = False
        query = QueryGeneratePointsAlongLinesPercentage(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type)
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            points = query.generate_features(features)
            assert len(points) == (int((100 / placement)) + (2 * int(include))) * count
            points, attrs = zip(*points)
            fids, seqs, alongs = zip(*attrs)
            assert all(isinstance(p, Point) for p in points)
            assert set(fids) == {1, 2, 3, 4}
            assert all(p.has_z == source.has_z for p in points)
            if source.has_z:
                assert isfinite([p.z for p in points]).all()
            assert all(p.has_m == source.has_m for p in points)
            if source.has_m:
                assert isfinite([p.m for p in points]).all()
            assert seqs == (1, 2, 3, 1, 2, 3, 1, 2, 3, 1, 2, 3)
            assert approx(alongs, abs=0.1) == expected
            assert all(p.x > 1000 for p in points)
            assert all(p.y > 1000 for p in points)
    # End test_generate_features_projected method

    @mark.parametrize('name, expected', [
        ('transmission_l', (129.42, 258.84, 388.26, 389.66, 779.33, 1169.00, 62.06, 124.12, 186.18, 2104.18, 4208.37, 6312.56)),
        ('transmission_m_l', (129.42, 258.84, 388.26, 389.66, 779.33, 1169.00, 62.06, 124.12, 186.18, 2104.18, 4208.37, 6312.56)),
        ('transmission_z_l', (129.42, 258.84, 388.26, 389.66, 779.33, 1169.00, 62.06, 124.12, 186.18, 2104.18, 4208.37, 6312.56)),
        ('transmission_zm_l', (129.42, 258.84, 388.26, 389.66, 779.33, 1169.00, 62.06, 124.12, 186.18, 2104.18, 4208.37, 6312.56)),
        ('transmission_4617_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53)),
        ('transmission_4617_m_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53)),
        ('transmission_4617_z_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53)),
        ('transmission_4617_zm_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    def test_generate_features_geographic(self, ntdb_zm_small, mem_gpkg, name, expected, distance_type):
        """
        Test generate_features using geographic source
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        placement = 33
        include = False
        query = QueryGeneratePointsAlongLinesPercentage(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type)
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            points = query.generate_features(features)
            assert len(points) == (int((100 / placement)) + (2 * int(include))) * count
            points, attrs = zip(*points)
            fids, seqs, alongs = zip(*attrs)
            assert all(isinstance(p, Point) for p in points)
            assert set(fids) == {1, 2, 3, 4}
            assert all(p.has_z == source.has_z for p in points)
            if source.has_z:
                assert isfinite([p.z for p in points]).all()
            assert all(p.has_m == source.has_m for p in points)
            if source.has_m:
                assert isfinite([p.m for p in points]).all()
            assert seqs == (1, 2, 3, 1, 2, 3, 1, 2, 3, 1, 2, 3)
            assert approx(alongs, abs=0.1) == expected
            assert all(p.x < 180 for p in points)
            assert all(p.y < 90 for p in points)
    # End test_generate_features_geographic method

    @mark.parametrize('distance_type, name, expected', [
        (DistanceTypeOption.PLANAR, 'transmission_10tm_l', (0.0, 129.27, 258.54, 387.82, 391.73, 0.0, 389.22, 778.44, 1167.66, 1179.45, 0.0, 61.99, 123.98, 185.97, 187.85, 0.0, 2102.53, 4205.07, 6307.61, 6371.32)),
        (DistanceTypeOption.GEODESIC, 'transmission_10tm_l', (0.0, 129.42, 258.84, 388.26, 392.19, 0.0, 389.66, 779.33, 1169.00, 1180.81, 0.0, 62.06, 124.12, 186.18, 188.06, 0.0, 2104.18, 4208.37, 6312.56, 6376.32)),
        (DistanceTypeOption.PLANAR, 'transmission_l', (0.0, 129.42, 258.84, 388.26, 392.18, 0.0, 389.66, 779.33, 1169.00, 1180.80, 0.0, 62.05, 124.11, 186.17, 188.05, 0.0, 2104.17, 4208.35, 6312.52, 6376.29)),
        (DistanceTypeOption.GEODESIC, 'transmission_l', (0.0, 129.42, 258.84, 388.26, 392.18, 0.0, 389.66, 779.33, 1169.00, 1180.80, 0.0, 62.05, 124.11, 186.17, 188.05, 0.0, 2104.17, 4208.35, 6312.52, 6376.29)),
    ])
    def test_generate_features_include_ends(self, ntdb_zm_small, mem_gpkg, distance_type, name, expected):
        """
        Test generate points include ends
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        placement = 33
        include = True
        query = QueryGeneratePointsAlongLinesPercentage(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type)
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            points = query.generate_features(features)
            assert len(points) == (int((100 / placement)) + (2 * int(include))) * count
            points, attrs = zip(*points)
            fids, seqs, alongs = zip(*attrs)
            assert all(isinstance(p, Point) for p in points)
            assert set(fids) == {1, 2, 3, 4}
            assert all(p.has_z == source.has_z for p in points)
            if source.has_z:
                assert isfinite([p.z for p in points]).all()
            assert all(p.has_m == source.has_m for p in points)
            if source.has_m:
                assert isfinite([p.m for p in points]).all()
            assert seqs == (1, 2, 3, 4, 5) * count
            assert approx(alongs, abs=0.1) == expected
    # End test_generate_features_include_ends method
# End TestQueryGeneratePointsAlongLinesPercentage class


class TestQueryGenerateTransectsAlongLinesPercentage:
    """
    Test Query Generate Transects Along Lines using Percentage
    """
    @staticmethod
    def _get_query(ntdb_zm_small):
        source = ntdb_zm_small['transmission_l']
        return QueryGenerateTransectsAlongLinesPercentage(
            source, target=None, placement=33, include_ends=False,
            length=Metres(100), where_clause='',
            distance_type=DistanceTypeOption.GEODESIC)
    # End _get_query method

    def test_get_unique_fields(self, ntdb_zm_small):
        """
        Test get unique fields
        """
        query = self._get_query(ntdb_zm_small)
        assert [f.name for f in query._get_unique_fields()] == ['ORIG_FID', 'SEQ_NUM', 'ALONG', 'ORIENTATION']
    # End test_get_unique_fields method

    def test_get_select_fields(self, ntdb_zm_small):
        """
        Test get select fields
        """
        query = self._get_query(ntdb_zm_small)
        assert [f.name for f in query._get_select_fields(query.source)] == ['fid', 'fid']
    # End test_get_select_fields method

    def test_get_target_shape_type(self, ntdb_zm_small):
        """
        Test get target shape type
        """
        query = self._get_query(ntdb_zm_small)
        assert query._get_target_shape_type() == ShapeType.linestring
    # End test_get_target_shape_type method

    def test_field_names_and_count(self, ntdb_zm_small):
        """
        Test field names and count
        """
        query = self._get_query(ntdb_zm_small)
        count, insert, select = query._field_names_and_count(query.source)
        assert count == 5
        assert insert == 'SHAPE, ORIG_FID, SEQ_NUM, ALONG, ORIENTATION'
        assert select == 'SHAPE "[WKBLineString]", fid, fid'
    # End test_field_names_and_count method

    @mark.parametrize('name, distance_type, expected', [
        ('transmission_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', DistanceTypeOption.PLANAR, DistanceTypeOption.PLANAR),
    ])
    def test_distance_type(self, ntdb_zm_small, name, distance_type, expected):
        """
        Test distance type
        """
        source = ntdb_zm_small[name]
        query = QueryGenerateTransectsAlongLinesPercentage(
            source, target=None, placement=0.5, include_ends=False,
            length=Metres(100), where_clause='', distance_type=distance_type)
        assert query.distance_type == expected
    # End test_distance_type method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (6.6, 13.2, 19.8)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (6.6, 13.2, 19.8)),
        (ShapeType.multi_linestring, MultiLineString(
            [LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (6.6, 13.2, 19.8)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (6.6, 13.2, 19.8)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (6.6, 13.2, 19.8)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]), (13.2, 26.4, 39.6)),
    ])
    def test_get_values(self, ntdb_zm_small, shape_type, geom, expected):
        """
        Test get values
        """
        query = self._get_query(ntdb_zm_small)
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=None)
        assert approx(result, abs=0.1) == expected
    # End test_get_values method

    @mark.parametrize('placement, expected', [
        (10, 0),
        (nan, 1),
        (0, 1),
        (-10, 1),
        (100, 1),
        (110, 1),
    ])
    def test_get_values_counter(self, placement, expected):
        """
        Test get values, checking counter is incremented
        """
        query = QueryGenerateTransectsAlongLinesPercentage(
            None, target=None, placement=placement,
            include_ends=False, where_clause='', length=Metres(100),
            distance_type=DistanceTypeOption.GEODESIC)
        query._get_values([], total_length=123, crs=WGS84, distance=None)
        assert query._counter == expected
    # End test_get_values_counter method

    def test_show_warning(self, ntdb_zm_small):
        """
        Test show warning
        """
        query = self._get_query(ntdb_zm_small)
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            query.show_warning()
            assert len(ws) == 0
        query._counter = 1
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            query.show_warning()
            assert len(ws) == 1
            w, = ws
            assert issubclass(w.category, DistanceCalculationWarning)
    # End test_show_warning method

    def test_insert(self, ntdb_zm_small, mem_gpkg,):
        """
        Test insert
        """
        source = ntdb_zm_small['transmission_l']
        target = FeatureClass(mem_gpkg, 'output_fc')
        query = QueryGenerateTransectsAlongLinesPercentage(
            source, target=target, placement=33, include_ends=False,
            length=Metres(100), where_clause='',
            distance_type=DistanceTypeOption.GEODESIC)
        assert 'INTO output_fc(SHAPE, ORIG_FID, SEQ_NUM, ALONG, ORIENTATION)' in query.insert
    # End test_insert method

    @mark.parametrize('distance_type, name, expected_alongs, expected_angles', [
        (DistanceTypeOption.PLANAR, 'transmission_10tm_l',
         (129.27, 258.55, 387.82, 389.22, 778.44, 1167.66, 61.99, 123.99, 185.98, 2102.54, 4205.08, 6307.61),
         (-90.5, -90.5, -90.5, -88.6, -88.6, -92.8, -89.5, -89.5, -89.5, -30.0, -23.9, -39.5)),
        (DistanceTypeOption.PLANAR, 'transmission_6654_zm_l',
         (129.38, 258.75, 388.13, 389.54, 779.08, 1168.62, 62.04, 124.09, 186.13, 2104.27, 4208.54, 6312.81),
         (-88.9, -88.9, -88.9, -87.1, -87.1, -91.3, -88.0, -88.0, -88.0, -28.5, -22.4, -37.9)),
        (DistanceTypeOption.GEODESIC, 'transmission_10tm_l',
         (129.42, 258.84, 388.26, 389.66, 779.33, 1169.00, 62.06, 124.12, 186.18, 2104.18, 4208.37, 6312.56),
         (-94.3, -94.3, -94.3, -92.5, -92.5, -96.7, -93.4, -93.4, -93.4, -33.9, -27.8, -43.4)),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_zm_l',
         (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53),
         (-94.3, -94.3, -94.3, -92.5, -92.5, -96.7, -93.4, -93.4, -93.4, -33.9, -27.8, -43.4)),
    ])
    def test_generate_lines_projected(self, ntdb_zm_small, mem_gpkg, distance_type,
                                      name, expected_alongs, expected_angles):
        """
        Test generate_features using projected source
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        placement = 33
        include = False
        query = QueryGenerateTransectsAlongLinesPercentage(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            assert len(lines) == (int((100 / placement)) + (2 * int(include))) * count
            lines, attrs = zip(*lines)
            fids, seqs, alongs, angles = zip(*attrs)
            assert all(isinstance(line, LineString) for line in lines)
            assert set(fids) == {1, 2, 3, 4}
            assert all(p.has_z == source.has_z for p in lines)
            assert all(p.has_m == source.has_m for p in lines)
            assert approx(length(lines), abs=1) == [100] * len(lines)
            assert seqs == (1, 2, 3, 1, 2, 3, 1, 2, 3, 1, 2, 3)
            assert approx(alongs, abs=0.1) == expected_alongs
            assert approx(angles, abs=0.1) == expected_angles
    # End test_generate_lines_projected method

    @mark.parametrize('name, expected_alongs, expected_angles', [
        ('transmission_l', (129.42, 258.84, 388.26, 389.66, 779.33, 1169.00, 62.06, 124.12, 186.18, 2104.18, 4208.37, 6312.56), 
         (-94.3, -94.3, -94.3, -92.5, -92.5, -96.7, -93.4, -93.4, -93.4, -33.9, -27.8, -43.4)),
        ('transmission_zm_l', (129.42, 258.84, 388.26, 389.66, 779.33, 1169.00, 62.06, 124.12, 186.18, 2104.18, 4208.37, 6312.56), 
         (-94.3, -94.3, -94.3, -92.5, -92.5, -96.7, -93.4, -93.4, -93.4, -33.9, -27.8, -43.4)),
        ('transmission_4617_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53), 
         (-94.3, -94.3, -94.3, -92.5, -92.5, -96.7, -93.4, -93.4, -93.4, -33.9, -27.8, -43.4)),
        ('transmission_4617_zm_l', (129.42, 258.84, 388.26, 389.67, 779.33, 1169.0, 62.06, 124.12, 186.18, 2104.18, 4208.35, 6312.53), 
         (-94.3, -94.3, -94.3, -92.5, -92.5, -96.7, -93.4, -93.4, -93.4, -33.9, -27.8, -43.4)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    def test_generate_lines_geographic(self, ntdb_zm_small, mem_gpkg, name, expected_alongs, expected_angles, distance_type):
        """
        Test generate_features using geographic source
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        placement = 33
        include = False
        query = QueryGenerateTransectsAlongLinesPercentage(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            assert len(lines) == (int((100 / placement)) + (2 * int(include))) * count
            lines, attrs = zip(*lines)
            fids, seqs, alongs, angles = zip(*attrs)
            assert all(isinstance(p, LineString) for p in lines)
            assert set(fids) == {1, 2, 3, 4}
            assert all(p.has_z == source.has_z for p in lines)
            assert all(p.has_m == source.has_m for p in lines)
            assert all(m > 0.001 for m in length(lines))
            assert seqs == (1, 2, 3, 1, 2, 3, 1, 2, 3, 1, 2, 3)
            assert approx(alongs, abs=0.1) == expected_alongs
            assert approx(angles, abs=0.1) == expected_angles
    # End test_generate_lines_geographic method

    @mark.parametrize('distance_type, name, expected', [
        (DistanceTypeOption.PLANAR, 'transmission_10tm_l', (0.0, 129.27, 258.54, 387.82, 391.73, 0.0, 389.22, 778.44, 1167.66, 1179.45, 0.0, 61.99, 123.98, 185.97, 187.85, 0.0, 2102.53, 4205.07, 6307.61, 6371.32)),
        (DistanceTypeOption.GEODESIC, 'transmission_10tm_l', (0.0, 129.42, 258.84, 388.26, 392.19, 0.0, 389.66, 779.33, 1169.00, 1180.81, 0.0, 62.06, 124.12, 186.18, 188.06, 0.0, 2104.18, 4208.37, 6312.56, 6376.32)),
        (DistanceTypeOption.PLANAR, 'transmission_l', (0.0, 129.42, 258.84, 388.26, 392.18, 0.0, 389.66, 779.33, 1169.00, 1180.80, 0.0, 62.05, 124.11, 186.17, 188.05, 0.0, 2104.17, 4208.35, 6312.52, 6376.29)),
        (DistanceTypeOption.GEODESIC, 'transmission_l', (0.0, 129.42, 258.84, 388.26, 392.18, 0.0, 389.66, 779.33, 1169.00, 1180.80, 0.0, 62.05, 124.11, 186.17, 188.05, 0.0, 2104.17, 4208.35, 6312.52, 6376.29)),
    ])
    def test_generate_features_include_ends(self, ntdb_zm_small, mem_gpkg, distance_type, name, expected):
        """
        Test generate features include ends
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        placement = 33
        include = True
        query = QueryGenerateTransectsAlongLinesPercentage(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            assert len(lines) == (int((100 / placement)) + (2 * int(include))) * count
            lines, attrs = zip(*lines)
            fids, seqs, alongs, angles = zip(*attrs)
            assert all(isinstance(p, LineString) for p in lines)
            assert set(fids) == {1, 2, 3, 4}
            assert all(p.has_z == source.has_z for p in lines)
            assert all(p.has_m == source.has_m for p in lines)
            assert seqs == (1, 2, 3, 4, 5) * count
            assert approx(alongs, abs=0.1) == expected
    # End test_generate_features_include_ends method
# End TestQueryGenerateTransectsAlongLinesPercentage class


class TestQueryGenerateRectanglesAlongLinesPercentage:
    """
    Test Query Generate Rectangles Along Lines using Percentage
    """
    @staticmethod
    def _get_query(ntdb_zm_small):
        source = ntdb_zm_small['transmission_l']
        return QueryGenerateRectanglesAlongLinesPercentage(
            source, target=None, placement=33, include_ends=False,
            length=Metres(100), width=Feet(100), where_clause='',
            distance_type=DistanceTypeOption.GEODESIC)
    # End _get_query method

    def test_get_unique_fields(self, ntdb_zm_small):
        """
        Test get unique fields
        """
        query = self._get_query(ntdb_zm_small)
        assert [f.name for f in query._get_unique_fields()] == [
            'ORIG_FID', 'SEQ_NUM', 'BEGIN_ALONG', 'END_ALONG', 'ORIENTATION',
            'PREV_NUM', 'NEXT_NUM']
    # End test_get_unique_fields method

    def test_get_select_fields(self, ntdb_zm_small):
        """
        Test get select fields
        """
        query = self._get_query(ntdb_zm_small)
        assert [f.name for f in query._get_select_fields(query.source)] == ['fid', 'fid']
    # End test_get_select_fields method

    def test_get_target_shape_type(self, ntdb_zm_small):
        """
        Test get target shape type
        """
        query = self._get_query(ntdb_zm_small)
        assert query._get_target_shape_type() == ShapeType.polygon
    # End test_get_target_shape_type method

    def test_field_names_and_count(self, ntdb_zm_small):
        """
        Test field names and count
        """
        query = self._get_query(ntdb_zm_small)
        count, insert, select = query._field_names_and_count(query.source)
        assert count == 8
        assert insert == 'SHAPE, ORIG_FID, SEQ_NUM, BEGIN_ALONG, END_ALONG, ORIENTATION, PREV_NUM, NEXT_NUM'
        assert select == 'SHAPE "[WKBLineString]", fid, fid'
    # End test_field_names_and_count method

    @mark.parametrize('name, distance_type, expected', [
        ('transmission_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', DistanceTypeOption.PLANAR, DistanceTypeOption.PLANAR),
    ])
    def test_distance_type(self, ntdb_zm_small, name, distance_type, expected):
        """
        Test distance type
        """
        source = ntdb_zm_small[name]
        query = QueryGenerateRectanglesAlongLinesPercentage(
            source, target=None, placement=0.5, include_ends=False,
            length=Metres(100), width=Feet(100), where_clause='',
            distance_type=distance_type)
        assert query.distance_type == expected
    # End test_distance_type method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (6.6, 13.2, 19.8)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (6.6, 13.2, 19.8)),
        (ShapeType.multi_linestring, MultiLineString(
            [LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (6.6, 13.2, 19.8)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (6.6, 13.2, 19.8)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (6.6, 13.2, 19.8)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]), (13.2, 26.4, 39.6)),
    ])
    def test_get_values(self, ntdb_zm_small, shape_type, geom, expected):
        """
        Test get values
        """
        query = self._get_query(ntdb_zm_small)
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=None)
        assert approx(result, abs=0.1) == expected
    # End test_get_values method

    @mark.parametrize('placement, expected', [
        (10, 0),
        (nan, 1),
        (0, 1),
        (-10, 1),
        (100, 1),
        (110, 1),
    ])
    def test_get_values_counter(self, placement, expected):
        """
        Test get values, checking counter is incremented
        """
        query = QueryGenerateRectanglesAlongLinesPercentage(
            None, target=None, placement=placement,
            include_ends=False, where_clause='', length=Metres(100),
            width=Feet(100),
            distance_type=DistanceTypeOption.GEODESIC)
        query._get_values([], total_length=123, crs=WGS84, distance=None)
        assert query._counter == expected
    # End test_get_values_counter method

    def test_show_warning(self, ntdb_zm_small):
        """
        Test show warning
        """
        query = self._get_query(ntdb_zm_small)
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            query.show_warning()
            assert len(ws) == 0
        query._counter = 1
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            query.show_warning()
            assert len(ws) == 1
            w, = ws
            assert issubclass(w.category, DistanceCalculationWarning)
    # End test_show_warning method

    def test_insert(self, ntdb_zm_small, mem_gpkg,):
        """
        Test insert
        """
        source = ntdb_zm_small['transmission_l']
        target = FeatureClass(mem_gpkg, 'output_fc')
        query = QueryGenerateRectanglesAlongLinesPercentage(
            source, target=target, placement=33, include_ends=False,
            length=Metres(100), width=Feet(100), where_clause='',
            distance_type=DistanceTypeOption.GEODESIC)
        assert 'INTO output_fc(SHAPE, ORIG_FID, SEQ_NUM, BEGIN_ALONG, END_ALONG, ORIENTATION, PREV_NUM, NEXT_NUM)' in query.insert
    # End test_insert method

    @mark.parametrize('distance_type, name, expected_alongs, expected_angles', [
        (DistanceTypeOption.PLANAR, 'transmission_10tm_l',
         (129.27, 258.55, 389.22, 778.44, 61.99, 2102.54, 4205.08),
         (-90.5, -90.5, -88.6, -88.6, -89.5, -30.0, -23.9)),
        (DistanceTypeOption.PLANAR, 'transmission_6654_zm_l',
         (129.38, 258.75, 389.54, 779.08, 62.04, 2104.27, 4208.54),
         (-88.9, -88.9, -87.1, -87.1, -88.0, -28.5, -22.4)),
        (DistanceTypeOption.GEODESIC, 'transmission_10tm_l',
         (129.42, 258.84, 389.66, 779.33, 62.06, 2104.18, 4208.37),
         (-94.3, -94.3, -92.5, -92.5, -93.4, -33.9, -27.8)),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_zm_l',
         (129.42, 258.84, 389.67, 779.33, 62.06, 2104.18, 4208.35),
         (-94.3, -94.3, -92.5, -92.5, -93.4, -33.9, -27.8)),
    ])
    def test_generate_rects_projected(self, ntdb_zm_small, mem_gpkg, distance_type,
                                      name, expected_alongs, expected_angles):
        """
        Test generate_features using projected source
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        placement = 33
        include = False
        query = QueryGenerateRectanglesAlongLinesPercentage(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100), width=Feet(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            rects = query.generate_features(features)
            assert len(rects) == len(expected_alongs)
            rects, attrs = zip(*rects)
            fids, seqs, begins, ends, angles, previous, next_ = zip(*attrs)
            assert all(isinstance(rect, Polygon) for rect in rects)
            assert set(fids) == {1, 2, 3, 4}
            assert all(p.has_z == source.has_z for p in rects)
            assert all(p.has_m == source.has_m for p in rects)
            assert approx(length(rects), abs=1) == [260] * len(rects)
            assert seqs == (1, 2, 1, 2, 1, 1, 2)
            assert approx(begins, abs=0.1) == expected_alongs
            assert approx(ends, abs=0.1) == [a + 100 for a in expected_alongs]
            assert approx(angles, abs=0.1) == expected_angles
            assert previous == (None, 1, None, 1, None, None, 1)
            assert next_ == (2, None, 2, None, None, 2, None)
    # End test_generate_rects_projected method

    @mark.parametrize('name, expected_alongs, expected_angles', [
        ('transmission_l', (129.42, 258.84, 389.66, 779.33, 62.06, 2104.18, 4208.37),
         (-94.3, -94.3, -92.5, -92.5, -93.4, -33.9, -27.8)),
        ('transmission_zm_l', (129.42, 258.84, 389.66, 779.33, 62.06, 2104.18, 4208.37),
         (-94.3, -94.3, -92.5, -92.5, -93.4, -33.9, -27.8)),
        ('transmission_4617_l', (129.42, 258.84, 389.67, 779.33, 62.06, 2104.18, 4208.35),
         (-94.3, -94.3, -92.5, -92.5, -93.4, -33.9, -27.8)),
        ('transmission_4617_zm_l', (129.42, 258.84, 389.67, 779.33, 62.06, 2104.18, 4208.35),
         (-94.3, -94.3, -92.5, -92.5, -93.4, -33.9, -27.8)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    def test_generate_rects_geographic(self, ntdb_zm_small, mem_gpkg, name,
                                       expected_alongs, expected_angles, distance_type):
        """
        Test generate_features using geographic source
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        placement = 33
        include = False
        query = QueryGenerateRectanglesAlongLinesPercentage(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100), width=Feet(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            rects = query.generate_features(features)
            assert len(rects) == len(expected_alongs)
            rects, attrs = zip(*rects)
            fids, seqs, begins, ends, angles, previous, next_ = zip(*attrs)
            assert all(isinstance(p, Polygon) for p in rects)
            assert set(fids) == {1, 2, 3, 4}
            assert all(p.has_z == source.has_z for p in rects)
            assert all(p.has_m == source.has_m for p in rects)
            assert all(m > 0.001 for m in length(rects))
            assert seqs == (1, 2, 1, 2, 1, 1, 2)
            assert approx(begins, abs=0.1) == expected_alongs
            assert approx(ends, abs=0.1) == [a + 100 for a in expected_alongs]
            assert approx(angles, abs=0.1) == expected_angles
            assert previous == (None, 1, None, 1, None, None, 1)
            assert next_ == (2, None, 2, None, None, 2, None)
    # End test_generate_rects_geographic method

    @mark.parametrize('distance_type, name, expected', [
        (DistanceTypeOption.PLANAR, 'transmission_10tm_l', (0.0, 129.27, 258.54, 387.82, 0.0, 389.22, 778.44, 1167.66, 0.0, 61.99, 123.98, 185.97, 0.0, 2102.53, 4205.07, 6307.61)),
        (DistanceTypeOption.GEODESIC, 'transmission_10tm_l', (0.0, 129.42, 258.84, 388.26, 0.0, 389.66, 779.33, 1169.00, 0.0, 62.06, 124.12, 186.18, 0.0, 2104.18, 4208.37, 6312.56)),
        (DistanceTypeOption.PLANAR, 'transmission_l', (0.0, 129.42, 258.84, 388.26, 0.0, 389.66, 779.33, 1169.00, 0.0, 62.05, 124.11, 186.17, 0.0, 2104.17, 4208.35, 6312.52)),
        (DistanceTypeOption.GEODESIC, 'transmission_l', (0.0, 129.42, 258.84, 388.26, 0.0, 389.66, 779.33, 1169.00, 0.0, 62.05, 124.11, 186.17, 0.0, 2104.17, 4208.35, 6312.52)),
    ])
    def test_generate_features_include_ends(self, ntdb_zm_small, mem_gpkg, distance_type, name, expected):
        """
        Test generate features include ends
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        placement = 33
        include = True
        query = QueryGenerateRectanglesAlongLinesPercentage(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100), width=Feet(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            rects = query.generate_features(features)
            assert len(rects) == len(expected)
            rects, attrs = zip(*rects)
            fids, seqs, begins, ends, angles, previous, next_ = zip(*attrs)
            assert all(isinstance(p, Polygon) for p in rects)
            assert set(fids) == {1, 2, 3, 4}
            assert all(p.has_z == source.has_z for p in rects)
            assert all(p.has_m == source.has_m for p in rects)
            assert seqs == (1, 2, 3, 4) * count
            assert approx(begins, abs=0.1) == expected
            assert previous == (None, 1, 2, 3, None, 1, 2, 3, None, 1, 2, 3, None, 1, 2, 3)
            assert next_ == (2, 3, 4, None, 2, 3, 4, None, 2, 3, 4, None, 2, 3, 4, None)
    # End test_generate_features_include_ends method
# End TestQueryGenerateRectanglesAlongLinesPercentage class


class TestQueryGeneratePointsAlongLinesDistance:
    """
    Test Query Generate Points Along Lines using Distance
    """
    @mark.parametrize('name, unit, distance_type, expected', [
        ('transmission_l', Metres(200), DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', Metres(200), DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', Metres(200), DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', Metres(200), DistanceTypeOption.PLANAR, DistanceTypeOption.PLANAR),
        ('transmission_l', DecimalDegrees(0.1), DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', DecimalDegrees(0.1), DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', DecimalDegrees(0.1), DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', DecimalDegrees(0.1), DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
    ])
    def test_distance_type(self, ntdb_zm_small, name, unit, distance_type, expected):
        """
        Test distance type
        """
        source = ntdb_zm_small[name]
        query = QueryGeneratePointsAlongLinesDistance(
            source, target=None, placement=unit, include_ends=False,
            where_clause='', distance_type=distance_type)
        assert query.distance_type == expected
    # End test_distance_type method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (5, 10, 15)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (5, 10, 15)),
        (ShapeType.multi_linestring, MultiLineString([LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (5, 10, 15)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5, 10, 15)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5, 10, 15)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]), (5, 10, 15, 20, 25, 30, 35)),        
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    def test_get_values_linear_unit(self, ntdb_zm_small, shape_type, distance_type, geom, expected):
        """
        Test get values using linear unit
        """
        unit = Metres(5)
        source = ntdb_zm_small['transmission_10tm_l']
        query = QueryGeneratePointsAlongLinesDistance(
            source, target=None, placement=unit, include_ends=False,
            where_clause='', distance_type=distance_type)
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=None)
        assert approx(result, abs=0.1) == expected
    # End test_get_values_linear_unit method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (5.54, 11.09, 16.64)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (5.54, 11.09, 16.64)),
        (ShapeType.multi_linestring, MultiLineString([LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (5.54, 11.09, 16.64)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5.54, 11.09, 16.64)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5.54, 11.09, 16.64)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]),
         (5.54, 11.09, 16.64, 22.18, 27.73, 33.28, 38.83)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    def test_get_values_dd(self, ntdb_zm_small, shape_type, distance_type, geom, expected):
        """
        Test get values using decimal degrees
        """
        unit = DecimalDegrees(0.00005)
        source = ntdb_zm_small['transmission_10tm_l']
        query = QueryGeneratePointsAlongLinesDistance(
            source, target=None, placement=unit, include_ends=False,
            where_clause='', distance_type=distance_type)
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=None)
        assert approx(result, abs=0.1) == expected
    # End test_get_values_dd method

    @mark.parametrize('placement, expected', [
        (Metres(10), 0),
        (Metres(nan), 1),
        (Metres(0), 1),
        (Metres(-10), 1),
        (Metres(150), 1),
    ])
    def test_get_values_counter(self, ntdb_zm_small, placement, expected):
        """
        Test get values, checking counter is incremented
        """
        source = ntdb_zm_small['transmission_10tm_l']
        query = QueryGeneratePointsAlongLinesDistance(
            source, target=None, placement=placement,
            include_ends=False, where_clause='',
            distance_type=DistanceTypeOption.GEODESIC)
        query._get_values([], total_length=123, crs=WGS84, distance=None)
        assert query._counter == expected
    # End test_get_values_counter method

    def test_show_warning(self, ntdb_zm_small):
        """
        Test show warning
        """
        source = ntdb_zm_small['transmission_10tm_l']
        query = QueryGeneratePointsAlongLinesDistance(
            source, target=None, placement=Metres(10),
            include_ends=False, where_clause='',
            distance_type=DistanceTypeOption.GEODESIC)
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            query.show_warning()
            assert len(ws) == 0
        query._counter = 1
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            query.show_warning()
            assert len(ws) == 1
            w, = ws
            assert issubclass(w.category, DistanceCalculationWarning)
    # End test_show_warning method

    @mark.parametrize('distance_type, placement, name', [
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_10tm_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_10tm_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_10tm_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_10tm_zm_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_6654_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_6654_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_6654_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_6654_zm_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_utm11_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_utm11_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_utm11_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_utm11_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_10tm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_10tm_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_10tm_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_10tm_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_6654_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_6654_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_6654_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_6654_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_utm11_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_utm11_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_utm11_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_utm11_zm_l'),
    ])
    def test_generate_features_projected_linear(self, ntdb_zm_small, mem_gpkg, distance_type, placement, name):
        """
        Test generate_features using projected source with linear unit
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGeneratePointsAlongLinesDistance(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type)
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            points = query.generate_features(features)
            points, attrs = zip(*points)
            fids, seqs, alongs = zip(*attrs)
            assert all(isinstance(p, Point) for p in points)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in points)
            if source.has_z:
                assert isfinite([p.z for p in points]).all()
            assert all(p.has_m == source.has_m for p in points)
            if source.has_m:
                assert isfinite([p.m for p in points]).all()
            expected_seqs = (
                1, 1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14,
                15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31)
            assert seqs == expected_seqs
            assert approx(alongs, abs=0.1) == [placement.metres * i for i in expected_seqs]
            assert all(p.x > 1000 for p in points)
            assert all(p.y > 1000 for p in points)
    # End test_generate_features_projected_linear method

    @mark.parametrize('distance_type, placement, name', [
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_zm_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_4617_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_4617_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_4617_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_4617_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_4617_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_4617_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_4617_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_4617_zm_l'),
    ])
    def test_generate_features_geographic_linear(self, ntdb_zm_small, mem_gpkg, distance_type, placement, name):
        """
        Test generate_features using geographic source with linear unit
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGeneratePointsAlongLinesDistance(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type)
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            points = query.generate_features(features)
            points, attrs = zip(*points)
            fids, seqs, alongs = zip(*attrs)
            assert all(isinstance(p, Point) for p in points)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in points)
            if source.has_z:
                assert isfinite([p.z for p in points]).all()
            assert all(p.has_m == source.has_m for p in points)
            if source.has_m:
                assert isfinite([p.m for p in points]).all()
            expected_seqs = (
                1, 1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14,
                15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31)
            assert seqs == expected_seqs
            assert approx(alongs, abs=0.1) == [placement.metres * i for i in expected_seqs]
            assert all(p.x < 1000 for p in points)
            assert all(p.y < 1000 for p in points)
    # End test_generate_features_geographic_linear method

    @mark.parametrize('distance_type, placement, name', [
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_10tm_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_10tm_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_10tm_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_10tm_zm_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_6654_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_6654_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_6654_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_6654_zm_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_utm11_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_utm11_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_utm11_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_utm11_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_10tm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_10tm_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_10tm_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_10tm_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_6654_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_6654_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_6654_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_6654_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_utm11_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_utm11_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_utm11_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_utm11_zm_l'),
    ])
    def test_generate_features_projected_dd(self, ntdb_zm_small, mem_gpkg, distance_type, placement, name):
        """
        Test generate_features using projected source with decimal degrees
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGeneratePointsAlongLinesDistance(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type)
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            points = query.generate_features(features)
            points, attrs = zip(*points)
            fids, seqs, alongs = zip(*attrs)
            assert all(isinstance(p, Point) for p in points)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in points)
            if source.has_z:
                assert isfinite([p.z for p in points]).all()
            assert all(p.has_m == source.has_m for p in points)
            if source.has_m:
                assert isfinite([p.m for p in points]).all()
            expected_seqs = (
                1, 1, 2, 3, 4, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
                12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23)
            assert seqs == expected_seqs
            assert approx(alongs, abs=2) == [s * 272 for s in expected_seqs]
            assert all(p.x > 1000 for p in points)
            assert all(p.y > 1000 for p in points)
    # End test_generate_features_projected_dd method

    @mark.parametrize('distance_type, placement, name', [
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_zm_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_4617_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_4617_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_4617_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_4617_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_4617_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_4617_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_4617_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_4617_zm_l'),
    ])
    def test_generate_features_geographic_dd(self, ntdb_zm_small, mem_gpkg, distance_type, placement, name):
        """
        Test generate_features using geographic source with decimal degrees
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGeneratePointsAlongLinesDistance(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type)
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            points = query.generate_features(features)
            points, attrs = zip(*points)
            fids, seqs, alongs = zip(*attrs)
            assert all(isinstance(p, Point) for p in points)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in points)
            if source.has_z:
                assert isfinite([p.z for p in points]).all()
            assert all(p.has_m == source.has_m for p in points)
            if source.has_m:
                assert isfinite([p.m for p in points]).all()
            expected_seqs = (
                1, 1, 2, 3, 4, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
                12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23)
            assert seqs == expected_seqs
            assert approx(alongs, abs=2) == [s * 272 for s in expected_seqs]
            assert all(p.x < 1000 for p in points)
            assert all(p.y < 1000 for p in points)
    # End test_generate_features_geographic_dd method

    @mark.parametrize('distance_type, name, expected', [
        (DistanceTypeOption.PLANAR, 'transmission_10tm_l', (0.0, 391.73, 0.0, 1179.45, 0.0, 187.85, 0.0, 6371.32)),
        (DistanceTypeOption.GEODESIC, 'transmission_10tm_l', (0.0, 392.19, 0.0, 1180.81, 0.0, 188.06, 0.0, 6376.32)),
        (DistanceTypeOption.PLANAR, 'transmission_l', (0.0, 392.18, 0.0, 1180.80, 0.0, 188.05, 0.0, 6376.29)),
        (DistanceTypeOption.GEODESIC, 'transmission_l', (0.0, 392.18, 0.0, 1180.80, 0.0, 188.05, 0.0, 6376.29)),
    ])
    def test_generate_features_include_ends(self, ntdb_zm_small, mem_gpkg, distance_type, name, expected):
        """
        Test generate points include only ends by using a large
        placement distance
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = True
        query = QueryGeneratePointsAlongLinesDistance(
            source, target=target, placement=Kilometres(10),
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type)
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            points = query.generate_features(features)
            assert len(points) == 2 * count
            points, attrs = zip(*points)
            fids, seqs, alongs = zip(*attrs)
            assert all(isinstance(p, Point) for p in points)
            assert set(fids) == {1, 2, 3, 4}
            assert all(p.has_z == source.has_z for p in points)
            if source.has_z:
                assert isfinite([p.z for p in points]).all()
            assert all(p.has_m == source.has_m for p in points)
            if source.has_m:
                assert isfinite([p.m for p in points]).all()
            assert seqs == (1, 2) * count
            assert approx(alongs, abs=0.1) == expected
    # End test_generate_features_include_ends method
# End TestQueryGeneratePointsAlongLinesDistance class


class TestQueryGenerateTransectsAlongLinesDistance:
    """
    Test Query Generate Transects Along Lines using Distance
    """
    @mark.parametrize('name, unit, distance_type, expected', [
        ('transmission_l', Metres(200), DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', Metres(200), DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', Metres(200), DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', Metres(200), DistanceTypeOption.PLANAR, DistanceTypeOption.PLANAR),
        ('transmission_l', DecimalDegrees(0.1), DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', DecimalDegrees(0.1), DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', DecimalDegrees(0.1), DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', DecimalDegrees(0.1), DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
    ])
    def test_distance_type(self, ntdb_zm_small, name, unit, distance_type, expected):
        """
        Test distance type
        """
        source = ntdb_zm_small[name]
        query = QueryGenerateTransectsAlongLinesDistance(
            source, target=None, placement=unit, include_ends=False,
            where_clause='', distance_type=distance_type, length=Metres(100))
        assert query.distance_type == expected
    # End test_distance_type method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (5, 10, 15)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (5, 10, 15)),
        (ShapeType.multi_linestring, MultiLineString([LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (5, 10, 15)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5, 10, 15)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5, 10, 15)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]), (5, 10, 15, 20, 25, 30, 35)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    def test_get_values_linear_unit(self, ntdb_zm_small, shape_type, distance_type, geom, expected):
        """
        Test get values using linear unit
        """
        unit = Metres(5)
        source = ntdb_zm_small['transmission_10tm_l']
        query = QueryGenerateTransectsAlongLinesDistance(
            source, target=None, placement=unit, include_ends=False,
            where_clause='', distance_type=distance_type, length=Metres(100))
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=None)
        assert approx(result, abs=0.1) == expected
    # End test_get_values_linear_unit method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (5.54, 11.09, 16.64)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (5.54, 11.09, 16.64)),
        (ShapeType.multi_linestring, MultiLineString([LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (5.54, 11.09, 16.64)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5.54, 11.09, 16.64)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5.54, 11.09, 16.64)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]),
         (5.54, 11.09, 16.64, 22.18, 27.73, 33.28, 38.83)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    def test_get_values_dd(self, ntdb_zm_small, shape_type, distance_type, geom, expected):
        """
        Test get values using decimal degrees
        """
        unit = DecimalDegrees(0.00005)
        source = ntdb_zm_small['transmission_10tm_l']
        query = QueryGenerateTransectsAlongLinesDistance(
            source, target=None, placement=unit, include_ends=False,
            where_clause='', distance_type=distance_type, length=Metres(100))
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=None)
        assert approx(result, abs=0.1) == expected
    # End test_get_values_dd method

    @mark.parametrize('placement, expected', [
        (Metres(10), 0),
        (Metres(nan), 1),
        (Metres(0), 1),
        (Metres(-10), 1),
        (Metres(150), 1),
    ])
    def test_get_values_counter(self, ntdb_zm_small, placement, expected):
        """
        Test get values, checking counter is incremented
        """
        source = ntdb_zm_small['transmission_10tm_l']
        query = QueryGenerateTransectsAlongLinesDistance(
            source, target=None, placement=placement,
            include_ends=False, where_clause='',
            distance_type=DistanceTypeOption.GEODESIC, length=Metres(100))
        query._get_values([], total_length=123, crs=WGS84, distance=None)
        assert query._counter == expected
    # End test_get_values_counter method

    def test_show_warning(self, ntdb_zm_small):
        """
        Test show warning
        """
        source = ntdb_zm_small['transmission_10tm_l']
        query = QueryGenerateTransectsAlongLinesDistance(
            source, target=None, placement=Metres(10),
            include_ends=False, where_clause='',
            distance_type=DistanceTypeOption.GEODESIC, length=Metres(100))
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            query.show_warning()
            assert len(ws) == 0
        query._counter = 1
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            query.show_warning()
            assert len(ws) == 1
            w, = ws
            assert issubclass(w.category, DistanceCalculationWarning)
    # End test_show_warning method

    @mark.parametrize('distance_type, placement, name', [
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_10tm_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_10tm_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_10tm_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_10tm_zm_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_6654_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_6654_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_6654_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_6654_zm_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_utm11_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_utm11_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_utm11_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_utm11_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_10tm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_10tm_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_10tm_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_10tm_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_6654_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_6654_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_6654_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_6654_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_utm11_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_utm11_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_utm11_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_utm11_zm_l'),
    ])
    def test_generate_features_projected_linear(self, ntdb_zm_small, mem_gpkg, distance_type, placement, name):
        """
        Test generate_features using projected source with linear unit
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateTransectsAlongLinesDistance(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, alongs, angles = zip(*attrs)
            assert all(isinstance(line, LineString) for line in lines)
            assert set(fids) == {1, 2, 4}
            assert all(line.has_z == source.has_z for line in lines)
            assert all(line.has_m == source.has_m for line in lines)
            expected_seqs = (
                1, 1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14,
                15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31)
            assert seqs == expected_seqs
            assert approx(alongs, abs=0.1) == [placement.metres * i for i in expected_seqs]
    # End test_generate_features_projected_linear method

    @mark.parametrize('distance_type, placement, name', [
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_zm_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_4617_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_4617_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_4617_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_4617_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_4617_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_4617_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_4617_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_4617_zm_l'),
    ])
    def test_generate_features_geographic_linear(self, ntdb_zm_small, mem_gpkg, distance_type, placement, name):
        """
        Test generate_features using geographic source with linear unit
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateTransectsAlongLinesDistance(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, alongs, angles = zip(*attrs)
            assert all(isinstance(line, LineString) for line in lines)
            assert set(fids) == {1, 2, 4}
            assert all(line.has_z == source.has_z for line in lines)
            assert all(line.has_m == source.has_m for line in lines)
            expected_seqs = (
                1, 1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14,
                15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31)
            assert seqs == expected_seqs
            assert approx(alongs, abs=0.1) == [placement.metres * i for i in expected_seqs]
    # End test_generate_features_geographic_linear method

    @mark.parametrize('distance_type, placement, name', [
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_10tm_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_10tm_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_10tm_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_10tm_zm_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_6654_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_6654_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_6654_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_6654_zm_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_utm11_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_utm11_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_utm11_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_utm11_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_10tm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_10tm_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_10tm_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_10tm_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_6654_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_6654_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_6654_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_6654_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_utm11_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_utm11_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_utm11_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_utm11_zm_l'),
    ])
    def test_generate_features_projected_dd(self, ntdb_zm_small, mem_gpkg, distance_type, placement, name):
        """
        Test generate_features using projected source with decimal degrees
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateTransectsAlongLinesDistance(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, alongs, angles = zip(*attrs)
            assert all(isinstance(line, LineString) for line in lines)
            assert set(fids) == {1, 2, 4}
            assert all(line.has_z == source.has_z for line in lines)
            assert all(line.has_m == source.has_m for line in lines)
            expected_seqs = (
                1, 1, 2, 3, 4, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
                12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23)
            assert seqs == expected_seqs
            assert approx(alongs, abs=2) == [s * 272 for s in expected_seqs]
    # End test_generate_features_projected_dd method

    @mark.parametrize('distance_type, placement, name', [
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_zm_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_4617_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_4617_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_4617_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_4617_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_4617_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_4617_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_4617_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_4617_zm_l'),
    ])
    def test_generate_features_geographic_dd(self, ntdb_zm_small, mem_gpkg, distance_type, placement, name):
        """
        Test generate_features using geographic source with decimal degrees
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateTransectsAlongLinesDistance(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, alongs, angles = zip(*attrs)
            assert all(isinstance(line, LineString) for line in lines)
            assert set(fids) == {1, 2, 4}
            assert all(line.has_z == source.has_z for line in lines)
            assert all(line.has_m == source.has_m for line in lines)
            expected_seqs = (
                1, 1, 2, 3, 4, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
                12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23)
            assert seqs == expected_seqs
            assert approx(alongs, abs=2) == [s * 272 for s in expected_seqs]
    # End test_generate_features_geographic_dd method

    @mark.parametrize('distance_type, name, expected', [
        (DistanceTypeOption.PLANAR, 'transmission_10tm_l', (0.0, 391.73, 0.0, 1179.45, 0.0, 187.85, 0.0, 6371.32)),
        (DistanceTypeOption.GEODESIC, 'transmission_10tm_l', (0.0, 392.19, 0.0, 1180.81, 0.0, 188.06, 0.0, 6376.32)),
        (DistanceTypeOption.PLANAR, 'transmission_l', (0.0, 392.18, 0.0, 1180.80, 0.0, 188.05, 0.0, 6376.29)),
        (DistanceTypeOption.GEODESIC, 'transmission_l', (0.0, 392.18, 0.0, 1180.80, 0.0, 188.05, 0.0, 6376.29)),
    ])
    def test_generate_features_include_ends(self, ntdb_zm_small, mem_gpkg, distance_type, name, expected):
        """
        Test generate lines include only ends by using a large
        placement distance
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = True
        query = QueryGenerateTransectsAlongLinesDistance(
            source, target=target, placement=Kilometres(10),
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            assert len(lines) == 2 * count
            lines, attrs = zip(*lines)
            fids, seqs, alongs, angles = zip(*attrs)
            assert all(isinstance(line, LineString) for line in lines)
            assert set(fids) == {1, 2, 3, 4}
            assert all(line.has_z == source.has_z for line in lines)
            assert all(line.has_m == source.has_m for line in lines)
            assert seqs == (1, 2) * count
            assert approx(alongs, abs=0.1) == expected
    # End test_generate_features_include_ends method
# End TestQueryGenerateTransectsAlongLinesDistance class


class TestQueryGenerateRectanglesAlongLinesDistance:
    """
    Test Query Generate Rectangles Along Lines using Distance
    """
    @mark.parametrize('name, unit, distance_type, expected', [
        ('transmission_l', Metres(200), DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', Metres(200), DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', Metres(200), DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', Metres(200), DistanceTypeOption.PLANAR, DistanceTypeOption.PLANAR),
        ('transmission_l', DecimalDegrees(0.1), DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', DecimalDegrees(0.1), DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', DecimalDegrees(0.1), DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_utm11_l', DecimalDegrees(0.1), DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
    ])
    def test_distance_type(self, ntdb_zm_small, name, unit, distance_type, expected):
        """
        Test distance type
        """
        source = ntdb_zm_small[name]
        query = QueryGenerateRectanglesAlongLinesDistance(
            source, target=None, placement=unit, include_ends=False,
            where_clause='', distance_type=distance_type, length=Metres(100),
            width=Feet(100))
        assert query.distance_type == expected
    # End test_distance_type method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (5, 10, 15)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (5, 10, 15)),
        (ShapeType.multi_linestring, MultiLineString([LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (5, 10, 15)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5, 10, 15)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5, 10, 15)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]), (5, 10, 15, 20, 25, 30, 35)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    def test_get_values_linear_unit(self, ntdb_zm_small, shape_type, distance_type, geom, expected):
        """
        Test get values using linear unit
        """
        unit = Metres(5)
        source = ntdb_zm_small['transmission_10tm_l']
        query = QueryGenerateRectanglesAlongLinesDistance(
            source, target=None, placement=unit, include_ends=False,
            where_clause='', distance_type=distance_type,
            length=Metres(100), width=Feet(100))
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=None)
        assert approx(result, abs=0.1) == expected
    # End test_get_values_linear_unit method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (5.54, 11.09, 16.64)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (5.54, 11.09, 16.64)),
        (ShapeType.multi_linestring, MultiLineString([LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (5.54, 11.09, 16.64)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5.54, 11.09, 16.64)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5.54, 11.09, 16.64)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]),
         (5.54, 11.09, 16.64, 22.18, 27.73, 33.28, 38.83)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    def test_get_values_dd(self, ntdb_zm_small, shape_type, distance_type, geom, expected):
        """
        Test get values using decimal degrees
        """
        unit = DecimalDegrees(0.00005)
        source = ntdb_zm_small['transmission_10tm_l']
        query = QueryGenerateRectanglesAlongLinesDistance(
            source, target=None, placement=unit, include_ends=False,
            where_clause='', distance_type=distance_type,
            length=Metres(100), width=Feet(100))
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=None)
        assert approx(result, abs=0.1) == expected
    # End test_get_values_dd method

    @mark.parametrize('placement, expected', [
        (Metres(10), 0),
        (Metres(nan), 1),
        (Metres(0), 1),
        (Metres(-10), 1),
        (Metres(150), 1),
    ])
    def test_get_values_counter(self, ntdb_zm_small, placement, expected):
        """
        Test get values, checking counter is incremented
        """
        source = ntdb_zm_small['transmission_10tm_l']
        query = QueryGenerateRectanglesAlongLinesDistance(
            source, target=None, placement=placement,
            include_ends=False, where_clause='',
            distance_type=DistanceTypeOption.GEODESIC,
            length=Metres(100), width=Feet(100))
        query._get_values([], total_length=123, crs=WGS84, distance=None)
        assert query._counter == expected
    # End test_get_values_counter method

    def test_show_warning(self, ntdb_zm_small):
        """
        Test show warning
        """
        source = ntdb_zm_small['transmission_10tm_l']
        query = QueryGenerateRectanglesAlongLinesDistance(
            source, target=None, placement=Metres(10),
            include_ends=False, where_clause='',
            distance_type=DistanceTypeOption.GEODESIC,
            length=Metres(100), width=Feet(100))
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            query.show_warning()
            assert len(ws) == 0
        query._counter = 1
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            query.show_warning()
            assert len(ws) == 1
            w, = ws
            assert issubclass(w.category, DistanceCalculationWarning)
    # End test_show_warning method

    @mark.parametrize('distance_type, placement, name', [
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_10tm_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_10tm_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_10tm_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_10tm_zm_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_6654_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_6654_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_6654_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_6654_zm_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_utm11_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_utm11_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_utm11_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_utm11_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_10tm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_10tm_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_10tm_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_10tm_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_6654_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_6654_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_6654_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_6654_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_utm11_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_utm11_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_utm11_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_utm11_zm_l'),
    ])
    def test_generate_features_projected_linear(self, ntdb_zm_small, mem_gpkg, distance_type, placement, name):
        """
        Test generate_features using projected source with linear unit
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateRectanglesAlongLinesDistance(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100), width=Feet(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, begins, ends, angles, previous, next_ = zip(*attrs)
            assert all(isinstance(line, Polygon) for line in lines)
            assert set(fids) == {1, 2, 4}
            assert all(line.has_z == source.has_z for line in lines)
            assert all(line.has_m == source.has_m for line in lines)
            expected_seqs = (
                1, 1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14,
                15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31)
            assert seqs == expected_seqs
            assert approx(begins, abs=0.1) == [placement.metres * i for i in expected_seqs]
    # End test_generate_features_projected_linear method

    @mark.parametrize('distance_type, placement, name', [
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_zm_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_4617_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_4617_m_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_4617_z_l'),
        (DistanceTypeOption.PLANAR, Feet(200 / 0.3048), 'transmission_4617_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_zm_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_4617_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_4617_m_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_4617_z_l'),
        (DistanceTypeOption.GEODESIC, Feet(200 / 0.3048), 'transmission_4617_zm_l'),
    ])
    def test_generate_features_geographic_linear(self, ntdb_zm_small, mem_gpkg, distance_type, placement, name):
        """
        Test generate_features using geographic source with linear unit
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateRectanglesAlongLinesDistance(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100), width=Feet(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, begins, ends, angles, previous, next_ = zip(*attrs)
            assert all(isinstance(line, Polygon) for line in lines)
            assert set(fids) == {1, 2, 4}
            assert all(line.has_z == source.has_z for line in lines)
            assert all(line.has_m == source.has_m for line in lines)
            expected_seqs = (
                1, 1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14,
                15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31)
            assert seqs == expected_seqs
            assert approx(begins, abs=0.1) == [placement.metres * i for i in expected_seqs]
    # End test_generate_features_geographic_linear method

    @mark.parametrize('distance_type, placement, name', [
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_10tm_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_10tm_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_10tm_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_10tm_zm_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_6654_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_6654_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_6654_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_6654_zm_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_utm11_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_utm11_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_utm11_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_utm11_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_10tm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_10tm_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_10tm_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_10tm_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_6654_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_6654_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_6654_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_6654_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_utm11_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_utm11_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_utm11_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_utm11_zm_l'),
    ])
    def test_generate_features_projected_dd(self, ntdb_zm_small, mem_gpkg, distance_type, placement, name):
        """
        Test generate_features using projected source with decimal degrees
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateRectanglesAlongLinesDistance(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100), width=Feet(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, begins, ends, angles, previous, next_ = zip(*attrs)
            assert all(isinstance(line, Polygon) for line in lines)
            assert set(fids) == {1, 2, 4}
            assert all(line.has_z == source.has_z for line in lines)
            assert all(line.has_m == source.has_m for line in lines)
            expected_seqs = (
                1, 1, 2, 3, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
                12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23)
            assert seqs == expected_seqs
            assert approx(begins, abs=2) == [s * 272 for s in expected_seqs]
    # End test_generate_features_projected_dd method

    @mark.parametrize('distance_type, placement, name', [
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_zm_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_4617_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_4617_m_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_4617_z_l'),
        (DistanceTypeOption.PLANAR, DecimalDegrees(0.003), 'transmission_4617_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_zm_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_4617_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_4617_m_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_4617_z_l'),
        (DistanceTypeOption.GEODESIC, DecimalDegrees(0.003), 'transmission_4617_zm_l'),
    ])
    def test_generate_features_geographic_dd(self, ntdb_zm_small, mem_gpkg, distance_type, placement, name):
        """
        Test generate_features using geographic source with decimal degrees
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateRectanglesAlongLinesDistance(
            source, target=target, placement=placement,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100), width=Feet(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, begins, ends, angles, previous, next_ = zip(*attrs)
            assert all(isinstance(line, Polygon) for line in lines)
            assert set(fids) == {1, 2, 4}
            assert all(line.has_z == source.has_z for line in lines)
            assert all(line.has_m == source.has_m for line in lines)
            expected_seqs = (
                1, 1, 2, 3, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
                12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23)
            assert seqs == expected_seqs
            assert approx(begins, abs=2) == [s * 272 for s in expected_seqs]
    # End test_generate_features_geographic_dd method

    @mark.parametrize('distance_type, name, expected', [
        (DistanceTypeOption.PLANAR, 'transmission_10tm_l', (0.0, 0.0, 0.0, 0.0)),
        (DistanceTypeOption.GEODESIC, 'transmission_10tm_l', (0.0, 0.0, 0.0, 0.0)),
        (DistanceTypeOption.PLANAR, 'transmission_l', (0.0, 0.0, 0.0, 0.0)),
        (DistanceTypeOption.GEODESIC, 'transmission_l', (0.0, 0.0, 0.0, 0.0)),
    ])
    def test_generate_features_include_ends(self, ntdb_zm_small, mem_gpkg, distance_type, name, expected):
        """
        Test generate lines include only ends by using a large
        placement distance
        """
        count = 4
        source = ntdb_zm_small[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = True
        query = QueryGenerateRectanglesAlongLinesDistance(
            source, target=target, placement=Kilometres(10),
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100), width=Feet(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            assert len(lines) == len(expected)
            lines, attrs = zip(*lines)
            fids, seqs, begins, ends, angles, previous, next_ = zip(*attrs)
            assert all(isinstance(line, Polygon) for line in lines)
            assert set(fids) == {1, 2, 3, 4}
            assert all(line.has_z == source.has_z for line in lines)
            assert all(line.has_m == source.has_m for line in lines)
            assert seqs == (1, 1, 1, 1)
            assert approx(begins, abs=0.1) == expected
    # End test_generate_features_include_ends method
# End TestQueryGenerateRectanglesAlongLinesDistance class


class TestQueryGeneratePointsAlongLinesField:
    """
    Test Query Generate Points Along Lines using Field
    """
    @mark.parametrize('name, distance_type, expected', [
        ('transmission_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_lcc_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_lcc_l', DistanceTypeOption.PLANAR, DistanceTypeOption.PLANAR),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_VALUE', data_type=FieldType.real),
        Field('SINGLE_UNIT', data_type=FieldType.text),
    ])
    def test_distance_type_singles(self, along_field, name, distance_type, expected, field):
        """
        Test distance type for single value and single unit
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGeneratePointsAlongLinesField(
            source, target=None, placement=field, include_ends=False,
            where_clause=where_clause, distance_type=distance_type)
        assert query.distance_type == expected
    # End test_distance_type_singles method

    @mark.parametrize('name, distance_type, expected', [
        ('transmission_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_lcc_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_lcc_l', DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_DD', data_type=FieldType.text),
        Field('DISTANCES', data_type=FieldType.text),
    ])
    def test_distance_type_dd_and_distances(self, along_field, name, distance_type, expected, field):
        """
        Test distance type for single dd and distances
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGeneratePointsAlongLinesField(
            source, target=None, placement=field, include_ends=False,
            where_clause=where_clause, distance_type=distance_type)
        assert query.distance_type == expected
    # End test_distance_type_dd_and_distances method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (5, 10, 15)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (5, 10, 15)),
        (ShapeType.multi_linestring, MultiLineString([LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (5, 10, 15)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5, 10, 15)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5, 10, 15)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]), (5, 10, 15, 20, 25, 30, 35)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    @mark.parametrize('distance, field', [
        (5, Field('SINGLE_VALUE', data_type=FieldType.real)),
        ('5 m', Field('SINGLE_UNIT', data_type=FieldType.text)),
    ])
    def test_get_values_linear_unit(self, along_field, shape_type, geom, expected, distance_type, distance, field):
        """
        Test get values using linear unit
        """
        source = along_field['transmission_lcc_l']
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGeneratePointsAlongLinesField(
            source, target=None, placement=field, include_ends=False,
            where_clause=where_clause, distance_type=distance_type)
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=distance)
        assert approx(result, abs=0.1) == expected
    # End test_get_values_linear_unit method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.multi_linestring, MultiLineString([LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]),
         (4.91, 9.82, 14.73, 19.64, 24.55, 29.45, 34.37, 39.28)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    @mark.parametrize('distance, field', [
        ('0.00005 dd', Field('SINGLE_DD', data_type=FieldType.text)),
    ])
    def test_get_values_dd(self, along_field, shape_type, geom, expected, distance_type, distance, field):
        """
        Test get values using decimal degrees
        """
        source = along_field['transmission_lcc_l']
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGeneratePointsAlongLinesField(
            source, target=None, placement=field, include_ends=False,
            where_clause=where_clause, distance_type=distance_type)
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=distance)
        assert approx(result, abs=0.1) == expected
    # End test_get_values_dd method

    @mark.parametrize('field_name, distance, expected', [
        ('SINGLE_VALUE', 10, 0),
        ('SINGLE_UNIT', '10 m', 0),
        ('DISTANCES', '10 m;20 ft', 0),
        ('SINGLE_VALUE', nan, 1),
        ('SINGLE_VALUE', None, 1),
        ('SINGLE_UNIT', None, 1),
        ('SINGLE_UNIT', '', 1),
        ('SINGLE_UNIT', 'nan', 1),
        ('SINGLE_UNIT', ' ', 1),
        ('DISTANCES', ';', 2),
        ('DISTANCES', ' ; ', 2),
        ('DISTANCES', '-10 m;20 ft', 1),
        ('DISTANCES', '0 m;20 ft', 1),
    ])
    def test_get_values_counter(self, along_field, field_name, distance, expected):
        """
        Test get values, checking counter is incremented
        """
        if field_name == 'SINGLE_VALUE':
            data_type = FieldType.real
        else:
            data_type = FieldType.text
        field = Field(field_name, data_type=data_type)
        source = along_field['transmission_lcc_l']
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGeneratePointsAlongLinesField(
            source, target=None, placement=field,
            include_ends=False, where_clause=where_clause,
            distance_type=DistanceTypeOption.GEODESIC)
        query._get_values([], total_length=123, crs=WGS84, distance=distance)
        assert query._counter == expected
    # End test_get_values_counter method

    @mark.parametrize('distance_type, name', [
        (DistanceTypeOption.PLANAR, 'transmission_lcc_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_zm_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_zm_l'),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_VALUE', data_type=FieldType.real),
        Field('SINGLE_UNIT', data_type=FieldType.text),
    ])
    def test_generate_features_projected_linear(self, along_field, mem_gpkg, distance_type, field, name):
        """
        Test generate_features using projected source with linear unit
        """
        count = 4
        source = along_field[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGeneratePointsAlongLinesField(
            source, target=target, placement=field,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type)
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            points = query.generate_features(features)
            points, attrs = zip(*points)
            fids, seqs, alongs = zip(*attrs)
            assert all(isinstance(p, Point) for p in points)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in points)
            if source.has_z:
                assert isfinite([p.z for p in points]).all()
            assert all(p.has_m == source.has_m for p in points)
            if source.has_m:
                assert isfinite([p.m for p in points]).all()
            expected_seqs = (
                1, 1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14,
                15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31)
            assert seqs == expected_seqs
            assert approx(alongs, abs=0.1) == [200 * i for i in expected_seqs]
            assert all(log(abs(p.x)) > 3 for p in points)
            assert all(log(abs(p.y)) > 3 for p in points)
    # End test_generate_features_projected_linear method

    @mark.parametrize('distance_type, name', [
        (DistanceTypeOption.PLANAR, 'transmission_l'),
        (DistanceTypeOption.PLANAR, 'transmission_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_zm_l'),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_UNIT', data_type=FieldType.text),
    ])
    def test_generate_features_geographic_linear(self, along_field, mem_gpkg, distance_type, name, field):
        """
        Test generate_features using geographic source with linear unit
        """
        count = 4
        source = along_field[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGeneratePointsAlongLinesField(
            source, target=target, placement=field,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type)
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            points = query.generate_features(features)
            points, attrs = zip(*points)
            fids, seqs, alongs = zip(*attrs)
            assert all(isinstance(p, Point) for p in points)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in points)
            if source.has_z:
                assert isfinite([p.z for p in points]).all()
            assert all(p.has_m == source.has_m for p in points)
            if source.has_m:
                assert isfinite([p.m for p in points]).all()
            expected_seqs = (
                1, 1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13,
                14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28,
                29, 30, 31)
            assert seqs == expected_seqs
            assert approx(alongs, abs=0.1) == [200 * i for i in expected_seqs]
            assert all(p.x < 1000 for p in points)
            assert all(p.y < 1000 for p in points)
    # End test_generate_features_geographic_linear method

    @mark.parametrize('distance_type, name', [
        (DistanceTypeOption.PLANAR, 'transmission_lcc_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_zm_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_zm_l'),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_DD', data_type=FieldType.text),
    ])
    def test_generate_features_projected_dd(self, along_field, mem_gpkg, distance_type, name, field):
        """
        Test generate_features using projected source with decimal degrees
        """
        count = 4
        source = along_field[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGeneratePointsAlongLinesField(
            source, target=target, placement=field,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type)
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            points = query.generate_features(features)
            points, attrs = zip(*points)
            fids, seqs, alongs = zip(*attrs)
            assert all(isinstance(p, Point) for p in points)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in points)
            if source.has_z:
                assert isfinite([p.z for p in points]).all()
            assert all(p.has_m == source.has_m for p in points)
            if source.has_m:
                assert isfinite([p.m for p in points]).all()
            expected_seqs = (
                1, 1, 2, 3, 4, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
                12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23)
            assert seqs == expected_seqs
            assert approx(alongs, abs=2) == [s * 272 for s in expected_seqs]
            assert all(log(abs(p.x)) > 3 for p in points)
            assert all(log(abs(p.y)) > 3 for p in points)
    # End test_generate_features_projected_dd method

    @mark.parametrize('distance_type, name', [
        (DistanceTypeOption.PLANAR, 'transmission_l'),
        (DistanceTypeOption.PLANAR, 'transmission_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_zm_l'),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_VALUE', data_type=FieldType.real),
        Field('SINGLE_DD', data_type=FieldType.text),
    ])
    def test_generate_features_geographic_dd(self, along_field, mem_gpkg, distance_type, name, field):
        """
        Test generate_features using geographic source with decimal degrees
        """
        count = 4
        source = along_field[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGeneratePointsAlongLinesField(
            source, target=target, placement=field,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type)
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            points = query.generate_features(features)
            points, attrs = zip(*points)
            fids, seqs, alongs = zip(*attrs)
            assert all(isinstance(p, Point) for p in points)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in points)
            if source.has_z:
                assert isfinite([p.z for p in points]).all()
            assert all(p.has_m == source.has_m for p in points)
            if source.has_m:
                assert isfinite([p.m for p in points]).all()
            expected_seqs = (
                1, 1, 2, 3, 4, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
                12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23)
            assert seqs == expected_seqs
            assert approx(alongs, abs=2) == [s * 272 for s in expected_seqs]
            assert all(p.x < 1000 for p in points)
            assert all(p.y < 1000 for p in points)
    # End test_generate_features_geographic_dd method
# End TestQueryGeneratePointsAlongLinesField class


class TestQueryGenerateTransectsAlongLinesField:
    """
    Test Query Generate Transects Along Lines using Field
    """
    @mark.parametrize('name, distance_type, expected', [
        ('transmission_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_lcc_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_lcc_l', DistanceTypeOption.PLANAR, DistanceTypeOption.PLANAR),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_VALUE', data_type=FieldType.real),
        Field('SINGLE_UNIT', data_type=FieldType.text),
    ])
    def test_distance_type_singles(self, along_field, name, distance_type, expected, field):
        """
        Test distance type for single value and single unit
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGenerateTransectsAlongLinesField(
            source, target=None, placement=field, include_ends=False,
            where_clause=where_clause, distance_type=distance_type,
            length=Metres(100))
        assert query.distance_type == expected
    # End test_distance_type_singles method

    @mark.parametrize('name, distance_type, expected', [
        ('transmission_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_lcc_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_lcc_l', DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_DD', data_type=FieldType.text),
        Field('DISTANCES', data_type=FieldType.text),
    ])
    def test_distance_type_dd_and_distances(self, along_field, name, distance_type, expected, field):
        """
        Test distance type for single dd and distances
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGenerateTransectsAlongLinesField(
            source, target=None, placement=field, include_ends=False,
            where_clause=where_clause, distance_type=distance_type, length=Metres(100))
        assert query.distance_type == expected
    # End test_distance_type_dd_and_distances method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (5, 10, 15)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (5, 10, 15)),
        (ShapeType.multi_linestring, MultiLineString([LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (5, 10, 15)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5, 10, 15)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5, 10, 15)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]), (5, 10, 15, 20, 25, 30, 35)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    @mark.parametrize('distance, field', [
        (5, Field('SINGLE_VALUE', data_type=FieldType.real)),
        ('5 m', Field('SINGLE_UNIT', data_type=FieldType.text)),
    ])
    def test_get_values_linear_unit(self, along_field, shape_type, geom, expected, distance_type, distance, field):
        """
        Test get values using linear unit
        """
        source = along_field['transmission_lcc_l']
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGenerateTransectsAlongLinesField(
            source, target=None, placement=field, include_ends=False,
            where_clause=where_clause, distance_type=distance_type, length=Metres(100))
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=distance)
        assert approx(result, abs=0.1) == expected
    # End test_get_values_linear_unit method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.multi_linestring, MultiLineString([LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]),
         (4.91, 9.82, 14.73, 19.64, 24.55, 29.45, 34.37, 39.28)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    @mark.parametrize('distance, field', [
        ('0.00005 dd', Field('SINGLE_DD', data_type=FieldType.text)),
    ])
    def test_get_values_dd(self, along_field, shape_type, geom, expected, distance_type, distance, field):
        """
        Test get values using decimal degrees
        """
        source = along_field['transmission_lcc_l']
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGenerateTransectsAlongLinesField(
            source, target=None, placement=field, include_ends=False,
            where_clause=where_clause, distance_type=distance_type, length=Metres(100))
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=distance)
        assert approx(result, abs=0.1) == expected
    # End test_get_values_dd method

    @mark.parametrize('field_name, distance, expected', [
        ('SINGLE_VALUE', 10, 0),
        ('SINGLE_UNIT', '10 m', 0),
        ('DISTANCES', '10 m;20 ft', 0),
        ('SINGLE_VALUE', nan, 1),
        ('SINGLE_VALUE', None, 1),
        ('SINGLE_UNIT', None, 1),
        ('SINGLE_UNIT', '', 1),
        ('SINGLE_UNIT', 'nan', 1),
        ('SINGLE_UNIT', ' ', 1),
        ('DISTANCES', ';', 2),
        ('DISTANCES', ' ; ', 2),
        ('DISTANCES', '-10 m;20 ft', 1),
        ('DISTANCES', '0 m;20 ft', 1),
    ])
    def test_get_values_counter(self, along_field, field_name, distance, expected):
        """
        Test get values, checking counter is incremented
        """
        if field_name == 'SINGLE_VALUE':
            data_type = FieldType.real
        else:
            data_type = FieldType.text
        field = Field(field_name, data_type=data_type)
        source = along_field['transmission_lcc_l']
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGenerateTransectsAlongLinesField(
            source, target=None, placement=field,
            include_ends=False, where_clause=where_clause,
            distance_type=DistanceTypeOption.GEODESIC, length=Metres(100))
        query._get_values([], total_length=123, crs=WGS84, distance=distance)
        assert query._counter == expected
    # End test_get_values_counter method

    @mark.parametrize('distance_type, name', [
        (DistanceTypeOption.PLANAR, 'transmission_lcc_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_zm_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_zm_l'),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_VALUE', data_type=FieldType.real),
        Field('SINGLE_UNIT', data_type=FieldType.text),
    ])
    def test_generate_features_projected_linear(self, along_field, mem_gpkg, distance_type, field, name):
        """
        Test generate_features using projected source with linear unit
        """
        count = 4
        source = along_field[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateTransectsAlongLinesField(
            source, target=target, placement=field,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, alongs, angles = zip(*attrs)
            assert all(isinstance(p, LineString) for p in lines)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in lines)
            assert all(p.has_m == source.has_m for p in lines)
            expected_seqs = (
                1, 1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14,
                15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31)
            assert seqs == expected_seqs
            assert approx(alongs, abs=0.1) == [200 * i for i in expected_seqs]
    # End test_generate_features_projected_linear method

    @mark.parametrize('distance_type, name', [
        (DistanceTypeOption.PLANAR, 'transmission_l'),
        (DistanceTypeOption.PLANAR, 'transmission_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_zm_l'),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_UNIT', data_type=FieldType.text),
    ])
    def test_generate_features_geographic_linear(self, along_field, mem_gpkg, distance_type, name, field):
        """
        Test generate_features using geographic source with linear unit
        """
        count = 4
        source = along_field[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateTransectsAlongLinesField(
            source, target=target, placement=field,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, alongs, angles = zip(*attrs)
            assert all(isinstance(p, LineString) for p in lines)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in lines)
            assert all(p.has_m == source.has_m for p in lines)
            expected_seqs = (
                1, 1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13,
                14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28,
                29, 30, 31)
            assert seqs == expected_seqs
            assert approx(alongs, abs=0.1) == [200 * i for i in expected_seqs]
    # End test_generate_features_geographic_linear method

    @mark.parametrize('distance_type, name', [
        (DistanceTypeOption.PLANAR, 'transmission_lcc_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_zm_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_zm_l'),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_DD', data_type=FieldType.text),
    ])
    def test_generate_features_projected_dd(self, along_field, mem_gpkg, distance_type, name, field):
        """
        Test generate_features using projected source with decimal degrees
        """
        count = 4
        source = along_field[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateTransectsAlongLinesField(
            source, target=target, placement=field,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, alongs, angles = zip(*attrs)
            assert all(isinstance(p, LineString) for p in lines)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in lines)
            assert all(p.has_m == source.has_m for p in lines)
            expected_seqs = (
                1, 1, 2, 3, 4, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
                12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23)
            assert seqs == expected_seqs
            assert approx(alongs, abs=2) == [s * 272 for s in expected_seqs]
    # End test_generate_features_projected_dd method

    @mark.parametrize('distance_type, name', [
        (DistanceTypeOption.PLANAR, 'transmission_l'),
        (DistanceTypeOption.PLANAR, 'transmission_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_zm_l'),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_VALUE', data_type=FieldType.real),
        Field('SINGLE_DD', data_type=FieldType.text),
    ])
    def test_generate_features_geographic_dd(self, along_field, mem_gpkg, distance_type, name, field):
        """
        Test generate_features using geographic source with decimal degrees
        """
        count = 4
        source = along_field[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateTransectsAlongLinesField(
            source, target=target, placement=field,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, alongs, angles = zip(*attrs)
            assert all(isinstance(p, LineString) for p in lines)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in lines)
            assert all(p.has_m == source.has_m for p in lines)
            expected_seqs = (
                1, 1, 2, 3, 4, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
                12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23)
            assert seqs == expected_seqs
            assert approx(alongs, abs=2) == [s * 272 for s in expected_seqs]
    # End test_generate_features_geographic_dd method
# End TestQueryGenerateTransectsAlongLinesField class


class TestQueryGenerateRectanglesAlongLinesField:
    """
    Test Query Generate Rectangles Along Lines using Field
    """
    @mark.parametrize('name, distance_type, expected', [
        ('transmission_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_lcc_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_lcc_l', DistanceTypeOption.PLANAR, DistanceTypeOption.PLANAR),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_VALUE', data_type=FieldType.real),
        Field('SINGLE_UNIT', data_type=FieldType.text),
    ])
    def test_distance_type_singles(self, along_field, name, distance_type, expected, field):
        """
        Test distance type for single value and single unit
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGenerateRectanglesAlongLinesField(
            source, target=None, placement=field, include_ends=False,
            where_clause=where_clause, distance_type=distance_type,
            length=Metres(100), width=Feet(100))
        assert query.distance_type == expected
    # End test_distance_type_singles method

    @mark.parametrize('name, distance_type, expected', [
        ('transmission_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_l', DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
        ('transmission_lcc_l', DistanceTypeOption.GEODESIC, DistanceTypeOption.GEODESIC),
        ('transmission_lcc_l', DistanceTypeOption.PLANAR, DistanceTypeOption.GEODESIC),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_DD', data_type=FieldType.text),
        Field('DISTANCES', data_type=FieldType.text),
    ])
    def test_distance_type_dd_and_distances(self, along_field, name, distance_type, expected, field):
        """
        Test distance type for single dd and distances
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGenerateRectanglesAlongLinesField(
            source, target=None, placement=field, include_ends=False,
            where_clause=where_clause, distance_type=distance_type,
            length=Metres(100), width=Feet(100))
        assert query.distance_type == expected
    # End test_distance_type_dd_and_distances method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (5, 10, 15)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (5, 10, 15)),
        (ShapeType.multi_linestring, MultiLineString([LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (5, 10, 15)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5, 10, 15)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (5, 10, 15)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]), (5, 10, 15, 20, 25, 30, 35)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    @mark.parametrize('distance, field', [
        (5, Field('SINGLE_VALUE', data_type=FieldType.real)),
        ('5 m', Field('SINGLE_UNIT', data_type=FieldType.text)),
    ])
    def test_get_values_linear_unit(self, along_field, shape_type, geom, expected, distance_type, distance, field):
        """
        Test get values using linear unit
        """
        source = along_field['transmission_lcc_l']
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGenerateRectanglesAlongLinesField(
            source, target=None, placement=field, include_ends=False,
            where_clause=where_clause, distance_type=distance_type,
            length=Metres(100), width=Feet(100))
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=distance)
        assert approx(result, abs=0.1) == expected
    # End test_get_values_linear_unit method

    @mark.parametrize('shape_type, geom, expected', [
        (ShapeType.linestring, LineString([(0, 0), (0, 20)]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.multi_linestring, LineString([(0, 0), (0, 20)]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.multi_linestring, MultiLineString([LineString([(0, 0), (0, 10)]), LineString([(0, 10), (0, 20)])]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.multi_polygon, Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]), (4.91, 9.82, 14.73, 19.64)),
        (ShapeType.multi_polygon, MultiPolygon(
            [Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
             Polygon([(10, 10), (10, 15), (15, 15), (15, 10)])]),
         (4.91, 9.82, 14.73, 19.64, 24.55, 29.45, 34.37, 39.28)),
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC
    ])
    @mark.parametrize('distance, field', [
        ('0.00005 dd', Field('SINGLE_DD', data_type=FieldType.text)),
    ])
    def test_get_values_dd(self, along_field, shape_type, geom, expected, distance_type, distance, field):
        """
        Test get values using decimal degrees
        """
        source = along_field['transmission_lcc_l']
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGenerateRectanglesAlongLinesField(
            source, target=None, placement=field, include_ends=False,
            where_clause=where_clause, distance_type=distance_type,
            length=Metres(100), width=Feet(100))
        lines = get_geoms(GEOMETRY_AS_MULTILINE[shape_type](geom))
        lengths = cumsum(length(lines))
        crs = crs_from_srs(query.spatial_reference_system)
        result = query._get_values(
            lines, total_length=lengths[-1], crs=crs, distance=distance)
        assert approx(result, abs=0.1) == expected
    # End test_get_values_dd method

    @mark.parametrize('field_name, distance, expected', [
        ('SINGLE_VALUE', 10, 0),
        ('SINGLE_UNIT', '10 m', 0),
        ('DISTANCES', '10 m;20 ft', 0),
        ('SINGLE_VALUE', nan, 1),
        ('SINGLE_VALUE', None, 1),
        ('SINGLE_UNIT', None, 1),
        ('SINGLE_UNIT', '', 1),
        ('SINGLE_UNIT', 'nan', 1),
        ('SINGLE_UNIT', ' ', 1),
        ('DISTANCES', ';', 2),
        ('DISTANCES', ' ; ', 2),
        ('DISTANCES', '-10 m;20 ft', 1),
        ('DISTANCES', '0 m;20 ft', 1),
    ])
    def test_get_values_counter(self, along_field, field_name, distance, expected):
        """
        Test get values, checking counter is incremented
        """
        if field_name == 'SINGLE_VALUE':
            data_type = FieldType.real
        else:
            data_type = FieldType.text
        field = Field(field_name, data_type=data_type)
        source = along_field['transmission_lcc_l']
        where_clause = f'{source.primary_key_field.name} <= 4'
        query = QueryGenerateRectanglesAlongLinesField(
            source, target=None, placement=field,
            include_ends=False, where_clause=where_clause,
            distance_type=DistanceTypeOption.GEODESIC,
            length=Metres(100), width=Feet(100))
        query._get_values([], total_length=123, crs=WGS84, distance=distance)
        assert query._counter == expected
    # End test_get_values_counter method

    @mark.parametrize('distance_type, name', [
        (DistanceTypeOption.PLANAR, 'transmission_lcc_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_zm_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_zm_l'),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_VALUE', data_type=FieldType.real),
        Field('SINGLE_UNIT', data_type=FieldType.text),
    ])
    def test_generate_features_projected_linear(self, along_field, mem_gpkg, distance_type, field, name):
        """
        Test generate_features using projected source with linear unit
        """
        count = 4
        source = along_field[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateRectanglesAlongLinesField(
            source, target=target, placement=field,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100), width=Feet(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, begins, ends, angles, previous, next_ = zip(*attrs)
            assert all(isinstance(p, Polygon) for p in lines)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in lines)
            assert all(p.has_m == source.has_m for p in lines)
            expected_seqs = (
                1, 1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14,
                15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31)
            assert seqs == expected_seqs
            assert approx(begins, abs=0.1) == [200 * i for i in expected_seqs]
    # End test_generate_features_projected_linear method

    @mark.parametrize('distance_type, name', [
        (DistanceTypeOption.PLANAR, 'transmission_l'),
        (DistanceTypeOption.PLANAR, 'transmission_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_zm_l'),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_UNIT', data_type=FieldType.text),
    ])
    def test_generate_features_geographic_linear(self, along_field, mem_gpkg, distance_type, name, field):
        """
        Test generate_features using geographic source with linear unit
        """
        count = 4
        source = along_field[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateRectanglesAlongLinesField(
            source, target=target, placement=field,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100), width=Feet(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, begins, ends, angles, previous, next_ = zip(*attrs)
            assert all(isinstance(p, Polygon) for p in lines)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in lines)
            assert all(p.has_m == source.has_m for p in lines)
            expected_seqs = (
                1, 1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13,
                14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28,
                29, 30, 31)
            assert seqs == expected_seqs
            assert approx(begins, abs=0.1) == [200 * i for i in expected_seqs]
    # End test_generate_features_geographic_linear method

    @mark.parametrize('distance_type, name', [
        (DistanceTypeOption.PLANAR, 'transmission_lcc_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_lcc_zm_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_6654_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_lcc_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_6654_zm_l'),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_DD', data_type=FieldType.text),
    ])
    def test_generate_features_projected_dd(self, along_field, mem_gpkg, distance_type, name, field):
        """
        Test generate_features using projected source with decimal degrees
        """
        count = 4
        source = along_field[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateRectanglesAlongLinesField(
            source, target=target, placement=field,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100), width=Feet(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, begins, ends, angles, previous, next_ = zip(*attrs)
            assert all(isinstance(p, Polygon) for p in lines)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in lines)
            assert all(p.has_m == source.has_m for p in lines)
            expected_seqs = (
                1, 1, 2, 3, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
                12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23)
            assert seqs == expected_seqs
            assert approx(begins, abs=2) == [s * 272 for s in expected_seqs]
    # End test_generate_features_projected_dd method

    @mark.parametrize('distance_type, name', [
        (DistanceTypeOption.PLANAR, 'transmission_l'),
        (DistanceTypeOption.PLANAR, 'transmission_m_l'),
        (DistanceTypeOption.PLANAR, 'transmission_z_l'),
        (DistanceTypeOption.PLANAR, 'transmission_zm_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_m_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_z_l'),
        (DistanceTypeOption.GEODESIC, 'transmission_zm_l'),
    ])
    @mark.parametrize('field', [
        Field('SINGLE_VALUE', data_type=FieldType.real),
        Field('SINGLE_DD', data_type=FieldType.text),
    ])
    def test_generate_features_geographic_dd(self, along_field, mem_gpkg, distance_type, name, field):
        """
        Test generate_features using geographic source with decimal degrees
        """
        count = 4
        source = along_field[name]
        target = FeatureClass(mem_gpkg, 'output_fc')
        include = False
        query = QueryGenerateRectanglesAlongLinesField(
            source, target=target, placement=field,
            include_ends=include, where_clause=f'fid <= {count}',
            distance_type=distance_type, length=Metres(100), width=Feet(100))
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            features = cursor.fetchall()
            lines = query.generate_features(features)
            lines, attrs = zip(*lines)
            fids, seqs, begins, ends, angles, previous, next_ = zip(*attrs)
            assert all(isinstance(p, Polygon) for p in lines)
            assert set(fids) == {1, 2, 4}
            assert all(p.has_z == source.has_z for p in lines)
            assert all(p.has_m == source.has_m for p in lines)
            expected_seqs = (
                1, 1, 2, 3, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
                12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23)
            assert seqs == expected_seqs
            assert approx(begins, abs=2) == [s * 272 for s in expected_seqs]
    # End test_generate_features_geographic_dd method
# End TestQueryGenerateRectanglesAlongLinesField class


class TestQuerySubsetFeatures:
    """
    Test Query Subset Features
    """
    def test_short_name_and_intermediate_fields(self, along_field):
        """
        Test intermediate table metadata.
        """
        source = along_field['transmission_m_l']
        query = QuerySubsetFeatures(
            source, size=7, size_option=SubsetSizeOption.ABSOLUTE)
        assert query._short_name == 'subset_features'
        assert query._intermediate_fields == [source.primary_key_field]
    # End test_short_name_and_intermediate_fields method

    def test_subset_count_absolute(self, along_field):
        """Test absolute subset count."""
        source = along_field['transmission_m_l']
        query = QuerySubsetFeatures(
            source, size=7, size_option=SubsetSizeOption.ABSOLUTE)
        assert query.subset_count == 7
    # End test_subset_count_absolute method

    def test_subset_count_absolute_is_limited_to_source_count(self, along_field):
        """
        Test absolute subset count does not exceed the source count.
        """
        source = along_field['transmission_m_l']
        query = QuerySubsetFeatures(
            source, size=len(source) + 1,
            size_option=SubsetSizeOption.ABSOLUTE)
        assert query.subset_count == len(source)
    # End test_subset_count_absolute_is_limited_to_source_count method

    def test_subset_count_percentage(self, along_field):
        """Test percentage subset count."""
        source = along_field['transmission_m_l']
        query = QuerySubsetFeatures(
            source, size=20, size_option=SubsetSizeOption.PERCENTAGE)
        assert query.subset_count == len(source) // 5
    # End test_subset_count_percentage method

    def test_subset_count_percentage_minimum_and_full_size(self, along_field):
        """
        Test percentage subset count minimum and maximum boundaries.
        """
        source = along_field['transmission_m_l']
        minimum = QuerySubsetFeatures(
            source, size=1, size_option=SubsetSizeOption.PERCENTAGE)
        full = QuerySubsetFeatures(
            source, size=100, size_option=SubsetSizeOption.PERCENTAGE)
        assert minimum.subset_count == 1
        assert full.subset_count == len(source)
    # End test_subset_count_percentage_minimum_and_full_size method

    def test_select_insert_and_unfiltered_where_clauses(self, along_field):
        """
        Test selection and intermediate insert SQL without a filter.
        """
        source = along_field['transmission_m_l']
        primary_key = source.primary_key_field.escaped_name
        query = QuerySubsetFeatures(
            source, size=7, size_option=SubsetSizeOption.ABSOLUTE)
        with query:
            select = query.select
            assert f'SELECT {primary_key}' in select
            assert f'FROM {source.escaped_name}' in select
            assert f'WHERE {query._get_where_clause()}' in select
            assert 'ORDER BY RANDOM()' in select
            assert 'LIMIT 7' in select
            assert (
                f'INSERT INTO {query._intermediate_table} '
                f'({primary_key})') in query.insert
            assert select in query.insert
            subset = (
                f'{primary_key} IN (SELECT {primary_key} '
                f'FROM {query._intermediate_table})')
            assert query.training_where_clause == subset
            assert query.testing_where_clause == subset.replace(' IN ', ' NOT IN ')
    # End test_select_insert_and_unfiltered_where_clauses method

    def test_subset_count_where_clause(self, along_field):
        """T
        est percentage subset count with a where clause.
        """
        source = along_field['transmission_m_l']
        primary_key = source.primary_key_field.escaped_name
        where_clause = (
            f'{primary_key} = '
            f'(SELECT MIN({primary_key}) FROM {source.escaped_name})')
        query = QuerySubsetFeatures(
            source, size=100, size_option=SubsetSizeOption.PERCENTAGE,
            where_clause=where_clause)
        with query:
            assert query.subset_count == 1
            assert f'WHERE {where_clause}' in query.select
            subset = (
                f'{primary_key} IN (SELECT {primary_key} '
                f'FROM {query._intermediate_table})')
            assert query.training_where_clause == (
                f'({where_clause}) AND ({subset})')
            assert query.testing_where_clause == (
                f'({where_clause}) AND '
                f'({subset.replace(" IN ", " NOT IN ")})')
    # End test_subset_count_where_clause method
# End TestQuerySubsetFeatures class


if __name__ == '__main__':  # pragma: no cover
    pass
