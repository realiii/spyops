# -*- coding: utf-8 -*-
"""
Data Management for Sampling
"""

from typing import Optional

from fudgeo import FeatureClass, MemoryGeoPackage, SpatialReferenceSystem
from fudgeo.context import ExecuteMany
from pyproj import CRS
from shapely import Point

from spyops.crs.util import get_crs_from_source
from spyops.environment import OutputMOption, OutputZOption, Setting
from spyops.environment.context import Swap
from spyops.management.util import generate_along_lines
from spyops.query.management.general import QuerySortFeatureClass
from spyops.query.management.sampling import (
    QueryCreateFishnet, QueryGeneratePointsAlongLinesDistance,
    QueryGeneratePointsAlongLinesField, QueryGeneratePointsAlongLinesPercentage,
    QueryGenerateRectanglesAlongLinesDistance,
    QueryGenerateRectanglesAlongLinesField,
    QueryGenerateRectanglesAlongLinesPercentage,
    QueryGenerateTransectsAlongLinesDistance,
    QueryGenerateTransectsAlongLinesField,
    QueryGenerateTransectsAlongLinesPercentage, QuerySubsetFeatures)
from spyops.shared.element import copy_element
from spyops.shared.enumeration import (
    DistanceTypeOption, FishnetGeometryType, PlacementOption, SpatialSortOption,
    SubsetSizeOption)
from spyops.shared.exception import CoordinateSystemNotSupportedError
from spyops.shared.field import GEOM_TYPE_LINES, GEOM_TYPE_POLYGONS
from spyops.shared.hint import (
    DISTANCE, LINEAR_UNIT_INPUT, POINT, RECT_LENGTH, RECT_WIDTH,
    TRANSECT_LENGTH)
from spyops.shared.keywords import (
    CELL_HEIGHT, CELL_WIDTH, COLUMNS, COORDINATE_SYSTEM, CORNER, DISTANCE_TYPE,
    GEOMETRY_TYPE, LENGTH, ORIGIN, PLACEMENT, PLACEMENT_OPTION, ROWS, SIZE,
    SIZE_OPTION, SOURCE, SPATIAL_SORT_OPTION, TARGET_TESTING, TARGET_TRAINING,
    WIDTH, Y_AXIS)
from spyops.shared.records import etl_source, extend_records
from spyops.unit.linear import Metres
from spyops.validation import (
    validate_feature_class, validate_linear_unit, validate_overwrite_input,
    validate_overwrite_source, validate_placement, validate_range,
    validate_coordinate_system, validate_result, validate_source_feature_class,
    validate_point, validate_str_enumeration, validate_target_feature_class)


__all__ = [
    'create_fishnet',
    'generate_points_along_lines',
    'generate_rectangles_along_lines',
    'generate_transects_along_lines',
    'subset_features',
]


@validate_result()
@validate_target_feature_class()
@validate_coordinate_system(COORDINATE_SYSTEM)
@validate_point(ORIGIN)
@validate_point(Y_AXIS)
@validate_linear_unit(CELL_WIDTH, feature_class_name=COORDINATE_SYSTEM,
                      as_number=True, to_metres=True, planar_only=True)
@validate_linear_unit(CELL_HEIGHT, feature_class_name=COORDINATE_SYSTEM,
                      as_number=True, to_metres=True, planar_only=True)
@validate_range(ROWS, default=0, type_=int, clamp=False)
@validate_range(COLUMNS, default=0, type_=int, clamp=False)
@validate_point(CORNER, is_optional=True)
@validate_str_enumeration(GEOMETRY_TYPE, FishnetGeometryType)
def create_fishnet(target: 'FeatureClass', *,
                   coordinate_system: CRS | SpatialReferenceSystem,
                   origin: Point | POINT, y_axis: Point | POINT,
                   cell_width: LINEAR_UNIT_INPUT = Metres(0),
                   cell_height: LINEAR_UNIT_INPUT = Metres(0),
                   rows: int = 0, columns: int = 0,
                   corner: Point | POINT | None = None,
                   geometry_type: FishnetGeometryType = (
                       FishnetGeometryType.POLYGON)) -> 'FeatureClass':
    """
    Create Fishnet

    Create a fishnet grid in a projected coordinate system. The fishnet is
    defined by its origin and Y-axis direction. Cell dimensions and row/column
    counts may be derived from the opposite corner when omitted. Polygon output
    contains one feature per cell whereas polyline output contains the grid
    lines. The environment extent filters generated features without changing
    the grid dimensions. Output coordinate-system transformation is applied
    after this filtering.
    """
    crs = get_crs_from_source(coordinate_system)
    if not crs.is_projected:
        raise CoordinateSystemNotSupportedError(
            'coordinate system must be projected')
    cell_width: float
    cell_height: float
    query = QueryCreateFishnet(
        target=target, coordinate_system=crs, origin=origin, y_axis=y_axis,
        cell_width=cell_width, cell_height=cell_height, rows=rows,
        columns=columns, corner=corner, geometry_type=geometry_type)
    records = []
    target = query.target
    insert_sql = query.insert
    config = query.geometry_config
    # noinspection bad-context-manager
    with (target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=target) as executor):
        results = query.build_features()
        extend_records(results, records=records, config=config)
        executor(sql=insert_sql, data=records)
        records.clear()
    return target
# End create_fishnet function


@validate_result()
@validate_source_feature_class(geometry_types=(
        *GEOM_TYPE_LINES, *GEOM_TYPE_POLYGONS))
@validate_target_feature_class()
@validate_str_enumeration(PLACEMENT_OPTION, PlacementOption)
@validate_str_enumeration(DISTANCE_TYPE, DistanceTypeOption)
@validate_placement(PLACEMENT, element_name=SOURCE, enum_name=PLACEMENT_OPTION)
@validate_overwrite_source()
def generate_points_along_lines(
        source: 'FeatureClass', target: 'FeatureClass', placement: DISTANCE, *,
        placement_option: PlacementOption = PlacementOption.DISTANCE,
        include_ends: bool = False,
        distance_type: DistanceTypeOption = DistanceTypeOption.PLANAR,
        where_clause: str = '') -> 'FeatureClass':
    """
    Generate Points Along Lines

    Create points along lines (linear rings) at the specified intervals based
    on the specified placement option.

    Placement option DISTANCE creates points at the specified distance
    interval, e.g. 100 metres will be placed at 200, 300, 400 metres, etc.

    Placement option PERCENTAGE creates points at the specified percentage
    interval e.g. 15 percent will be placed at 15, 30, 45, 60, 75, and
    90 percent of the line length.

    Placement option FIELD creates points differently based on the field
    data type and field value.

    * Numeric fields are treated as being distances defined in the same units
      as the source feature class spatial reference. For example, a value of
      200 will be handled as 200 metres if the source feature class spatial
      reference is in metres.
    * Text fields are treated as linear units and can contain one or more
      values separated by semicolons. If there is only one value in the text
      field, then it will be handled as an interval, for example, the string
      value '50 feet' will be used to repeat points along the linear feature
      at 50 ft intervals (e.g. 50, 100, ... 200, 250 ft, etc.)  If there are
      multiple values in the text field, then they will be treated as a list of
      specific distances, for example, the string value '50 feet;175 feet' will
      be used to place two points, one at 50 ft and the other at 175 ft.
    * Units for text values can be mixed across features and within the same
      field. For example, the string value '50 feet;175 metres' will be used to
      place two points, one at 50 ft and the other at 175 metres.  If a unit
      value is missing, then it will be assumed to be in the same units as the
      source feature class spatial reference.

    """
    if placement_option == PlacementOption.PERCENTAGE:
        cls = QueryGeneratePointsAlongLinesPercentage
    elif placement_option == PlacementOption.FIELD:
        cls = QueryGeneratePointsAlongLinesField
    else:
        cls = QueryGeneratePointsAlongLinesDistance
    # noinspection bad-argument-type
    query = cls(source=source, target=target, placement=placement,
                include_ends=include_ends, distance_type=distance_type,
                where_clause=where_clause)
    return generate_along_lines(query)
# End generate_points_along_lines function


@validate_result()
@validate_source_feature_class(geometry_types=(
        *GEOM_TYPE_LINES, *GEOM_TYPE_POLYGONS))
@validate_target_feature_class()
@validate_linear_unit(LENGTH, feature_class_name=SOURCE)
@validate_linear_unit(WIDTH, feature_class_name=SOURCE)
@validate_str_enumeration(PLACEMENT_OPTION, PlacementOption)
@validate_str_enumeration(DISTANCE_TYPE, DistanceTypeOption)
@validate_placement(PLACEMENT, element_name=SOURCE, enum_name=PLACEMENT_OPTION)
@validate_str_enumeration(SPATIAL_SORT_OPTION, SpatialSortOption)
@validate_overwrite_source()
def generate_rectangles_along_lines(
        source: 'FeatureClass', target: 'FeatureClass',
        placement: DISTANCE, *, length: RECT_LENGTH, width: RECT_WIDTH,
        placement_option: PlacementOption = PlacementOption.DISTANCE,
        include_ends: bool = False,
        distance_type: DistanceTypeOption = DistanceTypeOption.PLANAR,
        spatial_sort_option: SpatialSortOption = SpatialSortOption.NONE,
        where_clause: str = '') -> 'FeatureClass':
    """
    Generate Rectangles Along Lines

    Create rectangles along lines (linear rings) at the specified intervals
    based on the specified placement option.

    Length and Width can be specified as a Linear Unit, Decimal Degrees, a
    number, or a string.  For example, Metres(100), DecimalDegrees(0.001),
    100, or '100 metres'.  The length of the rectangle in the direction of the
    feature and width is perpendicular to the feature.

    Placement option DISTANCE creates rectangles at the specified distance
    interval, e.g. 100 metres will be placed at 200, 300, 400 metres, etc.

    Placement option PERCENTAGE creates rectangles at the specified percentage
    interval e.g. 15 percent will be placed at 15, 30, 45, 60, 75, and
    90 percent of the line length.

    Placement option FIELD creates rectangles differently based on the field
    data type and field value.

    * Numeric fields are treated as being distances defined in the same units
      as the source feature class spatial reference. For example, a value of
      200 will be handled as 200 metres if the source feature class spatial
      reference is in metres.
    * Text fields are treated as linear units and can contain one or more
      values separated by semicolons. If there is only one value in the text
      field, then it will be handled as an interval, for example, the string
      value '50 feet' will be used to repeat rectangles along the linear feature
      at 50 ft intervals (e.g. 50, 100, ... 200, 250 ft, etc.)  If there are
      multiple values in the text field, then they will be treated as a list of
      specific distances, for example, the string value '50 feet;175 feet' will
      be used to place two rectangles, one at 50 ft and the other at 175 ft.
    * Units for text values can be mixed across features and within the same
      field. For example, the string value '50 feet;175 metres' will be used to
      place two rectangles, one at 50 ft and the other at 175 metres.  If a unit
      value is missing, then it will be assumed to be in the same units as the
      source feature class spatial reference.

    """
    if placement_option == PlacementOption.PERCENTAGE:
        cls = QueryGenerateRectanglesAlongLinesPercentage
    elif placement_option == PlacementOption.FIELD:
        cls = QueryGenerateRectanglesAlongLinesField
    else:
        cls = QueryGenerateRectanglesAlongLinesDistance
    kwargs = dict(source=source, target=target, placement=placement,
                  length=length, width=width, include_ends=include_ends,
                  distance_type=distance_type, where_clause=where_clause)
    if spatial_sort_option != SpatialSortOption.NONE:
        with (Swap(Setting.OUTPUT_COORDINATE_SYSTEM, None),
              Swap(Setting.OUTPUT_M_OPTION, OutputMOption.SAME),
              Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.SAME),
              Swap(Setting.Z_VALUE, None)):
            with MemoryGeoPackage.create() as scratch:
                scratch_target = FeatureClass(scratch, name=target.name)
                query = QuerySortFeatureClass(
                    source=source, target=scratch_target, sort_fields=[],
                    spatial_sort_option=spatial_sort_option,
                    where_clause=where_clause)
                source = etl_source(query)
                kwargs[SOURCE] = source
                query = cls(**kwargs)
                target = generate_along_lines(query)
    else:
        query = cls(**kwargs)
        target = generate_along_lines(query)
    return target
# End generate_rectangles_along_lines function


@validate_result()
@validate_source_feature_class(geometry_types=(
        *GEOM_TYPE_LINES, *GEOM_TYPE_POLYGONS))
@validate_target_feature_class()
@validate_linear_unit(LENGTH, feature_class_name=SOURCE)
@validate_str_enumeration(PLACEMENT_OPTION, PlacementOption)
@validate_str_enumeration(DISTANCE_TYPE, DistanceTypeOption)
@validate_placement(PLACEMENT, element_name=SOURCE, enum_name=PLACEMENT_OPTION)
@validate_overwrite_source()
def generate_transects_along_lines(
        source: 'FeatureClass', target: 'FeatureClass',
        placement: DISTANCE, *, length: TRANSECT_LENGTH,
        placement_option: PlacementOption = PlacementOption.DISTANCE,
        include_ends: bool = False,
        distance_type: DistanceTypeOption = DistanceTypeOption.PLANAR,
        where_clause: str = '') -> 'FeatureClass':
    """
    Generate Transects Along Lines

    Create transects along lines (linear rings) at the specified intervals based
    on the specified placement option.

    Length can be specified as a Linear Unit, Decimal Degrees, a number,
    or a string.  For example, Metres(100), DecimalDegrees(0.001), 100, or
    '100 metres'.  The length represents the total length of the transect.

    Placement option DISTANCE creates transects at the specified distance
    interval, e.g. 100 metres will be placed at 200, 300, 400 metres, etc.

    Placement option PERCENTAGE creates transects at the specified percentage
    interval e.g. 15 percent will be placed at 15, 30, 45, 60, 75, and
    90 percent of the line length.

    Placement option FIELD creates transects differently based on the field
    data type and field value.

    * Numeric fields are treated as being distances defined in the same units
      as the source feature class spatial reference. For example, a value of
      200 will be handled as 200 metres if the source feature class spatial
      reference is in metres.
    * Text fields are treated as linear units and can contain one or more
      values separated by semicolons. If there is only one value in the text
      field, then it will be handled as an interval, for example, the string
      value '50 feet' will be used to repeat transects along the linear feature
      at 50 ft intervals (e.g. 50, 100, ... 200, 250 ft, etc.)  If there are
      multiple values in the text field, then they will be treated as a list of
      specific distances, for example, the string value '50 feet;175 feet' will
      be used to place two transects, one at 50 ft and the other at 175 ft.
    * Units for text values can be mixed across features and within the same
      field. For example, the string value '50 feet;175 metres' will be used to
      place two transects, one at 50 ft and the other at 175 metres.  If a unit
      value is missing, then it will be assumed to be in the same units as the
      source feature class spatial reference.

    """
    if placement_option == PlacementOption.PERCENTAGE:
        cls = QueryGenerateTransectsAlongLinesPercentage
    elif placement_option == PlacementOption.FIELD:
        cls = QueryGenerateTransectsAlongLinesField
    else:
        cls = QueryGenerateTransectsAlongLinesDistance
    # noinspection bad-argument-type
    query = cls(source=source, target=target, placement=placement,
                length=length, include_ends=include_ends,
                distance_type=distance_type, where_clause=where_clause)
    return generate_along_lines(query)
# End generate_transects_along_lines function


@validate_result()
@validate_source_feature_class()
@validate_feature_class(TARGET_TRAINING, exists=False, is_output=True)
@validate_range(SIZE, default=10, inclusive=False)
@validate_str_enumeration(SIZE_OPTION, SubsetSizeOption)
@validate_feature_class(TARGET_TESTING, exists=False, is_output=True,
                        is_optional=True)
@validate_overwrite_input(TARGET_TRAINING, SOURCE)
@validate_overwrite_input(TARGET_TESTING, SOURCE)
def subset_features(source: 'FeatureClass', target_training: 'FeatureClass', *,
                    size: float = 10, size_option: SubsetSizeOption = (
                        SubsetSizeOption.ABSOLUTE),
                    target_testing: Optional['FeatureClass'] = None,
                    where_clause: str = '') \
        -> tuple['FeatureClass', Optional['FeatureClass']]:
    """
    Subset Features

    Copy a random subset of source features to the training feature class.
    The size is an absolute feature count or a percentage of the source,
    depending on the size option. If a testing feature class is specified, it
    contains all remaining source features.
    """
    with QuerySubsetFeatures(
            source, size=size, size_option=size_option,
            where_clause=where_clause) as query:
        # noinspection bad-context-manager
        with source.geopackage.connection as cin:
            cin.execute(query.insert)
            target_training = copy_element(
                source=source, target=target_training,
                where_clause=query.training_where_clause)
            if target_testing is not None:
                target_testing = copy_element(
                    source=source, target=target_testing,
                    where_clause=query.testing_where_clause)
    # noinspection bad-return
    return target_training, target_testing
# End subset_features function


if __name__ == '__main__':  # pragma: no cover
    pass
