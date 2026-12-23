# -*- coding: utf-8 -*-
"""
Data Management for Features
"""


from typing import Callable, Optional, TYPE_CHECKING

from fudgeo import Field, SpatialReferenceSystem
from fudgeo.constant import FETCH_SIZE
from fudgeo.context import ExecuteMany
from fudgeo.enumeration import ShapeType
from fudgeo.util import get_extent
from pyproj import CRS

from spyops.crs.util import get_crs_from_source
from spyops.geometry.check import check_feature_class_geometry
from spyops.geometry.enumeration import DimensionOption
from spyops.geometry.format import to_shapely
from spyops.geometry.repair import repair_feature_class_geometry
from spyops.geometry.util import filter_features
from spyops.management.util import _build_lines_factory
from spyops.query.management.features import (
    QueryAddXYCoordinates, QueryAdjust3DZ, QueryBearingDistanceToLine,
    QueryCalculateGeometryAttributes, QueryCheckGeometry, QueryCopyFeatures,
    QueryFeatureEnvelopeToPolygon, QueryFeatureToLine, QueryFeatureToPoint,
    QueryFeatureToPolygon, QueryFeatureVerticesToPoints, QueryGeodeticDensify,
    QueryMinimumBoundingGeometryAll, QueryMinimumBoundingGeometryList,
    QueryMinimumBoundingGeometryNone, QueryMultiPartToSinglePart,
    QueryPointsToLineBoth, QueryPointsToLineEnd, QueryPointsToLineNone,
    QueryPointsToLineStart, QueryPolygonToLine, QueryRepairGeometry,
    QuerySplitLineAtPoint, QuerySplitLineAtVertices, QueryTableToEllipse,
    QueryUnsplitLine, QueryXYTableLine, QueryXYTablePoint)
from spyops.shared.enumeration import (
    AttributeSource, BearingPathOption, BufferTypeOption, DEFAULT_GEOM_CHECKS,
    EllipseGeometryType, GeodeticPathOption, GeometryAttribute, GeometryCheck,
    GroupOption, LineTypeOption, MinimumGeometryOption, PointTypeOption,
    WeightOption)
from spyops.shared.exception import CoordinateSystemNotSupportedError
from spyops.shared.field import (
    GEOM_TYPE_LINES, GEOM_TYPE_MULTI, GEOM_TYPE_POINTS, GEOM_TYPE_POLYGONS)
from spyops.shared.hint import (
    ELEMENT, FEATURE_CLASSES, FIELDS, FIELD_NAMES, NUMBER, OPT_FIELD_STR,
    SORT_FIELDS, STATS_FIELDS, UNIT_INPUT, XY_TOL)
from spyops.shared.keywords import (
    AREA_UNIT, ATTRIBUTE_SOURCE, BEARING_FIELD, BEARING_UNIT, BUFFER_TYPE,
    CHECK_OPTIONS, COORDINATE_SYSTEM, DISTANCE_ARG, DISTANCE_FIELD,
    DISTANCE_UNIT, END_X_FIELD, END_Y_FIELD, FIELD, GEOMETRY_ATTRIBUTE,
    GEOMETRY_TYPE, GROUP_FIELDS, GROUP_OPTION, LABEL, LENGTH_UNIT, LINE_TYPE,
    MAJOR_FIELD, MINOR_FIELD, M_FIELD, OPERATOR, PATH_OPTION, POINT_COUNT,
    POINT_TYPE, RESOLUTION, SORT_FIELDS_ARG, SOURCE, START_X_FIELD,
    START_Y_FIELD, STATISTICS, TARGET, WEIGHT_OPTION, X_FIELD, Y_FIELD, Z_FIELD)
from spyops.shared.records import (
    etl_source, extend_records, insert_many_features)
from spyops.unit.enumeration import AngleUnit, AreaUnit, LengthUnit
from spyops.unit.linear import Kilometres, LinearUnit
from spyops.validation import (
    validate_coordinate_system, validate_feature_class,
    validate_feature_classes, validate_field, validate_geometry_attribute,
    validate_geometry_group_option, validate_group_option,
    validate_int_flag_enumeration, validate_linear_unit,
    validate_operator_feature_class, validate_overwrite_input,
    validate_overwrite_source, validate_range, validate_result,
    validate_sort_field, validate_source_element, validate_source_feature_class,
    validate_source_numeric_field, validate_statistic_field,
    validate_str_enumeration, validate_supported_crs,
    validate_target_feature_class, validate_target_table, validate_xy_tolerance)


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass, Table
    from numpy import ndarray


__all__ = [
    'add_xy_coordinates',
    'adjust_3d_z',
    'bearing_distance_to_line',
    'calculate_geometry_attributes',
    'check_geometry',
    'copy_features',
    'delete_features',
    'explode',
    'feature_envelope_to_polygon',
    'feature_to_line',
    'feature_to_point',
    'feature_to_polygon',
    'feature_vertices_to_points',
    'geodetic_densify',
    'minimum_bounding_geometry',
    'multipart_to_singlepart',
    'points_to_line',
    'polygon_to_line',
    'repair_geometry',
    'split_line_at_point',
    'split_line_at_vertices',
    'table_to_ellipse',
    'unsplit_line',
    'xy_table_to_line',
    'xy_table_to_point',
    'xy_to_line',
]


@validate_result()
@validate_source_feature_class()
@validate_str_enumeration(WEIGHT_OPTION, WeightOption)
def add_xy_coordinates(source: 'FeatureClass', *,
                       weight_option: WeightOption = WeightOption.TWO_D,
                       where_clause: str = '') -> 'FeatureClass':
    """
    Add XY Coordinates

    Adds POINT_X and POINT_Y fields to a feature class.  Adds a POINT_Z field
    when the feature class is Z enabled and POINT_M field when the feature
    class is M enabled.  If the feature class already contains
    these fields, then the values in these fields will be updated.

    XY and Z values will be in the coordinate system of the feature class or
    the output coordinate system when set.
    """
    with QueryAddXYCoordinates(source, weight_option=weight_option,
                               where_clause=where_clause) as query:
        query_insert = query.insert
        getter = query.centroid_getter
        transformer = query.source_transformer
        # noinspection bad-context-manager
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            while features := cursor.fetchmany(FETCH_SIZE):
                features, geometries = to_shapely(
                    features, transformer=transformer, filter_empty=True)
                if not features:
                    continue
                records = [(i, *c) for (_, i), c in
                           zip(features, getter(geometries))]
                cin.executemany(query_insert, records)
            cin.execute(query.update)
    return query.target
# End add_xy_coordinates function


@validate_result()
@validate_source_feature_class(has_z=True)
def adjust_3d_z(source: 'FeatureClass',
                adjuster: Callable[['ndarray'], 'ndarray'], *,
                where_clause: str = '') -> 'FeatureClass':
    """
    Adjust 3D Z

    Adjust the Z values in 3D features using the specified adjuster function.
    """
    with QueryAdjust3DZ(source, adjuster=adjuster,
                        where_clause=where_clause) as query:
        query_insert = query.insert
        z_adjuster = query.z_adjuster
        # noinspection bad-context-manager
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            while features := cursor.fetchmany(FETCH_SIZE):
                if not (features := filter_features(features)):
                    continue
                cin.executemany(query_insert, z_adjuster(features))
            cin.execute(query.update)
    return query.target
# End adjust_3d_z function


@validate_result()
@validate_source_element()
@validate_target_feature_class()
@validate_source_numeric_field(X_FIELD)
@validate_source_numeric_field(Y_FIELD)
@validate_source_numeric_field(DISTANCE_FIELD)
@validate_str_enumeration(DISTANCE_UNIT, LengthUnit)
@validate_source_numeric_field(BEARING_FIELD)
@validate_str_enumeration(BEARING_UNIT, AngleUnit)
@validate_str_enumeration(PATH_OPTION, BearingPathOption)
@validate_coordinate_system(COORDINATE_SYSTEM)
@validate_overwrite_source()
def bearing_distance_to_line(source: ELEMENT, target: 'FeatureClass', *,
                             x_field: Field | str, y_field: Field | str,
                             distance_field: Field | str,
                             distance_unit: LengthUnit,
                             bearing_field: Field | str,
                             bearing_unit: AngleUnit,
                             path_option: BearingPathOption,
                             coordinate_system: CRS | SpatialReferenceSystem,
                             where_clause: str = '') -> 'FeatureClass':
    """
    Bearing Distance to Line

    Create a line feature class from the source table or feature class using
    the input parameters for XY location, distance, and bearing.  The generated
    lines are built using the specified path option and in the specified
    coordinate system.  The PLANAR path option is only applicable to projected
    coordinate systems.
    """
    crs = get_crs_from_source(coordinate_system)
    if path_option == BearingPathOption.PLANAR:
        if not crs.is_projected:
            raise CoordinateSystemNotSupportedError(
                'coordinate system must be projected for PLANAR option')
    # noinspection bad-assignment
    fields: FIELDS = x_field, y_field, bearing_field, distance_field
    query = QueryBearingDistanceToLine(
        source, target=target, fields=fields, distance_unit=distance_unit,
        bearing_unit=bearing_unit, path_option=path_option,
        coordinate_system=crs, where_clause=where_clause)
    records = []
    insert_sql = query.insert
    config = query.geometry_config
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        for features in query.build_features():
            insert_many_features(
                config, executor=executor, transformer=None, filter_empty=True,
                insert_sql=insert_sql, features=features, records=records)
    return query.target
# End bearing_distance_to_line function


@validate_result()
@validate_source_feature_class()
@validate_source_numeric_field(FIELD)
@validate_str_enumeration(GEOMETRY_ATTRIBUTE, GeometryAttribute)
@validate_str_enumeration(WEIGHT_OPTION, WeightOption)
@validate_str_enumeration(LENGTH_UNIT, LengthUnit)
@validate_str_enumeration(AREA_UNIT, AreaUnit)
@validate_geometry_attribute()
def calculate_geometry_attributes(source: 'FeatureClass', field: Field | str,
                                  geometry_attribute: GeometryAttribute, *,
                                  weight_option: WeightOption = WeightOption.TWO_D,
                                  length_unit: LengthUnit = LengthUnit.METERS,
                                  area_unit: AreaUnit = AreaUnit.SQUARE_METERS,
                                  where_clause: str = '') -> 'FeatureClass':
    """
    Calculate Geometry Attributes

    Calculates geometry attributes for a feature class.  Options vary based on
    the geometry type and dimensionality of the geometry, that is, does the
    geometry have Z and / or M values.  Geometry attributes will be
    calculated using the feature class's coordinate reference system
    or the output coordinate system when set.

    Point
    -----
    POINT_X -- x-coordinate
    POINT_Y -- y-coordinate
    POINT_Z -- z-coordinate
    POINT_M -- m-value
    PART_COUNT -- number of parts
    POINT_COUNT -- number of points

    MultiPoint
    ----------
    CENTROID_X -- centroid x-coordinate
    CENTROID_Y -- centroid y-coordinate
    CENTROID_Z -- centroid z-coordinate
    CENTROID_M -- centroid m-value
    EXTENT_MIN_X -- minimum x-coordinate
    EXTENT_MIN_Y -- minimum y-coordinate
    EXTENT_MIN_Z -- minimum z-coordinate
    EXTENT_MIN_M -- minimum m-value
    EXTENT_MAX_X -- maximum x-coordinate
    EXTENT_MAX_Y -- maximum y-coordinate
    EXTENT_MAX_Z -- maximum z-coordinate
    EXTENT_MAX_M -- maximum m-value
    PART_COUNT -- number of parts
    POINT_COUNT -- number of points

    LineString and MultiLineString
    ------------------------------
    CENTROID_X -- centroid x-coordinate
    CENTROID_Y -- centroid y-coordinate
    CENTROID_Z -- centroid z-coordinate
    CENTROID_M -- centroid m-value
    EXTENT_MIN_X -- minimum x-coordinate
    EXTENT_MIN_Y -- minimum y-coordinate
    EXTENT_MIN_Z -- minimum z-coordinate
    EXTENT_MIN_M -- minimum m-value
    EXTENT_MAX_X -- maximum x-coordinate
    EXTENT_MAX_Y -- maximum y-coordinate
    EXTENT_MAX_Z -- maximum z-coordinate
    EXTENT_MAX_M -- maximum m-value
    INSIDE_X -- x-coordinate of a central point on the line
    INSIDE_Y -- y-coordinate of a central point on the line
    LENGTH -- length
    LENGTH_GEODESIC -- geodesic length
    LINE_AZIMUTH -- line azimuth
    LINE_START_X -- start point x-coordinate
    LINE_START_Y -- start point y-coordinate
    LINE_START_Z -- start point z-coordinate
    LINE_START_M -- start point m-value
    LINE_END_X -- end point x-coordinate
    LINE_END_Y -- end point y-coordinate
    LINE_END_Z -- end point z-coordinate
    LINE_END_M -- end point m-value
    PART_COUNT -- number of parts
    POINT_COUNT -- number of points

    Polygon and MultiPolygon
    ------------------------
    AREA -- area
    AREA_GEODESIC -- geodesic area
    CENTROID_X -- centroid x-coordinate
    CENTROID_Y -- centroid y-coordinate
    CENTROID_Z -- centroid z-coordinate
    CENTROID_M -- centroid m-value
    EXTENT_MIN_X -- minimum x-coordinate
    EXTENT_MIN_Y -- minimum y-coordinate
    EXTENT_MIN_Z -- minimum z-coordinate
    EXTENT_MIN_M -- minimum m-value
    EXTENT_MAX_X -- maximum x-coordinate
    EXTENT_MAX_Y -- maximum y-coordinate
    EXTENT_MAX_Z -- maximum z-coordinate
    EXTENT_MAX_M -- maximum m-value
    INSIDE_X -- x-coordinate of a central point inside the polygon
    INSIDE_Y -- y-coordinate of a central point inside the polygon
    PERIMETER -- perimeter (exterior and interior)
    PERIMETER_GEODESIC -- geodesic perimeter (exterior and interior)
    PART_COUNT -- number of parts
    POINT_COUNT -- number of points
    HOLE_COUNT -- number of holes
    """
    field: Field
    with QueryCalculateGeometryAttributes(
            source, field=field, geometry_attribute=geometry_attribute,
            weight_option=weight_option, length_unit=length_unit,
            area_unit=area_unit, where_clause=where_clause) as query:
        query_insert = query.insert
        item_getter = query.item_getter
        attr_getter = query.attribute_getter
        transformer = query.source_transformer
        # noinspection bad-context-manager
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.select)
            while features := cursor.fetchmany(FETCH_SIZE):
                features, geometries = to_shapely(
                    features, transformer=transformer, filter_empty=True)
                if not features:
                    continue
                records = [(i, item_getter(values)) for (_, i), values in
                           zip(features, attr_getter(geometries))]
                cin.executemany(query_insert, records)
            cin.execute(query.update)
    return query.target
# End calculate_geometry_attributes function


@validate_result()
@validate_source_feature_class()
@validate_target_table()
@validate_int_flag_enumeration(CHECK_OPTIONS, GeometryCheck)
@validate_xy_tolerance()
@validate_overwrite_source()
def check_geometry(source: 'FeatureClass', target: 'Table',
                   check_options: GeometryCheck = DEFAULT_GEOM_CHECKS, *,
                   where_clause: str = '', xy_tolerance: XY_TOL = None) \
        -> 'Table':
    """
    Check Geometry

    Check geometries in a feature class for errors.  The checks performed vary
    based on the geometry type and dimensionality of the geometry, that is,
    whether the geometry is a point, line, or polygon, and whether it has Z
    values and M values.  The results are written to a table.

    Multiple checks are specified an OR operation, for example, to check
    for empty geometries, empty points, and nan Z values use:

    >>> check_geometry(source, target, check_options=(
    ...     GeometryCheck.EMPTY | GeometryCheck.EMPTY_POINT |
    ...     GeometryCheck.NAN_Z))

    It is ok to specify a check option that does not apply to the geometry,
    it will be ignored.  The following checks are available:

    * EXTENT: checks if the feature class extent is set and if it is, then this
      is compared to the geometry extent

    * EMPTY: checks if the geometry is empty
    * EMPTY_PART: checks if any part of the geometry is empty, this is applied
      to multipart geometries only
    * EMPTY_POINT: checks if any point in the geometry is empty
    * POINT_COUNT: checks if the number of points in the geometry is valid,
      for lines this is 2 and for polygons this is 3

    * EMPTY_RING: checks if any ring in a polygon geometry is empty
    * ORIENTATION: checks if the polygon geometry has a valid orientation
    * UNCLOSED: checks if the polygon geometry is closed
    * SELF_INTERSECTION: checks if the polygon geometry has self-intersections
    * OUTSIDE_RING: checks if the polygon geometry has rings that are
      outside the exterior ring
    * OVERLAP_RING: checks if the polygon geometry has rings that overlap

    * NAN_Z: checks if the geometry has any Z values that are NaN
    * NAN_M: checks if the geometry has any M values that are NaN
    * REPEATED_XY: checks if the geometry has any repeated XY coordinates, the
      xy tolerance is used to determine if two points are considered the same,
      if not set, then the xy tolerance is set 1e-8
    * REPEATED_M: checks if the geometry has any repeated M values
    * MISMATCH_Z: checks if the geometry has different Z values for the same XY
    * MISMATCH_M: checks if the geometry has different M values for the same XY

    The default checks are: EXTENT, EMPTY, EMPTY_PART, EMPTY_RING, EMPTY_POINT,
    NAN_Z, NAN_M, REPEATED_XY, REPEATED_M, MISMATCH_Z, and MISMATCH_M.
    """
    query = QueryCheckGeometry(source, target=target, where_clause=where_clause,
                               xy_tolerance=xy_tolerance)
    records = check_feature_class_geometry(
        query.source, options=check_options, grid_size=query.grid_size,
        where_clause=where_clause)
    # noinspection bad-context-manager
    with query.target.geopackage.connection as cout:
        cout.executemany(query.insert, records)
    return query.target
# End check_geometry function


@validate_result()
@validate_source_feature_class()
@validate_target_feature_class()
@validate_overwrite_source()
def copy_features(source: 'FeatureClass', target: 'FeatureClass', *,
                  where_clause: str = '') -> 'FeatureClass':
    """
    Copy Features

    Copies features from one feature class to another.  Optionally, select
    features using a where clause.
    """
    query = QueryCopyFeatures(source, target=target, where_clause=where_clause)
    return etl_source(query)
# End copy_features function


@validate_result()
@validate_source_element(has_content=False)
def delete_features(source: ELEMENT, *, where_clause: str = '') -> ELEMENT:
    """
    Delete rows from a Table or Feature Class

    Deletes rows from a table or feature class using a where clause (optional).
    """
    source.delete(where_clause=where_clause)
    return source
# End delete_features function


@validate_result()
@validate_source_feature_class(geometry_types=(
        ShapeType.multi_point, *GEOM_TYPE_LINES, * GEOM_TYPE_POLYGONS))
@validate_target_feature_class()
@validate_overwrite_source()
def feature_envelope_to_polygon(source: 'FeatureClass', target: 'FeatureClass',
                                as_multi_part: bool = False, *,
                                where_clause: str = '') -> 'FeatureClass':
    """
    Feature Envelope to Polygon

    Create a polygon feature class where each polygon represents the extent of
    the feature (or the parts) in the source feature class coordinate reference
    system or in the Output Coordinate System via Settings.

    Use as_multi_part=True to create a MultiPolygon feature class where each
    polygon represents the extent of the Parts of the input geometries.
    """
    records = []
    query = QueryFeatureEnvelopeToPolygon(
        source, target=target, as_multi_part=as_multi_part,
        where_clause=where_clause)
    insert_sql = query.insert
    config = query.geometry_config
    extent_getter = query.extent_getter
    transformer = query.source_transformer
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          query.source.geopackage.connection as cin,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.select)
        while features := cursor.fetchmany(FETCH_SIZE):
            features, geometries = to_shapely(
                features, transformer=transformer,
                option=DimensionOption.TWO_D, filter_empty=True)
            if not features:
                continue
            geometries = extent_getter(geometries)
            results = [(g, attrs) for g, (_, *attrs) in
                       zip(geometries, features)]
            extend_records(results, records=records, config=config)
            executor(sql=insert_sql, data=records)
            records.clear()
    return query.target
# End feature_envelope_to_polygon function


@validate_result()
@validate_feature_classes(SOURCE, geometry_types=(
        *GEOM_TYPE_LINES, *GEOM_TYPE_POLYGONS))
@validate_target_feature_class()
@validate_xy_tolerance()
@validate_overwrite_source()
def feature_to_line(source: FEATURE_CLASSES, target: 'FeatureClass', *,
                    xy_tolerance: XY_TOL = None) -> 'FeatureClass':
    """
    Feature to Line

    Creates a feature class containing lines generated from the intersections
    of input line features and / or the boundary of polygon features
    """
    query = QueryFeatureToLine(source, target=target, xy_tolerance=xy_tolerance)
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        records = []
        results = query.build_features()
        extend_records(results, records=records, config=query.geometry_config)
        executor(sql=query.insert, data=records)
    return query.target
# End feature_to_line function


@validate_result()
@validate_source_feature_class()
@validate_target_feature_class()
@validate_str_enumeration(WEIGHT_OPTION, WeightOption)
@validate_overwrite_source()
def feature_to_point(source: 'FeatureClass', target: 'FeatureClass',
                     inside: bool = False, *,
                     weight_option: WeightOption = WeightOption.TWO_D,
                     where_clause: str = '') -> 'FeatureClass':
    """
    Feature to Point

    Create a feature class containing points which represent the centroid of
    each input feature or a point located inside each input feature.
    """
    records = []
    query = QueryFeatureToPoint(
        source, target=target, inside=inside, weight_option=weight_option,
        where_clause=where_clause)
    cls = query.point_class
    insert_sql = query.insert
    config = query.geometry_config
    getter = query.coordinate_getter
    transformer = query.source_transformer
    srs_id = query.target.spatial_reference_system.srs_id
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          query.source.geopackage.connection as cin,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.select)
        while features := cursor.fetchmany(FETCH_SIZE):
            features, geometries = to_shapely(
                features, transformer=transformer, filter_empty=True)
            if not features:
                continue
            coordinates = getter(geometries)
            features = [(cls.from_tuple(coords, srs_id=srs_id).wkb, *attrs)
                        for coords, (_, *attrs) in zip(coordinates, features)]
            insert_many_features(
                config, executor=executor, transformer=None,
                insert_sql=insert_sql, features=features, records=records)
    return query.target
# End feature_to_point function


@validate_result()
@validate_feature_classes(SOURCE, geometry_types=(
        *GEOM_TYPE_LINES, *GEOM_TYPE_POLYGONS))
@validate_target_feature_class()
@validate_feature_class(LABEL, geometry_types=GEOM_TYPE_POINTS,
                        is_optional=True)
@validate_xy_tolerance()
@validate_supported_crs(SOURCE, LABEL)
@validate_overwrite_input(TARGET, SOURCE, LABEL)
def feature_to_polygon(source: FEATURE_CLASSES, target: 'FeatureClass', *,
                       label: Optional['FeatureClass'] = None,
                       xy_tolerance: XY_TOL = None) -> 'FeatureClass':
    """
    Feature to Polygon

    Creates a feature class containing polygons generated from enclosed areas
    defined by the features of input line and / or polygon features.
    Optionally, adds attributes to the generated polygons based on the label
    point feature class.
    """
    query = QueryFeatureToPolygon(
        source, target=target, label=label, xy_tolerance=xy_tolerance)
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        records = []
        results = query.build_features()
        extend_records(results, records=records, config=query.geometry_config)
        executor(sql=query.insert, data=records)
    return query.target
# End feature_to_polygon function


@validate_result()
@validate_source_feature_class(geometry_types=(
        *GEOM_TYPE_LINES, *GEOM_TYPE_POLYGONS))
@validate_target_feature_class()
@validate_str_enumeration(POINT_TYPE, PointTypeOption)
@validate_overwrite_source()
def feature_vertices_to_points(source: 'FeatureClass', target: 'FeatureClass',
                               point_type: PointTypeOption = (
                                       PointTypeOption.ALL),
                               where_clause: str = '') -> 'FeatureClass':
    """
    Feature Vertices to Points

    Create a feature class from the vertices of a feature class based on the
    specified point type.
    """
    parts = []
    records = []
    query = QueryFeatureVerticesToPoints(
        source, target=target, point_type=point_type, where_clause=where_clause)
    insert_sql = query.insert
    getter = query.vertex_getter
    config = query.geometry_config
    transformer = query.source_transformer
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          query.source.geopackage.connection as cin,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.select)
        while features := cursor.fetchmany(FETCH_SIZE):
            if not (features := filter_features(features)):
                continue
            points = getter([(geom, fid) for geom, fid, *_ in features])
            for _, *attrs in features:
                fid, *_ = attrs
                parts.extend([(point.wkb, *attrs) for point in points[fid]])
            insert_many_features(
                config, executor=executor, transformer=transformer,
                insert_sql=insert_sql, features=parts, records=records)
            parts.clear()
    return query.target
# End feature_vertices_to_points function


@validate_result()
@validate_source_feature_class()
@validate_target_feature_class()
@validate_str_enumeration(PATH_OPTION, GeodeticPathOption)
@validate_linear_unit(
    DISTANCE_ARG, feature_class_name=SOURCE, as_number=True, to_metres=True)
@validate_overwrite_source()
def geodetic_densify(source: 'FeatureClass', target: 'FeatureClass', *,
                     path_option: GeodeticPathOption = (
                             GeodeticPathOption.GEODESIC),
                     distance: LinearUnit = Kilometres(50),
                     where_clause: str = '') -> 'FeatureClass':
    """
    Geodetic Densify

    Create a feature class in which the segments of source lines or polygons
    are densified based on a specified geodetic path algorithm.  Densified
    points are placed approximately at the specified distance between the
    segment start and end points.
    """
    records = []
    # noinspection bad-assignment
    distance: float = distance or Kilometres(50).meters
    query = QueryGeodeticDensify(
        source, target=target, distance=distance, path_option=path_option,
        where_clause=where_clause)
    to_dd = query.to_dd
    from_dd = query.from_dd
    insert_sql = query.insert
    densifier = query.densifier
    config = query.geometry_config
    transformer = query.source_transformer
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          query.source.geopackage.connection as cin,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.select)
        while features := cursor.fetchmany(FETCH_SIZE):
            features, geometries = to_shapely(
                features, transformer=transformer,
                option=DimensionOption.TWO_D, filter_empty=True)
            if not features:
                continue
            geometries = from_dd(densifier(to_dd(geometries)))
            results = [(g, attrs) for g, (_, *attrs) in
                       zip(geometries, features)]
            extend_records(results, records=records, config=config)
            executor(sql=insert_sql, data=records)
            records.clear()
    return query.target
# End geodetic_densify function


@validate_result()
@validate_source_feature_class()
@validate_target_feature_class()
@validate_str_enumeration(GEOMETRY_TYPE, MinimumGeometryOption)
@validate_str_enumeration(GROUP_OPTION, GroupOption)
@validate_field(GROUP_FIELDS, element_name=SOURCE, is_optional=True)
@validate_group_option(GROUP_OPTION, GROUP_FIELDS)
@validate_geometry_group_option(GROUP_OPTION, SOURCE)
@validate_overwrite_source()
def minimum_bounding_geometry(source: 'FeatureClass', target: 'FeatureClass',
                              geometry_type: MinimumGeometryOption = (
                                      MinimumGeometryOption.RECTANGLE_BY_AREA),
                              *, add_geometric_attributes: bool = False,
                              group_option: GroupOption = GroupOption.NONE,
                              group_fields: FIELDS | FIELD_NAMES = (),
                              where_clause: str = '') -> 'FeatureClass':
    """
    Minimum Bounding Geometry

    Create a feature class containing polygons which represent the specified
    minimum bounding geometry type around each input feature, all input
    features, or for a group of input features based on group option and
    optional group fields.
    """
    kwargs = dict(source=source, target=target, geometry_type=geometry_type,
                  add_geometric_attributes=add_geometric_attributes,
                  fields=group_fields, where_clause=where_clause)
    if group_option == GroupOption.NONE:
        query = QueryMinimumBoundingGeometryNone(**kwargs)
    elif group_option == GroupOption.LIST:
        query = QueryMinimumBoundingGeometryList(**kwargs)
    else:
        query = QueryMinimumBoundingGeometryAll(**kwargs)
    records = []
    insert_sql = query.insert
    config = query.geometry_config
    # noinspection bad-context-manager
    with (query.source.geopackage.connection as cin,
          query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        if group_option in (GroupOption.NONE, GroupOption.LIST):
            results = []
            cursor = cin.execute(query.select)
            while rows := cursor.fetchmany(FETCH_SIZE):
                geoms = next(query.grouped_geometries(), {})
                if group_option == GroupOption.NONE:
                    for i, orig_id, *attrs in rows:
                        geom, mbg_attrs = geoms.pop(i, (None, ()))
                        results.append((geom, (orig_id, *mbg_attrs, *attrs)))
                else:
                    for i, *attrs in rows:
                        geom, mbg_attrs = geoms.pop(i, (None, ()))
                        results.append((geom, (*mbg_attrs, *attrs)))
                extend_records(results, records=records, config=config)
                executor(sql=insert_sql, data=records)
                records.clear()
                results.clear()
        else:
            geoms = next(query.grouped_geometries(), {})
            results = list(geoms.values())
            extend_records(results, records=records, config=config)
            executor(sql=insert_sql, data=records)
            records.clear()
    return query.target
# End minimum_bounding_geometry function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_MULTI)
@validate_target_feature_class()
@validate_overwrite_source()
def multipart_to_singlepart(source: 'FeatureClass', target: 'FeatureClass', *,
                            where_clause: str = '') -> 'FeatureClass':
    """
    MultiPart to Single Part

    Generates a feature class with single-part geometries by splitting
    multipart input features.  A column named ORIG_FID is added to the output
    feature class to track the original feature identifier.
    """
    parts = []
    records = []
    query = QueryMultiPartToSinglePart(
        source, target=target, where_clause=where_clause)
    insert_sql = query.insert
    config = query.geometry_config
    transformer = query.source_transformer
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          query.source.geopackage.connection as cin,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.select)
        while features := cursor.fetchmany(FETCH_SIZE):
            for geom, *attrs in features:
                parts.extend([(part.wkb, *attrs) for part in geom])
            insert_many_features(
                config, executor=executor, transformer=transformer,
                insert_sql=insert_sql, features=parts, records=records,
                filter_empty=True)
            parts.clear()
    return query.target
# End multipart_to_singlepart function


@validate_result()
@validate_source_feature_class(geometry_types=(ShapeType.point,))
@validate_target_feature_class()
@validate_field(GROUP_FIELDS, element_name=SOURCE)
@validate_sort_field(SORT_FIELDS_ARG, element_name=SOURCE)
@validate_str_enumeration(ATTRIBUTE_SOURCE, AttributeSource)
@validate_overwrite_source()
def points_to_line(source: 'FeatureClass', target: 'FeatureClass', *,
                   group_fields: FIELDS | FIELD_NAMES,
                   sort_fields: SORT_FIELDS = (),
                   close_line: bool = False, construct_continuous: bool = True,
                   attribute_source: AttributeSource = AttributeSource.NONE,
                   where_clause: str = '') -> 'FeatureClass':
    """
    Points to Line

    Create a line feature class from the points in a feature class based on
    specified grouping (one or more fields).  Optionally, sort the points by
    one or more fields.  Add attributes to the line features using the
    specified attribute source option.  Lines can be generated as segments
    (two point) or continuous and be closed or open.

    """
    group_fields: FIELDS
    if attribute_source == AttributeSource.START:
        cls = QueryPointsToLineStart
    elif attribute_source == AttributeSource.END:
        cls = QueryPointsToLineEnd
    elif attribute_source == AttributeSource.BOTH:
        cls = QueryPointsToLineBoth
    else:
        cls = QueryPointsToLineNone
    query = cls(source, target=target, group_fields=group_fields,
                sort_fields=sort_fields, close_line=close_line,
                is_continuous=construct_continuous, where_clause=where_clause)
    records = []
    insert_sql = query.insert
    config = query.geometry_config
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        for results in query.line_features():
            extend_records(results, records=records, config=config)
            executor(sql=insert_sql, data=records)
            records.clear()
    return query.target
# End points_to_line function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_POLYGONS)
@validate_target_feature_class()
@validate_overwrite_source()
def polygon_to_line(source: 'FeatureClass', target: 'FeatureClass', *,
                    where_clause: str = '') -> 'FeatureClass':
    """
    Polygon to Line

    Create a line feature class from the rings of polygon features.
    """
    lines = []
    records = []
    query = QueryPolygonToLine(source, target=target, where_clause=where_clause)
    cls = query.line_class
    insert_sql = query.insert
    getter = query.polygon_getter
    config = query.geometry_config
    transformer = query.source_transformer
    srs_id = query.source.spatial_reference_system.srs_id
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          query.source.geopackage.connection as cin,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.select)
        while features := cursor.fetchmany(FETCH_SIZE):
            if not (features := filter_features(features)):
                continue
            for geom, *attrs in features:
                for poly in getter(geom):
                    lines.extend([
                        (cls(ring.coordinates, srs_id=srs_id).wkb, *attrs)
                        for ring in poly if len(ring.coordinates) >= 2])
            insert_many_features(
                config, executor=executor, transformer=transformer,
                insert_sql=insert_sql, features=lines, records=records)
            lines.clear()
    return query.target
# End polygon_to_line function


@validate_result()
@validate_source_feature_class()
def repair_geometry(source: 'FeatureClass', drop_empty: bool = False,
                    where_clause: str = '') -> 'FeatureClass':
    """
    Repair Geometry

    Repairs geometries in a feature class.  The repairs perform very based
    on the geometry type.  The repairs performed:

    * EMPTY: drops empty features (if drop_empty=True), sets to empty otherwise
    * EMPTY_POINT: removes empty points (i.e., XY values are NaN), removing
      points may cause emptiness in rings, parts, and / or geometries
    * EMPTY_PART: removes empty parts from multipart geometries
    * EMPTY_RING: checks if any ring in a polygon geometry is empty
    * POINT_COUNT: applies to lines and polygons, lines must have at least 2
      points and polygons 3 points, fixes are attempted, but bad point count
      will likely result in an empty geometry.
    * UNCLOSED: ensures polygon rings are closed
    * ORIENTATION: corrects the orientation for rings in a polygon
    * SELF_INTERSECTION: fixes self-intersections as best as possible, this
      is best handled as a manual edit
    * OUTSIDE_RING: fixes this configuration as best as possible, this
      is best handled as a manual edit
    * OVERLAP_RING: fixes overlaps as best as possible, this is best handled
      as a manual edit
    * EXTENT: updates the feature class extent to match the geometry extent
    """
    with QueryRepairGeometry(source, where_clause=where_clause) as query:
        # noinspection bad-context-manager
        with (query.source.geopackage.connection as cin,
              ExecuteMany(connection=cin, table=query.target) as executor):
            updates, identifiers = repair_feature_class_geometry(
                query.source, drop_empty=drop_empty,
                where_clause=where_clause)
            if drop_empty:
                cin.executemany(query.insert_identifiers, identifiers)
                cin.execute(query.drop_empty)
                cin.execute(query.truncate)
            executor(sql=query.insert, data=updates)
            cin.execute(query.update)
            query.source.extent = get_extent(query.source)
    return query.source
# End repair_geometry function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_LINES)
@validate_operator_feature_class(geometry_types=GEOM_TYPE_POINTS)
@validate_target_feature_class()
@validate_linear_unit(DISTANCE_ARG, feature_class_name=SOURCE,
                      as_number=True, is_optional=True)
@validate_xy_tolerance()
@validate_supported_crs(SOURCE, OPERATOR)
@validate_overwrite_input(TARGET, SOURCE, OPERATOR)
def split_line_at_point(source: 'FeatureClass', operator: 'FeatureClass',
                        target: 'FeatureClass', *,
                        distance: UNIT_INPUT | None = None,
                        where_clause: str = '',
                        xy_tolerance: XY_TOL = None) -> 'FeatureClass':
    """
    Split Line at Point

    Split line features based on intersection and/or distance to point features.
    When distance is specified all the points within that distance from a line
    are used to split the line.  When distance is not specified (e.g. None)
    only the closest point to each line is used.  When distance is 0 then only
    the points that intersect the line are used.
    """
    records = []
    distance: NUMBER
    query = QuerySplitLineAtPoint(
        source, operator=operator, target=target, distance=distance,
        where_clause=where_clause, xy_tolerance=xy_tolerance)
    insert_sql = query.insert
    config = query.geometry_config
    # noinspection bad-context-manager
    with (query.source.geopackage.connection as cin,
          query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.select)
        while features := cursor.fetchmany(FETCH_SIZE):
            results = query.split_lines(features)
            extend_records(results, records=records, config=config)
            executor(sql=insert_sql, data=records)
            records.clear()
    return query.target
# End split_line_at_point function


@validate_result()
@validate_source_feature_class(geometry_types=(
        *GEOM_TYPE_LINES, *GEOM_TYPE_POLYGONS))
@validate_target_feature_class()
@validate_overwrite_source()
def split_line_at_vertices(source: 'FeatureClass', target: 'FeatureClass', *,
                           where_clause: str = '') -> 'FeatureClass':
    """
    Split Line at Vertices

    Create a feature class by splitting line or polygon features into line
    segments at each vertice.
    """
    records = []
    query = QuerySplitLineAtVertices(
        source, target=target, where_clause=where_clause)
    insert_sql = query.insert
    getter = query.segment_getter
    config = query.geometry_config
    transformer = query.source_transformer
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          query.source.geopackage.connection as cin,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.select)
        while features := cursor.fetchmany(FETCH_SIZE):
            if not (features := filter_features(features)):
                continue
            lines = []
            for geom, fid, *attrs in features:
                lines.extend([(*rec, *attrs) for rec in getter([(geom, fid)])])
            lines = [(g.wkb, *attrs) for g, *attrs in lines]
            insert_many_features(
                config, executor=executor, transformer=transformer,
                insert_sql=insert_sql, features=lines, records=records)
    return query.target
# End split_line_at_vertices function


@validate_result()
@validate_source_element()
@validate_target_feature_class()
@validate_source_numeric_field(X_FIELD)
@validate_source_numeric_field(Y_FIELD)
@validate_source_numeric_field(MAJOR_FIELD)
@validate_source_numeric_field(MINOR_FIELD)
@validate_str_enumeration(DISTANCE_UNIT, LengthUnit)
@validate_source_numeric_field(BEARING_FIELD)
@validate_str_enumeration(BEARING_UNIT, AngleUnit)
@validate_coordinate_system(COORDINATE_SYSTEM)
@validate_str_enumeration(BUFFER_TYPE, BufferTypeOption)
@validate_str_enumeration(GEOMETRY_TYPE, EllipseGeometryType)
@validate_range(RESOLUTION, default=32, min_value=8, max_value=256, type_=int)
@validate_overwrite_source()
def table_to_ellipse(source: ELEMENT, target: 'FeatureClass', *,
                     x_field: Field | str, y_field: Field | str,
                     major_field: Field | str, minor_field: Field | str,
                     distance_unit: LengthUnit,
                     bearing_field: Field | str, bearing_unit: AngleUnit,
                     coordinate_system: CRS | SpatialReferenceSystem,
                     buffer_type: BufferTypeOption = BufferTypeOption.PLANAR,
                     geometry_type: EllipseGeometryType = (
                             EllipseGeometryType.LINE),
                     resolution: int = 32,
                     where_clause: str = '') -> 'FeatureClass':
    """
    Table to Ellipse

    Create a feature class containing ellipse geometries as defined by
    the input parameters of center X and center Y, semi major and semi minor
    axes, and bearing angle.  The PLANAR option is only available when the
    coordinate system is a projected coordinate system.
    """
    crs = get_crs_from_source(coordinate_system)
    if buffer_type == BufferTypeOption.PLANAR:
        if not crs.is_projected:
            raise CoordinateSystemNotSupportedError(
                'coordinate system must be projected for PLANAR option')
    # noinspection bad-assignment
    fields: FIELDS = x_field, y_field, major_field, minor_field, bearing_field
    query = QueryTableToEllipse(
        source, target=target, fields=fields, distance_unit=distance_unit,
        bearing_unit=bearing_unit, buffer_type=buffer_type,
        coordinate_system=crs, geometry_type=geometry_type,
        resolution=resolution, where_clause=where_clause)
    records = []
    insert_sql = query.insert
    config = query.geometry_config
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        for features in query.build_features():
            insert_many_features(
                config, executor=executor, transformer=None, filter_empty=True,
                insert_sql=insert_sql, features=features, records=records)
    return query.target
# End table_to_ellipse function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_LINES)
@validate_target_feature_class()
@validate_field(GROUP_FIELDS, element_name=SOURCE)
@validate_statistic_field(STATISTICS, element_name=SOURCE)
@validate_xy_tolerance()
@validate_overwrite_source()
def unsplit_line(source: 'FeatureClass', target: 'FeatureClass',
                 group_fields: FIELDS | FIELD_NAMES, *,
                 statistics: STATS_FIELDS | None = None,
                 as_multi_part: bool = True, where_clause: str = '',
                 xy_tolerance: XY_TOL = None) -> 'FeatureClass':
    """
    Unsplit Line

    Join line features that have coincident end points.  Optionally perform
    the operation within a group of lines based one or more group fields.
    Optionally generate statistics for attributes.  The as_multi_part option
    controls whether the output is a single-part or multipart feature class.
    """
    records = []
    group_fields: FIELDS
    statistics: STATS_FIELDS
    with QueryUnsplitLine(source, target=target, fields=group_fields,
                          statistics=statistics, as_multi_part=as_multi_part,
                          where_clause=where_clause,
                          xy_tolerance=xy_tolerance) as query:
        insert_sql = query.insert
        config = query.geometry_config
        # noinspection bad-context-manager
        with (query.source.geopackage.connection as cin,
              query.target.geopackage.connection as cout,
              ExecuteMany(connection=cout, table=query.target) as executor):
            cursor = cin.execute(query.select)
            for geoms in query.dissolved_geometries():
                rows = cursor.fetchmany(FETCH_SIZE)
                results = [(geoms.pop(i, None), attrs) for i, *attrs in rows]
                extend_records(results, records=records, config=config)
                executor(sql=insert_sql, data=records)
                records.clear()
    return query.target
# End unsplit_line function


@validate_result()
@validate_source_element()
@validate_target_feature_class()
@validate_coordinate_system(COORDINATE_SYSTEM)
@validate_source_numeric_field(X_FIELD)
@validate_source_numeric_field(Y_FIELD)
@validate_source_numeric_field(Z_FIELD, is_optional=True)
@validate_source_numeric_field(M_FIELD, is_optional=True)
@validate_overwrite_source()
def xy_table_to_point(source: ELEMENT, target: 'FeatureClass',
                      coordinate_system: CRS | SpatialReferenceSystem, *,
                      x_field: Field | str, y_field: Field | str,
                      z_field: OPT_FIELD_STR = None,
                      m_field: OPT_FIELD_STR = None,
                      where_clause: str = '') -> 'FeatureClass':
    """
    XY Table to Point

    Converts a table with XY coordinates into a point feature class.  Optionally
    allows for Z and / or M values to be added to each point.  The input fields
    for XY (and Z / M) must be numeric, fields from the input table will be
    added to the output feature class.

    The output feature class will be in the specified coordinate reference
    system or will be transformed from the specified coordinate reference
    into the analysis settings output coordinate reference system.
    """
    records = []
    fields = x_field, y_field, z_field, m_field
    # noinspection bad-argument-type
    query = QueryXYTablePoint(
        source, target=target, fields=fields,
        coordinate_system=coordinate_system, where_clause=where_clause)
    cls = query.point_class
    insert_sql = query.insert
    getter = query.item_getter
    extent = query.filter_extent
    config = query.geometry_config
    transformer = query.source_transformer
    srs_id = query.target.spatial_reference_system.srs_id
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          query.source.geopackage.connection as cin,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.select)
        while rows := cursor.fetchmany(FETCH_SIZE):
            features = [(cls.from_tuple(getter(row), srs_id=srs_id).wkb, *row)
                        for row in rows]
            insert_many_features(
                config, executor=executor, transformer=transformer,
                insert_sql=insert_sql, features=features, records=records,
                extent=extent, filter_empty=True)
    return query.target
# End xy_table_to_point function


@validate_result()
@validate_source_element()
@validate_target_feature_class()
@validate_coordinate_system(COORDINATE_SYSTEM)
@validate_source_numeric_field(START_X_FIELD)
@validate_source_numeric_field(START_Y_FIELD)
@validate_source_numeric_field(END_X_FIELD)
@validate_source_numeric_field(END_Y_FIELD)
@validate_str_enumeration(LINE_TYPE, LineTypeOption)
@validate_range(POINT_COUNT, default=9, max_value=1000, type_=int)
@validate_overwrite_source()
def xy_to_line(source: ELEMENT, target: 'FeatureClass',
               coordinate_system: CRS | SpatialReferenceSystem, *,
               start_x_field: Field | str, start_y_field: Field | str,
               end_x_field: Field | str, end_y_field: Field | str,
               line_type: LineTypeOption = LineTypeOption.GEODESIC,
               point_count: int = 9, where_clause: str = '') -> 'FeatureClass':
    """
    XY to Line

    Converts a table with Start XY and End XY coordinates into a line feature
    class.  The input fields for XY must be numeric, fields from the input
    table will be added to the output feature class.  The output feature
    class will be in the specified coordinate reference system.

    The line type option determines the type of line that is created.  The
    point count specifies the number of additional points to be created
    along the line in addition to the start and end points.
    """
    records = []
    fields: tuple[Field, Field, Field, Field]
    # noinspection bad-assignment
    fields = start_x_field, start_y_field, end_x_field, end_y_field
    query = QueryXYTableLine(
        source, target=target, fields=fields,
        coordinate_system=coordinate_system, where_clause=where_clause)
    insert_sql = query.insert
    getter = query.item_getter
    config = query.geometry_config
    srs_id = query.target.spatial_reference_system.srs_id
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          query.source.geopackage.connection as cin,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.select)
        while rows := cursor.fetchmany(FETCH_SIZE):
            lines = _build_lines_factory(
                coords=[getter(row) for row in rows],
                crs=get_crs_from_source(coordinate_system),
                srs_id=srs_id, line_type=line_type, point_count=point_count)
            features = [(line.wkb, *row) for line, row in zip(lines, rows)]
            insert_many_features(
                config, executor=executor, transformer=None, filter_empty=True,
                insert_sql=insert_sql, features=features, records=records)
    return query.target
# End xy_to_line function


explode: Callable[['FeatureClass', 'FeatureClass', str], 'FeatureClass'] = multipart_to_singlepart
xy_table_to_line: Callable[[ELEMENT, 'FeatureClass', CRS | SpatialReferenceSystem,
                            Field | str, Field | str, Field | str, Field | str,
                            LineTypeOption, int, str], 'FeatureClass'] = xy_to_line


if __name__ == '__main__':  # pragma: no cover
    pass
