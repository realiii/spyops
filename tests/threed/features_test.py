# -*- coding: utf-8 -*-
"""
Tests for Features
"""


from fudgeo import FeatureClass
from fudgeo.enumeration import ShapeType
from numpy import isfinite
from pytest import mark

from spyops.crs.constant import WGS84
from spyops.unit.linear import Meters
from spyops.environment import Extent, OutputMOption, OutputZOption, Setting
from spyops.environment.context import Swap
from spyops.shared.enumeration import DistanceTypeOption, PlacementOption
from spyops.threed import generate_points_along_3d_lines
from spyops.threed.features import calculate_missing_z_values

pytestmark = [mark.features, mark.threed]


class TestGeneratePointsAlongLines3D:
    """
    Test Generate Points Along Lines 3D
    """
    @mark.parametrize('name, count', [
        ('transmission_zm_l', 30),
        ('transmission_z_l', 30),
        ('transmission_6654_z_l', 30),
        ('transmission_6654_zm_l', 30),
        ('transmission_lcc_z_l', 30),
        ('transmission_lcc_zm_l', 30),

        ('transmission_zm_ml', 12),
        ('transmission_z_ml', 12),
        ('transmission_6654_z_ml', 12),
        ('transmission_6654_zm_ml', 12),

        ('hydro_zm_a', 30),
        ('hydro_z_a', 30),
        ('hydro_6654_z_a', 30),
        ('hydro_6654_zm_a', 30),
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
        result = generate_points_along_3d_lines(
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
        ('transmission_zm_l', 150, 171),
        ('transmission_z_l', 150, 171),
        ('transmission_6654_z_l', 150, 171),
        ('transmission_6654_zm_l', 150, 171),
        ('transmission_lcc_z_l', 150, 171),
        ('transmission_lcc_zm_l', 150, 171),

        ('transmission_zm_ml', 1477, 1630),
        ('transmission_z_ml', 1477, 1630),
        ('transmission_6654_z_ml', 1477, 1630),
        ('transmission_6654_zm_ml', 1477, 1630),

        ('hydro_zm_a', 13, 14),
        ('hydro_z_a', 13, 14),
        ('hydro_6654_z_a', 13, 14),
        ('hydro_6654_zm_a', 13, 14),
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
        result = generate_points_along_3d_lines(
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
        ('transmission_zm_l', 406),
        ('transmission_z_l', 403),
        ('transmission_6654_z_l', 183),
        ('transmission_6654_zm_l', 166),
        ('transmission_lcc_z_l', 217),
        ('transmission_lcc_zm_l', 193),

        ('transmission_zm_ml', 1085),
        ('transmission_z_ml', 1085),
        ('transmission_6654_z_ml', 1477),
        ('transmission_6654_zm_ml', 1477),

        ('hydro_zm_a', 20),
        ('hydro_z_a', 19),
        ('hydro_6654_z_a', 15),
        ('hydro_6654_zm_a', 16),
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
        result = generate_points_along_3d_lines(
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
        ('transmission_zm_l', 174),
        ('transmission_z_l', 218),
        ('transmission_6654_z_l', 201),
        ('transmission_6654_zm_l', 203),
        ('transmission_lcc_z_l', 224),
        ('transmission_lcc_zm_l', 186),

        ('transmission_zm_ml', 1477),
        ('transmission_z_ml', 1477),
        ('transmission_6654_z_ml', 1477),
        ('transmission_6654_zm_ml', 1477),

        ('hydro_zm_a', 13),
        ('hydro_z_a', 16),
        ('hydro_6654_z_a', 16),
        ('hydro_6654_zm_a', 16),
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
        result = generate_points_along_3d_lines(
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
        ('transmission_zm_l', 313),
        ('transmission_z_l', 301),
        ('transmission_6654_z_l', 251),
        ('transmission_6654_zm_l', 254),
        ('transmission_lcc_z_l', 313),
        ('transmission_lcc_zm_l', 331),

        ('transmission_zm_ml', 1085),
        ('transmission_z_ml', 1085),
        ('transmission_6654_z_ml', 1085),
        ('transmission_6654_zm_ml', 1085),

        ('hydro_zm_a', 22),
        ('hydro_z_a', 22),
        ('hydro_6654_z_a', 16),
        ('hydro_6654_zm_a', 24),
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
        result = generate_points_along_3d_lines(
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
        ('transmission_zm_l', 30),
        ('transmission_z_l', 30),
        ('transmission_6654_z_l', 30),
        ('transmission_6654_zm_l', 30),
        ('transmission_lcc_z_l', 30),
        ('transmission_lcc_zm_l', 30),

        ('transmission_zm_ml', 12),
        ('transmission_z_ml', 12),
        ('transmission_6654_z_ml', 12),
        ('transmission_6654_zm_ml', 12),

        ('hydro_zm_a', 30),
        ('hydro_z_a', 30),
        ('hydro_6654_z_a', 30),
        ('hydro_6654_zm_a', 30),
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
        result = generate_points_along_3d_lines(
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
        (Meters(20), PlacementOption.DISTANCE),
    ])
    def test_extent(self, mem_gpkg, along_field, placement, option):
        """
        Test distances field
        """
        source = along_field['transmission_6654_z_l']
        target = FeatureClass(mem_gpkg, name='points')
        result = generate_points_along_3d_lines(
            source=source, target=target, placement=placement,
            placement_option=option, include_ends=False,
            distance_type=DistanceTypeOption.PLANAR)
        count = len(result)
        target = FeatureClass(mem_gpkg, name='some_points')
        with Swap(Setting.EXTENT, Extent.from_bounds(-114.5, 51., -114.25, 51.25, crs=WGS84)):
            result = generate_points_along_3d_lines(
                source=source, target=target, placement=placement,
                placement_option=option, include_ends=False,
                distance_type=DistanceTypeOption.PLANAR)
        assert len(result) < count
        assert len(result) > 0
    # End test_extent method

    @mark.parametrize('placement, option', [
        ('DISTANCES', PlacementOption.FIELD),
        (25, PlacementOption.PERCENTAGE),
        (Meters(20), PlacementOption.DISTANCE),
    ])
    def test_settings(self, mem_gpkg, along_field, placement, option):
        """
        Test distances field
        """
        source = along_field['transmission_6654_z_l']
        target = FeatureClass(mem_gpkg, name='points')
        with (Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.ENABLED),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.ENABLED),
              Swap(Setting.Z_VALUE, 1234),
              Swap(Setting.OUTPUT_COORDINATE_SYSTEM, WGS84)):
            result = generate_points_along_3d_lines(
                source=source, target=target, placement=placement,
                placement_option=option, include_ends=False,
                distance_type=DistanceTypeOption.PLANAR)
            assert len(result) > 0
            assert result.has_z
            assert result.has_m
            assert result.spatial_reference_system.srs_id == 4326
    # End test_extent method
# End TestGeneratePointsAlongLines3D class


class TestCalculateMissingZValues:
    """
    Test Calculate Missing Z Values
    """
    @mark.parametrize('fc_name, count', [
        ('hydro_6654_z_a', 10),
        ('hydro_6654_zm_a', 10),
        ('structures_6654_z_ma', 10),
        ('transmission_z_l', 10),
        ('transmission_z_ml', 4),
    ])
    def test_matcher(self, ntdb_zm_small, mem_gpkg, fc_name, count):
        """
        Test matcher example
        """
        def matcher(zs):
            return ~isfinite(zs)

        source = ntdb_zm_small[fc_name].copy(
            name=fc_name, geopackage=mem_gpkg, where_clause=f"""FID <= 10""")
        assert len(source) == count
        calculate_missing_z_values(source, matcher)
        assert len(source) == count
    # End test_matcher method
# End TestCalculateMissingZValues class


if __name__ == '__main__':  # pragma: no cover
    pass
