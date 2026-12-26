# -*- coding: utf-8 -*-
"""
Tests for Sampling
"""


from fudgeo import FeatureClass, Field
from fudgeo.enumeration import GeometryOption, SQLFieldType, ShapeType
from fudgeo.geometry import (
    Point as FudgeoPoint, PointM as FudgeoPointM, PointZ as FudgeoPointZ,
    PointZM as FudgeoPointZM)
from pyproj import CRS, Transformer
from pytest import approx, mark, raises
from shapely import Point
from shapely.coordinates import get_coordinates
from shapely.io import from_wkb

from spyops.crs.constant import WGS84
from spyops.shared.exception import CoordinateSystemNotSupportedError
from spyops.unit.linear import Feet, Metres
from spyops.environment import Extent, OutputMOption, OutputZOption, Setting
from spyops.environment.context import Swap
from spyops.management import (
    create_fishnet, generate_points_along_lines, generate_rectangles_along_lines,
    generate_transects_along_lines, subset_features)
from spyops.shared.enumeration import (
    DistanceTypeOption, PlacementOption, SpatialSortOption, SubsetSizeOption)


pytestmark = [mark.management, mark.sampling]


class TestCreateFishnet:
    """
    Test fishnet creation and environment settings
    """
    def _get_fishnet_coordinates(self, feature_class):
        """
        Get the first fishnet geometry coordinates, including Z and M.
        """
        wkb, = feature_class.select(
            geometry_option=GeometryOption.wkb, limit=1).fetchone()
        return get_coordinates(
            from_wkb(wkb), include_z=True, include_m=True)
    # End _get_fishnet_coordinates method

    def _make_fishnet(self, mem_gpkg, name='fishnet', **kwargs):
        """
        Create a two-by-two projected fishnet for environment tests.
        """
        target = FeatureClass(mem_gpkg, name=name)
        return create_fishnet(
            target=target, origin=Point(500000, 5500000),
            y_axis=Point(500000, 5500100),
            coordinate_system=CRS.from_epsg(26911), cell_width=Metres(100),
            cell_height=Metres(100), rows=2, columns=2, **kwargs)
    # End _make_fishnet method

    def test_polygons(self, mem_gpkg):
        """
        Test polygon output from fishnet creation
        """
        result = self._make_fishnet(mem_gpkg, name='cells')
        assert len(result) == 4
        assert result.shape_type == ShapeType.polygon
    # End test_polygons method

    def test_lines(self, mem_gpkg):
        """
        Test polyline output from fishnet creation
        """
        lines = self._make_fishnet(
            mem_gpkg, name='lines', geometry_type='POLYLINE')
        assert len(lines) == 6
        assert lines.shape_type == ShapeType.linestring
    # End test_lines method

    def test_dimensions_from_corner(self, mem_gpkg):
        """
        Test fishnet dimensions derived from a corner coordinate.
        """
        result = create_fishnet(
            target=FeatureClass(mem_gpkg, name='corner_fishnet'),
            origin=Point(500000, 5500000),
            y_axis=Point(500000, 5500100),
            coordinate_system=CRS.from_epsg(26911), cell_width=Metres(100),
            cell_height=Metres(100), corner=Point(500300, 5500200))
        assert len(result) == 6
    # End test_dimensions_from_corner method

    def test_linear_unit_cell_dimensions(self, mem_gpkg):
        """
        Test cell dimensions accept linear units and are converted to CRS units.
        """
        crs = CRS.from_epsg(2263)
        width = Feet(328.0839895013123)
        height = 100
        result = create_fishnet(
            target=FeatureClass(mem_gpkg, name='unit_fishnet'),
            origin=Point(1000000, 200000), y_axis=Point(1000000, 200100),
            coordinate_system=crs, cell_width=width,
            cell_height=height, rows=1, columns=1)
        coordinates = self._get_fishnet_coordinates(result)
        assert approx(coordinates[:, 0].max() - coordinates[:, 0].min(), abs=0.1) == width.value
        assert approx(coordinates[:, 1].max() - coordinates[:, 1].min(), abs=0.1) == height
    # End test_linear_unit_cell_dimensions method

    def test_cell_dimensions_from_corner_and_counts(self, mem_gpkg):
        """
        Test fishnet cell dimensions derived from a corner and row/column counts.
        """
        result = create_fishnet(
            target=FeatureClass(mem_gpkg, name='count_fishnet'),
            origin=Point(500000, 5500000),
            y_axis=Point(500000, 5500100),
            coordinate_system=CRS.from_epsg(26911), rows=2, columns=3,
            corner=Point(500300, 5500200))
        assert len(result) == 6
    # End test_cell_dimensions_from_corner_and_counts method

    @mark.parametrize(('point_type', 'dimensions'), (
        (FudgeoPoint, {}),
        (FudgeoPointZ, {'z': 10}),
        (FudgeoPointM, {'m': 20}),
        (FudgeoPointZM, {'z': 10, 'm': 20})))
    def test_fudgeo_point_arguments(self, mem_gpkg, point_type, dimensions):
        """
        Test Fudgeo Point variants as fishnet coordinate inputs.
        """
        def point(x, y):
            return point_type(x=x, y=y, srs_id=0, **dimensions)

        result = create_fishnet(
            target=FeatureClass(
                mem_gpkg, name=f'fudgeo_{point_type.__name__.lower()}'),
            origin=point(500000, 5500000),
            y_axis=point(500000, 5500100),
            coordinate_system=CRS.from_epsg(26911),
            cell_width=Metres(100), cell_height=Metres(100),
            corner=point(500300, 5500200))
        assert len(result) == 6
    # End test_fudgeo_point_arguments method

    def test_output_z(self, mem_gpkg):
        """
        Test enabling Z coordinates through the output environment setting.
        """
        with Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED):
            result = self._make_fishnet(mem_gpkg, name='output_z')
        assert result.has_z
    # End test_output_z method

    def test_output_m(self, mem_gpkg):
        """
        Test enabling M coordinates through the output environment setting.
        """
        with Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED):
            result = self._make_fishnet(mem_gpkg, name='output_m')
        assert result.has_m
    # End test_output_m method

    def test_default_z_value(self, mem_gpkg):
        """
        Test applying the configured default Z value to fishnet coordinates.
        """
        with (Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.Z_VALUE, 1234)):
            result = self._make_fishnet(mem_gpkg, name='default_z')
        assert result.has_z
        coordinates = self._get_fishnet_coordinates(result)
        assert set(coordinates[:, 2]) == {1234}
    # End test_default_z_value method

    def test_output_coordinate_system(self, mem_gpkg):
        """
        Test transforming fishnet output to the configured coordinate system.
        """
        with Swap(Setting.OUTPUT_COORDINATE_SYSTEM, WGS84):
            result = self._make_fishnet(mem_gpkg, name='output_crs')
        assert result.spatial_reference_system.srs_id == 4326
        coordinates = self._get_fishnet_coordinates(result)
        assert -125 < coordinates[:, 0].min() < -110
        assert 45 < coordinates[:, 1].min() < 55
    # End test_output_coordinate_system method

    def test_extent_filters_cells_without_resizing_grid(self, mem_gpkg):
        """
        Test extent filtering without changing the fishnet grid dimensions.
        """
        extent = Extent.from_bounds(
            500010, 5500010, 500090, 5500090, crs=CRS.from_epsg(26911))
        with Swap(Setting.EXTENT, extent):
            result = self._make_fishnet(mem_gpkg, name='extent_fishnet')
        assert len(result) == 1
        coordinates = self._get_fishnet_coordinates(result)
        assert coordinates[:, 0].min() == 500000
        assert coordinates[:, 0].max() == 500100
        assert coordinates[:, 1].min() == 5500000
        assert coordinates[:, 1].max() == 5500100
    # End test_extent_filters_cells_without_resizing_grid

    def test_extent_and_output_coordinate_system(self, mem_gpkg):
        """
        Test fishnet extent and output coordinate systems independently.
        """
        input_crs = CRS.from_epsg(26911)
        extent_crs = CRS.from_epsg(4326)
        transformer = Transformer.from_crs(
            input_crs, extent_crs, always_xy=True)
        xmin, ymin = transformer.transform(500010, 5500010)
        xmax, ymax = transformer.transform(500090, 5500090)
        extent = Extent.from_bounds(
            xmin, ymin, xmax, ymax, crs=extent_crs)
        with (Swap(Setting.OUTPUT_COORDINATE_SYSTEM, CRS.from_epsg(3857)),
              Swap(Setting.EXTENT, extent)):
            result = self._make_fishnet(mem_gpkg, name='extent_output_crs')
        assert len(result) == 1
        assert result.spatial_reference_system.srs_id == 3857
    # End test_extent_and_output_coordinate_system method

    def test_coordinate_system_must_be_projected(self, mem_gpkg):
        """
        Test that fishnet creation rejects a geographic coordinate system.
        """
        target = FeatureClass(mem_gpkg, name='geographic_fishnet')
        with raises(CoordinateSystemNotSupportedError,
                    match='Projected Coordinate System is unsupported'):
            create_fishnet(
                target=target, origin=Point(0, 0),
                y_axis=Point(0, 1),
                coordinate_system=WGS84, cell_width=1, cell_height=1,
                rows=1, columns=1)
    # End test_coordinate_system_must_be_projected method
# End TestCreateFishnet class


class TestGeneratePointsAlongLines:
    """
    Test Generate Points Along Lines
    """

    @mark.parametrize('name, count', [
        ('transmission_m_l', 30),
        ('transmission_zm_l', 30),
        ('transmission_l', 30),
        ('transmission_z_l', 30),
        ('transmission_6654_l', 30),
        ('transmission_6654_m_l', 30),
        ('transmission_6654_z_l', 30),
        ('transmission_6654_zm_l', 30),
        ('transmission_lcc_l', 30),
        ('transmission_lcc_m_l', 30),
        ('transmission_lcc_z_l', 30),
        ('transmission_lcc_zm_l', 30),

        ('transmission_m_ml', 12),
        ('transmission_zm_ml', 12),
        ('transmission_ml', 12),
        ('transmission_z_ml', 12),
        ('transmission_6654_m_ml', 12),
        ('transmission_6654_ml', 12),
        ('transmission_6654_z_ml', 12),
        ('transmission_6654_zm_ml', 12),

        ('hydro_m_a', 30),
        ('hydro_zm_a', 30),
        ('hydro_a', 30),
        ('hydro_z_a', 30),
        ('hydro_6654_a', 30),
        ('hydro_6654_m_a', 30),
        ('hydro_6654_z_a', 30),
        ('hydro_6654_zm_a', 30),
        ('hydro_lcc_a', 30),
        ('hydro_lcc_m_a', 30),
        ('hydro_lcc_z_a', 30),
        ('hydro_lcc_zm_a', 30),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_percentage(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test percentage
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_points_along_lines(
            source=source, target=target, placement=25,
            placement_option=PlacementOption.PERCENTAGE,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause)
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.point
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_percentage method

    @mark.parametrize('name, linear_count, dd_count', [
        ('transmission_m_l', 150, 171),
        ('transmission_zm_l', 150, 171),
        ('transmission_l', 150, 171),
        ('transmission_z_l', 150, 171),
        ('transmission_6654_l', 150, 171),
        ('transmission_6654_m_l', 150, 171),
        ('transmission_6654_z_l', 150, 171),
        ('transmission_6654_zm_l', 150, 171),
        ('transmission_lcc_l', 150, 171),
        ('transmission_lcc_m_l', 150, 171),
        ('transmission_lcc_z_l', 150, 171),
        ('transmission_lcc_zm_l', 150, 171),

        ('transmission_m_ml', 1477, 1629),
        ('transmission_zm_ml', 1477, 1629),
        ('transmission_ml', 1477, 1629),
        ('transmission_z_ml', 1477, 1629),
        ('transmission_6654_m_ml', 1477, 1629),
        ('transmission_6654_ml', 1477, 1629),
        ('transmission_6654_z_ml', 1477, 1629),
        ('transmission_6654_zm_ml', 1477, 1629),

        ('hydro_m_a', 13, 14),
        ('hydro_zm_a', 13, 14),
        ('hydro_a', 13, 14),
        ('hydro_z_a', 13, 14),
        ('hydro_6654_a', 13, 14),
        ('hydro_6654_m_a', 13, 14),
        ('hydro_6654_z_a', 13, 14),
        ('hydro_6654_zm_a', 13, 14),
        ('hydro_lcc_a', 13, 14),
        ('hydro_lcc_m_a', 13, 14),
        ('hydro_lcc_z_a', 13, 14),
        ('hydro_lcc_zm_a', 13, 14),

    ])
    @mark.parametrize('unit', [
        '200 m',
        '0.002 dd',
    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_distance(self, mem_gpkg, along_field, name, linear_count, dd_count, unit, include, distance_type):
        """
        Test distance
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_points_along_lines(
            source=source, target=target, placement=unit,
            placement_option=PlacementOption.DISTANCE,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause)
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.point
        if 'm' in unit:
            count = linear_count
        else:
            count = dd_count
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_distance method

    @mark.parametrize('name, count', [
        ('transmission_m_l', 307),
        ('transmission_zm_l', 406),
        ('transmission_l', 312),
        ('transmission_z_l', 403),
        ('transmission_6654_l', 204),
        ('transmission_6654_m_l', 188),
        ('transmission_6654_z_l', 183),
        ('transmission_6654_zm_l', 166),
        ('transmission_lcc_m_l', 178),
        ('transmission_lcc_z_l', 217),
        ('transmission_lcc_zm_l', 193),

        ('transmission_m_ml', 1085),
        ('transmission_zm_ml', 1085),
        ('transmission_ml', 1085),
        ('transmission_z_ml', 1085),
        ('transmission_6654_m_ml', 1477),
        ('transmission_6654_ml', 1477),
        ('transmission_6654_z_ml', 1477),
        ('transmission_6654_zm_ml', 1477),

        ('hydro_m_a', 21),
        ('hydro_zm_a', 20),
        ('hydro_a', 17),
        ('hydro_z_a', 19),
        ('hydro_6654_a', 14),
        ('hydro_6654_m_a', 15),
        ('hydro_6654_z_a', 15),
        ('hydro_6654_zm_a', 16),
        ('hydro_lcc_a', 16),
        ('hydro_lcc_m_a', 15),
        ('hydro_lcc_z_a', 14),
        ('hydro_lcc_zm_a', 16),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_field_single_value(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test single value field
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_points_along_lines(
            source=source, target=target, placement='SINGLE_VALUE',
            placement_option=PlacementOption.FIELD,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause)
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.point
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_field_single_value method

    @mark.parametrize('name, count', [
        ('transmission_m_l', 172),
        ('transmission_zm_l', 174),
        ('transmission_l', 222),
        ('transmission_z_l', 218),
        ('transmission_6654_l', 226),
        ('transmission_6654_m_l', 201),
        ('transmission_6654_z_l', 201),
        ('transmission_6654_zm_l', 203),
        ('transmission_lcc_z_l', 224),
        ('transmission_lcc_zm_l', 186),

        ('transmission_m_ml', 1477),
        ('transmission_zm_ml', 1477),
        ('transmission_ml', 1477),
        ('transmission_z_ml', 1477),
        ('transmission_6654_m_ml', 1477),
        ('transmission_6654_ml', 1477),
        ('transmission_6654_z_ml', 1477),
        ('transmission_6654_zm_ml', 1477),

        ('hydro_m_a', 15),
        ('hydro_zm_a', 13),
        ('hydro_a', 15),
        ('hydro_z_a', 16),
        ('hydro_6654_a', 15),
        ('hydro_6654_m_a', 15),
        ('hydro_6654_z_a', 16),
        ('hydro_6654_zm_a', 16),
        ('hydro_lcc_a', 14),
        ('hydro_lcc_m_a', 15),
        ('hydro_lcc_z_a', 15),
        ('hydro_lcc_zm_a', 15),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_field_single_unit(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test single unit field
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_points_along_lines(
            source=source, target=target, placement='SINGLE_UNIT',
            placement_option=PlacementOption.FIELD,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause)
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.point
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_field_single_unit method

    @mark.parametrize('name, count', [
        ('transmission_m_l', 360),
        ('transmission_zm_l', 313),
        ('transmission_l', 345),
        ('transmission_z_l', 301),
        ('transmission_6654_l', 340),
        ('transmission_6654_m_l', 290),
        ('transmission_6654_z_l', 251),
        ('transmission_6654_zm_l', 254),
        ('transmission_lcc_z_l', 313),
        ('transmission_lcc_zm_l', 331),

        ('transmission_m_ml', 1085),
        ('transmission_zm_ml', 1085),
        ('transmission_ml', 1085),
        ('transmission_z_ml', 1085),
        ('transmission_6654_m_ml', 1085),
        ('transmission_6654_ml', 1085),
        ('transmission_6654_z_ml', 1085),
        ('transmission_6654_zm_ml', 1085),

        ('hydro_m_a', 23),
        ('hydro_zm_a', 22),
        ('hydro_a', 20),
        ('hydro_z_a', 22),
        ('hydro_6654_a', 16),
        ('hydro_6654_m_a', 21),
        ('hydro_6654_z_a', 16),
        ('hydro_6654_zm_a', 24),
        ('hydro_lcc_a', 25),
        ('hydro_lcc_m_a', 27),
        ('hydro_lcc_z_a', 22),
        ('hydro_lcc_zm_a', 20),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_field_single_dd(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test single dd field
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_points_along_lines(
            source=source, target=target, placement='SINGLE_DD',
            placement_option=PlacementOption.FIELD,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause)
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.point
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_field_single_dd method

    @mark.parametrize('name, count', [
        ('transmission_m_l', 30),
        ('transmission_zm_l', 30),
        ('transmission_l', 30),
        ('transmission_z_l', 30),
        ('transmission_6654_l', 30),
        ('transmission_6654_m_l', 30),
        ('transmission_6654_z_l', 30),
        ('transmission_6654_zm_l', 30),
        ('transmission_lcc_z_l', 30),
        ('transmission_lcc_zm_l', 30),

        ('transmission_m_ml', 12),
        ('transmission_zm_ml', 12),
        ('transmission_ml', 12),
        ('transmission_z_ml', 12),
        ('transmission_6654_m_ml', 12),
        ('transmission_6654_ml', 12),
        ('transmission_6654_z_ml', 12),
        ('transmission_6654_zm_ml', 12),

        ('hydro_m_a', 30),
        ('hydro_zm_a', 30),
        ('hydro_a', 30),
        ('hydro_z_a', 30),
        ('hydro_6654_a', 30),
        ('hydro_6654_m_a', 30),
        ('hydro_6654_z_a', 30),
        ('hydro_6654_zm_a', 30),
        ('hydro_lcc_a', 30),
        ('hydro_lcc_m_a', 30),
        ('hydro_lcc_z_a', 30),
        ('hydro_lcc_zm_a', 30),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_field_distances(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test distances field
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_points_along_lines(
            source=source, target=target, placement='DISTANCES',
            placement_option=PlacementOption.FIELD,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause)
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.point
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_field_distances method

    @mark.parametrize('placement, option', [
        ('DISTANCES', PlacementOption.FIELD),
        (25, PlacementOption.PERCENTAGE),
        (Metres(20), PlacementOption.DISTANCE),
    ])
    def test_extent(self, mem_gpkg, along_field, placement, option):
        """
        Test distances field
        """
        source = along_field['transmission_6654_l']
        target = FeatureClass(mem_gpkg, name='points')
        result = generate_points_along_lines(
            source=source, target=target, placement=placement,
            placement_option=option, include_ends=False,
            distance_type=DistanceTypeOption.PLANAR)
        count = len(result)
        target = FeatureClass(mem_gpkg, name='some_points')
        with Swap(Setting.EXTENT, Extent.from_bounds(-114.5, 51., -114.25, 51.25, crs=WGS84)):
            result = generate_points_along_lines(
                source=source, target=target, placement=placement,
                placement_option=option, include_ends=False,
                distance_type=DistanceTypeOption.PLANAR)
        assert len(result) < count
        assert len(result) > 0
    # End test_extent method

    @mark.parametrize('placement, option', [
        ('DISTANCES', PlacementOption.FIELD),
        (25, PlacementOption.PERCENTAGE),
        (Metres(20), PlacementOption.DISTANCE),
    ])
    def test_settings(self, mem_gpkg, along_field, placement, option):
        """
        Test distances field
        """
        source = along_field['transmission_6654_l']
        target = FeatureClass(mem_gpkg, name='points')
        with (Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.OUTPUT_M_OPTION, OutputZOption.ENABLED),
              Swap(Setting.Z_VALUE, 1234),
              Swap(Setting.OUTPUT_COORDINATE_SYSTEM, WGS84)):
            result = generate_points_along_lines(
                source=source, target=target, placement=placement,
                placement_option=option, include_ends=False,
                distance_type=DistanceTypeOption.PLANAR)
            assert len(result) > 0
            assert result.has_z
            assert result.has_m
            assert result.spatial_reference_system.srs_id == 4326
    # End test_extent method
# End TestGeneratePointsAlongLines class


class TestGenerateTransectsAlongLines:
    """
    Test Generate Transects Along Lines
    """
    @mark.parametrize('name, count', [
        ('transmission_m_l', 30),
        ('transmission_zm_l', 30),
        ('transmission_l', 30),
        ('transmission_z_l', 30),
        ('transmission_6654_l', 30),
        ('transmission_6654_m_l', 30),
        ('transmission_6654_z_l', 30),
        ('transmission_6654_zm_l', 30),
        ('transmission_lcc_l', 30),
        ('transmission_lcc_m_l', 30),
        ('transmission_lcc_z_l', 30),
        ('transmission_lcc_zm_l', 30),

        ('transmission_m_ml', 12),
        ('transmission_zm_ml', 12),
        ('transmission_ml', 12),
        ('transmission_z_ml', 12),
        ('transmission_6654_m_ml', 12),
        ('transmission_6654_ml', 12),
        ('transmission_6654_z_ml', 12),
        ('transmission_6654_zm_ml', 12),

        ('hydro_m_a', 30),
        ('hydro_zm_a', 30),
        ('hydro_a', 30),
        ('hydro_z_a', 30),
        ('hydro_6654_a', 30),
        ('hydro_6654_m_a', 30),
        ('hydro_6654_z_a', 30),
        ('hydro_6654_zm_a', 30),
        ('hydro_lcc_a', 30),
        ('hydro_lcc_m_a', 30),
        ('hydro_lcc_z_a', 30),
        ('hydro_lcc_zm_a', 30),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_percentage(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test percentage
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_transects_along_lines(
            source=source, target=target, placement=25,
            placement_option=PlacementOption.PERCENTAGE,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause, length=Metres(123))
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.linestring
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_percentage method

    @mark.parametrize('name, linear_count, dd_count', [
        ('transmission_m_l', 150, 171),
        ('transmission_zm_l', 150, 171),
        ('transmission_l', 150, 171),
        ('transmission_z_l', 150, 171),
        ('transmission_6654_l', 150, 171),
        ('transmission_6654_m_l', 150, 171),
        ('transmission_6654_z_l', 150, 171),
        ('transmission_6654_zm_l', 150, 171),
        ('transmission_lcc_l', 150, 171),
        ('transmission_lcc_m_l', 150, 171),
        ('transmission_lcc_z_l', 150, 171),
        ('transmission_lcc_zm_l', 150, 171),

        ('transmission_m_ml', 1477, 1629),
        ('transmission_zm_ml', 1477, 1629),
        ('transmission_ml', 1477, 1629),
        ('transmission_z_ml', 1477, 1629),
        ('transmission_6654_m_ml', 1477, 1629),
        ('transmission_6654_ml', 1477, 1629),
        ('transmission_6654_z_ml', 1477, 1629),
        ('transmission_6654_zm_ml', 1477, 1629),

        ('hydro_m_a', 13, 14),
        ('hydro_zm_a', 13, 14),
        ('hydro_a', 13, 14),
        ('hydro_z_a', 13, 14),
        ('hydro_6654_a', 13, 14),
        ('hydro_6654_m_a', 13, 14),
        ('hydro_6654_z_a', 13, 14),
        ('hydro_6654_zm_a', 13, 14),
        ('hydro_lcc_a', 13, 14),
        ('hydro_lcc_m_a', 13, 14),
        ('hydro_lcc_z_a', 13, 14),
        ('hydro_lcc_zm_a', 13, 14),

    ])
    @mark.parametrize('unit', [
        '200 m',
        '0.002 dd',
    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_distance(self, mem_gpkg, along_field, name, linear_count, dd_count, unit, include, distance_type):
        """
        Test distance
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_transects_along_lines(
            source=source, target=target, placement=unit,
            placement_option=PlacementOption.DISTANCE,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause, length=Metres(123))
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.linestring
        if 'm' in unit:
            count = linear_count
        else:
            count = dd_count
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_distance method

    @mark.parametrize('name, count', [
        ('transmission_m_l', 307),
        ('transmission_zm_l', 406),
        ('transmission_l', 312),
        ('transmission_z_l', 403),
        ('transmission_6654_l', 204),
        ('transmission_6654_m_l', 188),
        ('transmission_6654_z_l', 183),
        ('transmission_6654_zm_l', 166),
        ('transmission_lcc_m_l', 178),
        ('transmission_lcc_z_l', 217),
        ('transmission_lcc_zm_l', 193),

        ('transmission_m_ml', 1085),
        ('transmission_zm_ml', 1085),
        ('transmission_ml', 1085),
        ('transmission_z_ml', 1085),
        ('transmission_6654_m_ml', 1477),
        ('transmission_6654_ml', 1477),
        ('transmission_6654_z_ml', 1477),
        ('transmission_6654_zm_ml', 1477),

        ('hydro_m_a', 21),
        ('hydro_zm_a', 20),
        ('hydro_a', 17),
        ('hydro_z_a', 19),
        ('hydro_6654_a', 14),
        ('hydro_6654_m_a', 15),
        ('hydro_6654_z_a', 15),
        ('hydro_6654_zm_a', 16),
        ('hydro_lcc_a', 16),
        ('hydro_lcc_m_a', 15),
        ('hydro_lcc_z_a', 14),
        ('hydro_lcc_zm_a', 16),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_field_single_value(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test single value field
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_transects_along_lines(
            source=source, target=target, placement='SINGLE_VALUE',
            placement_option=PlacementOption.FIELD,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause, length=Metres(123))
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.linestring
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_field_single_value method

    @mark.parametrize('name, count', [
        ('transmission_m_l', 172),
        ('transmission_zm_l', 174),
        ('transmission_l', 222),
        ('transmission_z_l', 218),
        ('transmission_6654_l', 226),
        ('transmission_6654_m_l', 201),
        ('transmission_6654_z_l', 201),
        ('transmission_6654_zm_l', 203),
        ('transmission_lcc_z_l', 224),
        ('transmission_lcc_zm_l', 186),

        ('transmission_m_ml', 1477),
        ('transmission_zm_ml', 1477),
        ('transmission_ml', 1477),
        ('transmission_z_ml', 1477),
        ('transmission_6654_m_ml', 1477),
        ('transmission_6654_ml', 1477),
        ('transmission_6654_z_ml', 1477),
        ('transmission_6654_zm_ml', 1477),

        ('hydro_m_a', 15),
        ('hydro_zm_a', 13),
        ('hydro_a', 15),
        ('hydro_z_a', 16),
        ('hydro_6654_a', 15),
        ('hydro_6654_m_a', 15),
        ('hydro_6654_z_a', 16),
        ('hydro_6654_zm_a', 16),
        ('hydro_lcc_a', 14),
        ('hydro_lcc_m_a', 15),
        ('hydro_lcc_z_a', 15),
        ('hydro_lcc_zm_a', 15),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_field_single_unit(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test single unit field
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_transects_along_lines(
            source=source, target=target, placement='SINGLE_UNIT',
            placement_option=PlacementOption.FIELD,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause, length=Metres(123))
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.linestring
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_field_single_unit method

    @mark.parametrize('name, count', [
        ('transmission_m_l', 360),
        ('transmission_zm_l', 313),
        ('transmission_l', 345),
        ('transmission_z_l', 301),
        ('transmission_6654_l', 340),
        ('transmission_6654_m_l', 290),
        ('transmission_6654_z_l', 251),
        ('transmission_6654_zm_l', 254),
        ('transmission_lcc_z_l', 313),
        ('transmission_lcc_zm_l', 331),

        ('transmission_m_ml', 1085),
        ('transmission_zm_ml', 1085),
        ('transmission_ml', 1085),
        ('transmission_z_ml', 1085),
        ('transmission_6654_m_ml', 1085),
        ('transmission_6654_ml', 1085),
        ('transmission_6654_z_ml', 1085),
        ('transmission_6654_zm_ml', 1085),

        ('hydro_m_a', 23),
        ('hydro_zm_a', 22),
        ('hydro_a', 20),
        ('hydro_z_a', 22),
        ('hydro_6654_a', 16),
        ('hydro_6654_m_a', 21),
        ('hydro_6654_z_a', 16),
        ('hydro_6654_zm_a', 24),
        ('hydro_lcc_a', 25),
        ('hydro_lcc_m_a', 27),
        ('hydro_lcc_z_a', 22),
        ('hydro_lcc_zm_a', 20),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_field_single_dd(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test single dd field
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_transects_along_lines(
            source=source, target=target, placement='SINGLE_DD',
            placement_option=PlacementOption.FIELD,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause, length=Metres(123))
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.linestring
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_field_single_dd method

    @mark.parametrize('name, count', [
        ('transmission_m_l', 30),
        ('transmission_zm_l', 30),
        ('transmission_l', 30),
        ('transmission_z_l', 30),
        ('transmission_6654_l', 30),
        ('transmission_6654_m_l', 30),
        ('transmission_6654_z_l', 30),
        ('transmission_6654_zm_l', 30),
        ('transmission_lcc_z_l', 30),
        ('transmission_lcc_zm_l', 30),

        ('transmission_m_ml', 12),
        ('transmission_zm_ml', 12),
        ('transmission_ml', 12),
        ('transmission_z_ml', 12),
        ('transmission_6654_m_ml', 12),
        ('transmission_6654_ml', 12),
        ('transmission_6654_z_ml', 12),
        ('transmission_6654_zm_ml', 12),

        ('hydro_m_a', 30),
        ('hydro_zm_a', 30),
        ('hydro_a', 30),
        ('hydro_z_a', 30),
        ('hydro_6654_a', 30),
        ('hydro_6654_m_a', 30),
        ('hydro_6654_z_a', 30),
        ('hydro_6654_zm_a', 30),
        ('hydro_lcc_a', 30),
        ('hydro_lcc_m_a', 30),
        ('hydro_lcc_z_a', 30),
        ('hydro_lcc_zm_a', 30),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_field_distances(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test distances field
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_transects_along_lines(
            source=source, target=target, placement='DISTANCES',
            placement_option=PlacementOption.FIELD,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause, length=Metres(123))
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.linestring
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_field_distances method

    @mark.parametrize('placement, option', [
        ('DISTANCES', PlacementOption.FIELD),
        (25, PlacementOption.PERCENTAGE),
        (Metres(20), PlacementOption.DISTANCE),
    ])
    def test_extent(self, mem_gpkg, along_field, placement, option):
        """
        Test distances field
        """
        source = along_field['transmission_6654_l']
        target = FeatureClass(mem_gpkg, name='points')
        result = generate_transects_along_lines(
            source=source, target=target, placement=placement,
            placement_option=option, include_ends=False,
            distance_type=DistanceTypeOption.PLANAR, length=Metres(123))
        count = len(result)
        target = FeatureClass(mem_gpkg, name='some_points')
        with Swap(Setting.EXTENT, Extent.from_bounds(-114.5, 51., -114.25, 51.25, crs=WGS84)):
            result = generate_transects_along_lines(
                source=source, target=target, placement=placement,
                placement_option=option, include_ends=False,
                distance_type=DistanceTypeOption.PLANAR, length=Metres(123))
        assert len(result) < count
        assert len(result) > 0
    # End test_extent method

    @mark.parametrize('placement, option', [
        ('DISTANCES', PlacementOption.FIELD),
        (25, PlacementOption.PERCENTAGE),
        (Metres(20), PlacementOption.DISTANCE),
    ])
    def test_settings(self, mem_gpkg, along_field, placement, option):
        """
        Test distances field
        """
        source = along_field['transmission_6654_l']
        target = FeatureClass(mem_gpkg, name='points')
        with (Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.OUTPUT_M_OPTION, OutputZOption.ENABLED),
              Swap(Setting.Z_VALUE, 1234),
              Swap(Setting.OUTPUT_COORDINATE_SYSTEM, WGS84)):
            result = generate_transects_along_lines(
                source=source, target=target, placement=placement,
                placement_option=option, include_ends=False,
                distance_type=DistanceTypeOption.PLANAR, length=Metres(123))
            assert len(result) > 0
            assert result.has_z
            assert result.has_m
            assert result.spatial_reference_system.srs_id == 4326
    # End test_extent method
# End TestGenerateTransectsAlongLines class


class TestGenerateRectanglesAlongLines:
    """
    Test Generate Rectangles Along Lines
    """
    @mark.parametrize('name, count', [
        ('transmission_m_l', 27),
        ('transmission_zm_l', 27),
        ('transmission_l', 27),
        ('transmission_z_l', 27),
        ('transmission_6654_l', 27),
        ('transmission_6654_m_l', 27),
        ('transmission_6654_z_l', 27),
        ('transmission_6654_zm_l', 27),
        ('transmission_lcc_l', 27),
        ('transmission_lcc_m_l', 27),
        ('transmission_lcc_z_l', 27),
        ('transmission_lcc_zm_l', 27),

        ('transmission_m_ml', 12),
        ('transmission_zm_ml', 12),
        ('transmission_ml', 12),
        ('transmission_z_ml', 12),
        ('transmission_6654_m_ml', 12),
        ('transmission_6654_ml', 12),
        ('transmission_6654_z_ml', 12),
        ('transmission_6654_zm_ml', 12),

        ('hydro_m_a', 20),
        ('hydro_zm_a', 20),
        ('hydro_a', 20),
        ('hydro_z_a', 20),
        ('hydro_6654_a', 20),
        ('hydro_6654_m_a', 20),
        ('hydro_6654_z_a', 20),
        ('hydro_6654_zm_a', 20),
        ('hydro_lcc_a', 20),
        ('hydro_lcc_m_a', 20),
        ('hydro_lcc_z_a', 20),
        ('hydro_lcc_zm_a', 20),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_percentage(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test percentage
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_rectangles_along_lines(
            source=source, target=target, placement=25,
            placement_option=PlacementOption.PERCENTAGE,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause, length=Metres(123), width=Feet(123))
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.polygon
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_percentage method

    def test_spatial_sort_option(self, mem_gpkg, along_field):
        """
        Test spatial sort option
        """
        source = along_field['transmission_6654_l']
        target = FeatureClass(mem_gpkg, name='spatially_sorted_rectangles')
        result = generate_rectangles_along_lines(
            source=source, target=target, placement=25,
            placement_option=PlacementOption.PERCENTAGE,
            spatial_sort_option=SpatialSortOption.UPPER_LEFT_ASCENDING,
            where_clause=f'{source.primary_key_field.name} <= 10',
            length=Metres(123), width=Feet(123))
        assert len(result) == 27
        assert result.shape_type == ShapeType.polygon
    # End test_spatial_sort_option method

    @mark.parametrize('name, linear_count, dd_count', [
        ('transmission_m_l', 148, 162),
        ('transmission_zm_l', 148, 162),
        ('transmission_l', 148, 162),
        ('transmission_z_l', 148, 162),
        ('transmission_6654_l', 148, 162),
        ('transmission_6654_m_l', 148, 162),
        ('transmission_6654_z_l', 148, 162),
        ('transmission_6654_zm_l', 148, 162),

        ('transmission_m_ml', 1473, 1626),
        ('transmission_zm_ml', 1473, 1626),
        ('transmission_ml', 1473, 1626),
        ('transmission_z_ml', 1473, 1626),
        ('transmission_6654_m_ml', 1473, 1626),
        ('transmission_6654_ml', 1473, 1626),
        ('transmission_6654_z_ml', 1473, 1626),
        ('transmission_6654_zm_ml', 1473, 1626),

        ('hydro_m_a', 5, 5),
        ('hydro_zm_a', 5, 5),
        ('hydro_a', 5, 5),
        ('hydro_z_a', 5, 5),
        ('hydro_6654_a', 5, 5),
        ('hydro_6654_m_a', 5, 5),
        ('hydro_6654_z_a', 5, 5),
        ('hydro_6654_zm_a', 5, 5),
        ('hydro_lcc_a', 5, 5),
        ('hydro_lcc_m_a', 5, 5),
        ('hydro_lcc_z_a', 5, 5),
        ('hydro_lcc_zm_a', 5, 5),

    ])
    @mark.parametrize('unit', [
        '200 m',
        '0.002 dd',
    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_distance(self, mem_gpkg, along_field, name, linear_count, dd_count, unit, include, distance_type):
        """
        Test distance
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_rectangles_along_lines(
            source=source, target=target, placement=unit,
            placement_option=PlacementOption.DISTANCE,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause, length=Metres(123), width=Feet(123))
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.polygon
        if 'm' in unit:
            count = linear_count
        else:
            count = dd_count
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_distance method

    @mark.parametrize('name, count', [
        ('transmission_m_l', 294),
        ('transmission_zm_l', 392),
        ('transmission_l', 299),
        ('transmission_z_l', 391),
        ('transmission_6654_l', 199),
        ('transmission_6654_m_l', 184),
        ('transmission_6654_z_l', 179),
        ('transmission_6654_zm_l', 161),
        ('transmission_lcc_m_l', 173),
        ('transmission_lcc_z_l', 211),
        ('transmission_lcc_zm_l', 187),

        ('transmission_m_ml', 1083),
        ('transmission_zm_ml', 1083),
        ('transmission_ml', 1083),
        ('transmission_z_ml', 1083),
        ('transmission_6654_m_ml', 1473),
        ('transmission_6654_ml', 1473),
        ('transmission_6654_z_ml', 1473),
        ('transmission_6654_zm_ml', 1473),

        ('hydro_m_a', 12),
        ('hydro_zm_a', 10),
        ('hydro_a', 8),
        ('hydro_z_a', 9),
        ('hydro_6654_a', 6),
        ('hydro_6654_m_a', 7),
        ('hydro_6654_z_a', 7),
        ('hydro_6654_zm_a', 6),
        ('hydro_lcc_a', 7),
        ('hydro_lcc_m_a', 6),
        ('hydro_lcc_z_a', 5),
        ('hydro_lcc_zm_a', 7),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_field_single_value(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test single value field
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_rectangles_along_lines(
            source=source, target=target, placement='SINGLE_VALUE',
            placement_option=PlacementOption.FIELD,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause, length=Metres(123), width=Feet(123))
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.polygon
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_field_single_value method

    @mark.parametrize('name, count', [
        ('transmission_m_l', 168),
        ('transmission_zm_l', 169),
        ('transmission_l', 217),
        ('transmission_z_l', 213),
        ('transmission_6654_l', 220),
        ('transmission_6654_z_l', 197),
        ('transmission_6654_zm_l', 198),

        ('transmission_m_ml', 1473),
        ('transmission_zm_ml', 1473),
        ('transmission_ml', 1473),
        ('transmission_z_ml', 1473),
        ('transmission_6654_m_ml', 1473),
        ('transmission_6654_ml', 1473),
        ('transmission_6654_z_ml', 1473),
        ('transmission_6654_zm_ml', 1473),

        ('hydro_m_a', 7),
        ('hydro_zm_a', 5),
        ('hydro_a', 7),
        ('hydro_z_a', 8),
        ('hydro_6654_a', 7),
        ('hydro_6654_m_a', 6),
        ('hydro_6654_z_a', 7),
        ('hydro_6654_zm_a', 7),
        ('hydro_lcc_a', 7),
        ('hydro_lcc_m_a', 6),
        ('hydro_lcc_z_a', 6),
        ('hydro_lcc_zm_a', 6),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_field_single_unit(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test single unit field
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_rectangles_along_lines(
            source=source, target=target, placement='SINGLE_UNIT',
            placement_option=PlacementOption.FIELD,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause, length=Metres(123), width=Feet(123))
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.polygon
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_field_single_unit method

    @mark.parametrize('name, count', [
        ('transmission_m_l', 348),
        ('transmission_zm_l', 302),
        ('transmission_l', 333),
        ('transmission_z_l', 289),
        ('transmission_6654_l', 328),
        ('transmission_6654_m_l', 278),
        ('transmission_6654_z_l', 239),
        ('transmission_6654_zm_l', 245),
        ('transmission_lcc_z_l', 302),
        ('transmission_lcc_zm_l', 318),

        ('transmission_m_ml', 1083),
        ('transmission_zm_ml', 1083),
        ('transmission_ml', 1083),
        ('transmission_z_ml', 1083),
        ('transmission_6654_m_ml', 1083),
        ('transmission_6654_ml', 1083),
        ('transmission_6654_z_ml', 1083),
        ('transmission_6654_zm_ml', 1083),

        ('hydro_m_a', 10),
        ('hydro_zm_a', 10),
        ('hydro_a', 10),
        ('hydro_z_a', 11),
        ('hydro_6654_a', 8),
        ('hydro_6654_m_a', 10),
        ('hydro_6654_z_a', 7),
        ('hydro_6654_zm_a', 12),
        ('hydro_lcc_a', 12),
        ('hydro_lcc_m_a', 13),
        ('hydro_lcc_z_a', 10),
        ('hydro_lcc_zm_a', 10),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_field_single_dd(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test single dd field
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_rectangles_along_lines(
            source=source, target=target, placement='SINGLE_DD',
            placement_option=PlacementOption.FIELD,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause, length=Metres(123), width=Feet(123))
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.polygon
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_field_single_dd method

    @mark.parametrize('name, count', [
        ('transmission_m_l', 28),
        ('transmission_zm_l', 28),
        ('transmission_l', 28),
        ('transmission_z_l', 28),
        ('transmission_6654_l', 28),
        ('transmission_6654_m_l', 28),
        ('transmission_6654_z_l', 28),
        ('transmission_6654_zm_l', 28),
        ('transmission_lcc_z_l', 28),
        ('transmission_lcc_zm_l', 28),

        ('transmission_m_ml', 12),
        ('transmission_zm_ml', 12),
        ('transmission_ml', 12),
        ('transmission_z_ml', 12),
        ('transmission_6654_m_ml', 12),
        ('transmission_6654_ml', 12),
        ('transmission_6654_z_ml', 12),
        ('transmission_6654_zm_ml', 12),

        ('hydro_m_a', 23),
        ('hydro_a', 23),
        ('hydro_6654_a', 23),
        ('hydro_6654_m_a', 23),
        ('hydro_lcc_a', 23),

    ])
    @mark.parametrize('include', [
        False,
        True,
    ])
    @mark.parametrize('distance_type', [
        DistanceTypeOption.PLANAR,
        DistanceTypeOption.GEODESIC,
    ])
    def test_field_distances(self, mem_gpkg, along_field, name, count, include, distance_type):
        """
        Test distances field
        """
        source = along_field[name]
        where_clause = f'{source.primary_key_field.name} <= 10'
        target = FeatureClass(mem_gpkg, name=f'{name}_points')
        result = generate_rectangles_along_lines(
            source=source, target=target, placement='DISTANCES',
            placement_option=PlacementOption.FIELD,
            include_ends=include, distance_type=distance_type,
            where_clause=where_clause, length=Metres(123), width=Feet(123))
        assert result.has_z == source.has_z
        assert result.has_m == source.has_m
        assert result.spatial_reference_system.srs_id == source.spatial_reference_system.srs_id
        assert result.shape_type == ShapeType.polygon
        if include:
            assert len(result) > (count + 2)
        else:
            assert len(result) == count
    # End test_field_distances method

    @mark.parametrize('placement, option', [
        ('DISTANCES', PlacementOption.FIELD),
        (25, PlacementOption.PERCENTAGE),
        (Metres(20), PlacementOption.DISTANCE),
    ])
    def test_extent(self, mem_gpkg, along_field, placement, option):
        """
        Test distances field
        """
        source = along_field['transmission_6654_l']
        target = FeatureClass(mem_gpkg, name='points')
        result = generate_rectangles_along_lines(
            source=source, target=target, placement=placement,
            placement_option=option, include_ends=False,
            distance_type=DistanceTypeOption.PLANAR, length=Metres(123), width=Feet(123))
        count = len(result)
        target = FeatureClass(mem_gpkg, name='some_points')
        with Swap(Setting.EXTENT, Extent.from_bounds(-114.5, 51., -114.25, 51.25, crs=WGS84)):
            result = generate_rectangles_along_lines(
                source=source, target=target, placement=placement,
                placement_option=option, include_ends=False,
                distance_type=DistanceTypeOption.PLANAR, length=Metres(123), width=Feet(123))
        assert len(result) < count
        assert len(result) > 0
    # End test_extent method

    @mark.parametrize('placement, option', [
        ('DISTANCES', PlacementOption.FIELD),
        (25, PlacementOption.PERCENTAGE),
        (Metres(20), PlacementOption.DISTANCE),
    ])
    def test_settings(self, mem_gpkg, along_field, placement, option):
        """
        Test distances field
        """
        source = along_field['transmission_6654_l']
        target = FeatureClass(mem_gpkg, name='points')
        with (Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.OUTPUT_M_OPTION, OutputZOption.ENABLED),
              Swap(Setting.Z_VALUE, 1234),
              Swap(Setting.OUTPUT_COORDINATE_SYSTEM, WGS84)):
            result = generate_rectangles_along_lines(
                source=source, target=target, placement=placement,
                placement_option=option, include_ends=False,
                distance_type=DistanceTypeOption.PLANAR, length=Metres(123), width=Feet(123))
            assert len(result) > 0
            assert result.has_z
            assert result.has_m
            assert result.spatial_reference_system.srs_id == 4326
    # End test_extent method
# End TestGenerateRectanglesAlongLines class


class TestSubsetFeatures:
    """
    Test Subset Features
    """
    def _get_feature_ids(self, feature_class):
        """
        Get stable feature identifiers from a feature class.
        """
        field = Field('FEATURE_ID', data_type=SQLFieldType.integer)
        cursor = feature_class.select(fields=field, include_geometry=False)
        return {i for i, in cursor.fetchall()}
    # End _get_feature_ids method

    def test_absolute_size(self, mem_gpkg, along_field):
        """
        Test absolute size and remaining test features.
        """
        source = along_field['transmission_m_l']
        target_training = FeatureClass(mem_gpkg, name='training')
        target_testing = FeatureClass(mem_gpkg, name='testing')

        subset_features(
            source=source, target_training=target_training,
            target_testing=target_testing, size=7,
            size_option=SubsetSizeOption.ABSOLUTE)

        training_ids = self._get_feature_ids(target_training)
        testing_ids = self._get_feature_ids(target_testing)
        source_ids = self._get_feature_ids(source)
        assert len(training_ids) == 7
        assert len(testing_ids) == len(source) - 7
        assert not training_ids.intersection(testing_ids)
        assert training_ids.union(testing_ids) == source_ids
    # End test_absolute_size method

    def test_percentage_size_without_testing_output(self, mem_gpkg, along_field):
        """
        Test percentage size when no testing output is requested.
        """
        source = along_field['transmission_m_l']
        target_training = FeatureClass(mem_gpkg, name='training')

        subset_features(
            source=source, target_training=target_training, size=20,
            size_option=SubsetSizeOption.PERCENTAGE)

        assert len(target_training) == len(source) // 5
    # End test_percentage_size_without_testing_output method

    def test_where_clause_limits_outputs(self, mem_gpkg, along_field):
        """
        Test that a where clause limits the sampling population.
        """
        source = along_field['transmission_m_l']
        primary_key = source.primary_key_field.escaped_name
        where_clause = (
            f'{primary_key} IN '
            f'(SELECT {primary_key} FROM {source.escaped_name} '
            f'ORDER BY {primary_key} LIMIT 2)')
        target_training = FeatureClass(mem_gpkg, name='filtered_training')
        target_testing = FeatureClass(mem_gpkg, name='filtered_testing')

        subset_features(
            source=source, target_training=target_training,
            target_testing=target_testing, size=1,
            size_option=SubsetSizeOption.ABSOLUTE,
            where_clause=where_clause)

        assert len(target_training) == 1
        assert len(target_testing) == 1
    # End test_where_clause_limits_outputs method

    def test_selects_subset_using_sqlite_random(self, mem_gpkg, along_field):
        """
        Test sampled keys are stored and queried through a temp table.
        """
        source = along_field['transmission_m_l']
        target_training = FeatureClass(mem_gpkg, name='training')
        target_testing = FeatureClass(mem_gpkg, name='testing')
        statements = []
        connection = source.geopackage.connection
        connection.set_trace_callback(statements.append)
        try:
            subset_features(
                source=source, target_training=target_training,
                target_testing=target_testing, size=7,
                size_option=SubsetSizeOption.ABSOLUTE)
        finally:
            connection.set_trace_callback(None)

        assert any('ORDER BY RANDOM()' in sql.upper() for sql in statements)
        assert any('CREATE TEMPORARY TABLE' in sql.upper()
                   for sql in statements)
        assert any(' IN (SELECT ' in sql.upper() and 'FROM TEMP.' in sql.upper()
                   for sql in statements)
        assert any(' NOT IN (SELECT ' in sql.upper()
                   and 'FROM TEMP.' in sql.upper() for sql in statements)
        assert any('DROP TABLE IF EXISTS TEMP.' in sql.upper()
                   for sql in statements)
        assert not connection.execute(
            "SELECT name FROM sqlite_temp_master "
            "WHERE name LIKE '%subset_features%'").fetchall()
    # End test_selects_subset_using_sqlite_random method
# End TestSubsetFeatures class


if __name__ == '__main__':  # pragma: no cover
    pass
