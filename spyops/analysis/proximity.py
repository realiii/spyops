# -*- coding: utf-8 -*-
"""
Proximity
"""


from typing import TYPE_CHECKING

from fudgeo.constant import FETCH_SIZE
from fudgeo.context import ExecuteMany

from spyops.geometry.format import to_shapely
from spyops.geometry.proximity import build_voronoi
from spyops.query.analysis.proximity import (
    QueryBufferDissolveAll, QueryBufferDissolveList, QueryBufferDissolveNone,
    QueryCreateThiessenPolygons, QueryGenerateNearTable,
    QueryGenerateOriginDestinationLinks, QueryMultipleBuffer, QueryNear)
from spyops.shared.enumeration import (
    BufferTypeOption, DissolveOption, EndOption, SearchRadiusOption, SideOption)
from spyops.shared.field import GEOM_TYPE_POINTS, TEXT_AND_NUMBERS
from spyops.shared.hint import (
    DISTANCE, FEATURE_CLASSES, FIELDS, FIELD_NAMES, OPT_FIELD, OPT_FIELD_STR,
    RADIUS, UNIT, XY_TOL)
from spyops.shared.keywords import (
    BUFFER_TYPE, CLOSEST_COUNT, DISSOLVE_OPTION, DISTANCES, DISTANCE_ARG,
    DISTANCE_UNIT, END_OPTION, GROUP_FIELDS, LENGTH_UNIT, OPERATOR,
    OPERATOR_FIELD, SEARCH_RADIUS, RESOLUTION, SEARCH_OPTION, SIDE_OPTION,
    SOURCE, SOURCE_FIELD, TARGET)
from spyops.shared.records import extend_records
from spyops.unit.enumeration import DistanceUnit, LengthUnit
from spyops.validation import (
    validate_dissolve_option, validate_distance, validate_feature_classes,
    validate_field, validate_linear_unit, validate_operator_feature_class,
    validate_overwrite_input, validate_overwrite_source, validate_range,
    validate_result, validate_side_option, validate_source_feature_class,
    validate_str_enumeration, validate_supported_crs,
    validate_target_feature_class, validate_target_table, validate_values,
    validate_xy_tolerance)


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass, Table


__all__ = [
    'buffer',
    'create_thiessen_polygons',
    'generate_near_table',
    'generate_origin_destination_links',
    'multiple_buffer',
    'near',
]


@validate_result()
@validate_source_feature_class()
@validate_target_feature_class()
@validate_distance(DISTANCE_ARG, element_name=SOURCE)
@validate_str_enumeration(BUFFER_TYPE, BufferTypeOption)
@validate_str_enumeration(DISSOLVE_OPTION, DissolveOption)
@validate_field(GROUP_FIELDS, element_name=SOURCE, is_optional=True)
@validate_dissolve_option(DISSOLVE_OPTION, GROUP_FIELDS)
@validate_side_option(SIDE_OPTION, SOURCE)
@validate_str_enumeration(END_OPTION, EndOption)
@validate_range(RESOLUTION, default=32, min_value=8, max_value=256, type_=int)
@validate_xy_tolerance()
@validate_overwrite_source()
def buffer(source: 'FeatureClass', target: 'FeatureClass', distance: DISTANCE,
           *, buffer_type: BufferTypeOption = BufferTypeOption.PLANAR,
           dissolve_option: DissolveOption = DissolveOption.NONE,
           group_fields: FIELDS | FIELD_NAMES = (),
           side_option: SideOption = SideOption.FULL,
           end_option: EndOption = EndOption.ROUND,
           resolution: int = 32, where_clause: str = '',
           xy_tolerance: XY_TOL = None) -> 'FeatureClass':
    """
    Buffer

    Create polygons that are a specified distance around the input features.

    All geometry types are supported.  However, not all options apply to or
    are useful on all geometry types.

    The output will not have Z or M values unless the OUTPUT_Z_OPTION or
    OUTPUT_M_OPTION environment variables are set.
    """
    records = []
    kwargs = dict(source=source, target=target, distance=distance,
                  buffer_type=buffer_type, fields=group_fields,
                  side_option=side_option, end_option=end_option,
                  resolution=resolution, where_clause=where_clause,
                  xy_tolerance=xy_tolerance)
    if dissolve_option == DissolveOption.NONE:
        query = QueryBufferDissolveNone(**kwargs)
    elif dissolve_option == DissolveOption.LIST:
        query = QueryBufferDissolveList(**kwargs)
    else:
        query = QueryBufferDissolveAll(**kwargs)
    insert_sql = query.insert
    config = query.geometry_config
    # noinspection bad-context-manager
    with (query.source.geopackage.connection as cin,
          query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        if dissolve_option in (DissolveOption.NONE, DissolveOption.LIST):
            cursor = cin.execute(query.select)
            while rows := cursor.fetchmany(FETCH_SIZE):
                geoms = next(query.dissolved_geometries(), {})
                results = [(geoms.pop(i, None), attrs) for i, *attrs in rows]
                extend_records(results, records=records, config=config)
                executor(sql=insert_sql, data=records)
                records.clear()
        else:
            geoms = next(query.dissolved_geometries(), {})
            results = [(g, ()) for g in geoms.values()]
            extend_records(results, records=records, config=config)
            executor(sql=insert_sql, data=records)
            records.clear()
    query.show_warning()
    return query.target
# End buffer function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_POINTS)
@validate_target_feature_class()
@validate_xy_tolerance()
@validate_overwrite_source()
def create_thiessen_polygons(source: 'FeatureClass', target: 'FeatureClass',
                             include_attributes: bool = False, *,
                             where_clause: str = '',
                             xy_tolerance: XY_TOL = None) -> 'FeatureClass':
    """
    Create Thiessen Polygons

    Create a feature class containing Thiessen polygons (aka Voronoi diagram)
    based on a point feature class input.
    """
    records = []
    query = QueryCreateThiessenPolygons(
        source=source, target=target, include_attributes=include_attributes,
        where_clause=where_clause, xy_tolerance=xy_tolerance)
    # noinspection bad-context-manager
    with (query.source.geopackage.connection as cin,
          query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.select)
        features = cursor.fetchall()
        features, geometries = to_shapely(
            features, transformer=query.source_transformer, filter_empty=True)
        if not features:
            return query.target
        ids = [fid for _, fid, *_ in features]
        polygons, xref = build_voronoi(
            geometries, ids, grid_size=query.grid_size, extent=query.extent)
        if query.source.is_multi_part:
            results = []
            for _, *attrs in features:
                fid, *_ = attrs
                results.extend([(polygons[i], attrs) for i in xref[fid]])
        else:
            polygon_ids = [xref.get(fid, [None])[0] for fid in ids]
            results = [(polygons[i], attrs)
                       for i, (_, *attrs) in zip(polygon_ids, features)
                       if i is not None]
        extend_records(results, records=records, config=query.geometry_config)
        executor(sql=query.insert, data=records)
        records.clear()
    return query.target
# End create_thiessen_polygons function


@validate_result()
@validate_source_feature_class()
@validate_feature_classes(OPERATOR)
@validate_target_table()
@validate_range(CLOSEST_COUNT, default=1, min_value=1,
                is_optional=True, type_=int)
@validate_linear_unit(SEARCH_RADIUS, feature_class_name=SOURCE,
                      is_optional=True)
@validate_str_enumeration(SEARCH_OPTION, SearchRadiusOption)
@validate_str_enumeration(LENGTH_UNIT, LengthUnit)
@validate_supported_crs(SOURCE, OPERATOR)
@validate_overwrite_input(TARGET, SOURCE, OPERATOR)
def generate_near_table(source: 'FeatureClass', operator: FEATURE_CLASSES,
                        target: 'Table', *, closest_count: int | None = 1,
                        search_radius: RADIUS | None = None,
                        search_option: SearchRadiusOption = (
                                SearchRadiusOption.PLANAR),
                        length_unit: LengthUnit = LengthUnit.METERS,
                        where_clause: str = '') -> 'Table':
    """
    Generate Near Table

    Creates a table of proximity attributes measuring from the source feature
    class to the operator feature classes.  Table includes source feature
    identifier and operator feature identifiers, feature class name, coordinates
    of the nearest point on the feature, the distance to the feature, and
    the angle to the feature.

    Default is to return only the nearest operator feature for each source
    feature (e.g. closest_count=1).  Set closest_count=None to return all
    operator features within the search radius or use another number to
    return a subset of operator features within the search radius (e.g.
    closest_count=5 will return the 5 nearest operator features).
    """
    search_radius: UNIT | None
    query = QueryGenerateNearTable(
        source, operator=operator, target=target,
        closest_count=closest_count, search_radius=search_radius,
        search_option=search_option, length_unit=length_unit,
        where_clause=where_clause)
    # noinspection bad-context-manager
    with query.target.geopackage.connection as cout:
        for records in query.find_nearest():
            cout.executemany(query.insert, records)
    return query.target
# End generate_near_table function


@validate_result()
@validate_source_feature_class()
@validate_operator_feature_class()
@validate_target_feature_class()
@validate_field(SOURCE_FIELD, element_name=SOURCE, single=True,
                is_optional=True, data_types=TEXT_AND_NUMBERS)
@validate_field(OPERATOR_FIELD, element_name=SOURCE, single=True,
                is_optional=True, data_types=TEXT_AND_NUMBERS)
@validate_range(CLOSEST_COUNT, default=1, min_value=1,
                is_optional=True, type_=int)
@validate_linear_unit(SEARCH_RADIUS, feature_class_name=SOURCE,
                      is_optional=True)
@validate_str_enumeration(SEARCH_OPTION, SearchRadiusOption)
@validate_str_enumeration(LENGTH_UNIT, LengthUnit)
@validate_supported_crs(SOURCE, OPERATOR)
@validate_overwrite_input(TARGET, SOURCE, OPERATOR)
def generate_origin_destination_links(
        source: 'FeatureClass', operator: 'FeatureClass',
        target: 'FeatureClass', *, source_field: OPT_FIELD_STR = None,
        operator_field: OPT_FIELD_STR = None, closest_count: int | None = 1,
        search_radius: RADIUS | None = None,
        search_option: SearchRadiusOption = SearchRadiusOption.PLANAR,
        length_unit: LengthUnit = LengthUnit.METERS,
        where_clause: str = '') -> 'FeatureClass':
    """
    Generate Origin-Destination Links

    Creates a line feature class connecting source and operator features
    based on proximity.  The line feature class contains proximity attributes
    measuring from the source feature class to the operator feature class and
    includes source feature identifier and operator feature identifier,
    feature class name, coordinates of the nearest point on the feature,
    the distance to the feature, and the angle to the feature.

    Default is to return only the nearest operator feature for each source
    feature (e.g. closest_count=1).  Set closest_count=None to return all
    operator features within the search radius or use another number to
    return a subset of operator features within the search radius (e.g.
    closest_count=5 will return the 5 nearest operator features).
    """
    search_radius: UNIT | None
    source_field: OPT_FIELD
    operator_field: OPT_FIELD
    query = QueryGenerateOriginDestinationLinks(
        source, operator=operator, target=target,
        source_field=source_field, operator_field=operator_field,
        closest_count=closest_count, search_radius=search_radius,
        search_option=search_option, length_unit=length_unit,
        where_clause=where_clause)
    # noinspection bad-context-manager
    with query.target.geopackage.connection as cout:
        for records in query.find_nearest():
            cout.executemany(query.insert, records)
    return query.target
# End generate_origin_destination_links function


@validate_result()
@validate_source_feature_class()
@validate_target_feature_class()
@validate_str_enumeration(DISTANCE_UNIT, DistanceUnit)
@validate_values(DISTANCES)
@validate_str_enumeration(BUFFER_TYPE, BufferTypeOption)
@validate_range(RESOLUTION, default=32, min_value=8, max_value=256, type_=int)
@validate_xy_tolerance()
@validate_overwrite_source()
def multiple_buffer(source: 'FeatureClass', target: 'FeatureClass',
                    distance_unit: DistanceUnit, distances: list[float], *,
                    buffer_type: BufferTypeOption = BufferTypeOption.PLANAR,
                    overlapping: bool = False, only_outside: bool = False,
                    field_name: str | None = DISTANCE_ARG,
                    resolution: int = 32, where_clause: str = '',
                    xy_tolerance: XY_TOL = None) -> 'FeatureClass':
    """
    Multiple Buffer

    Generate polygons around the input features using the input distances.  The
    polygons can be created as overlapping or non-overlapping.

    All geometry types are supported.  For polygon feature classes the input
    feature can be removed from the buffer by using the only outside option
    set to True.

    The output will not have Z or M values unless the OUTPUT_Z_OPTION or
    OUTPUT_M_OPTION environment variables are set.
    """
    records = []
    query = QueryMultipleBuffer(
        source=source, target=target, distance_unit=distance_unit,
        distances=distances, buffer_type=buffer_type, overlapping=overlapping,
        only_outside=only_outside, field_name=field_name, resolution=resolution,
        where_clause=where_clause, xy_tolerance=xy_tolerance)
    insert_sql = query.insert
    select_sql = query.select
    config = query.geometry_config
    # noinspection bad-context-manager
    with (query.source.geopackage.connection as cin,
          query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        if overlapping:
            for sub, update_sql in query:
                cursor = cin.execute(select_sql)
                while rows := cursor.fetchmany(FETCH_SIZE):
                    geoms = next(sub.dissolved_geometries(), {})
                    results = [(geoms.pop(i, None), attrs) for i, *attrs in rows]
                    extend_records(results, records=records, config=config)
                    executor(sql=insert_sql, data=records)
                    records.clear()
                    if update_sql:
                        cout.execute(update_sql)
        else:
            results = query.dissolved_geometries()
            extend_records(results, records=records, config=config)
            executor(sql=insert_sql, data=records)
            records.clear()
    return query.target
# End multiple_buffer function


@validate_result()
@validate_source_feature_class()
@validate_feature_classes(OPERATOR)
@validate_linear_unit(SEARCH_RADIUS, feature_class_name=SOURCE,
                      is_optional=True)
@validate_str_enumeration(SEARCH_OPTION, SearchRadiusOption)
@validate_str_enumeration(LENGTH_UNIT, LengthUnit)
@validate_supported_crs(SOURCE, OPERATOR)
def near(source: 'FeatureClass', operator: FEATURE_CLASSES, *,
         search_radius: RADIUS | None = None,
         search_option: SearchRadiusOption = SearchRadiusOption.PLANAR,
         length_unit: LengthUnit = LengthUnit.METERS,
         where_clause: str = '') -> 'FeatureClass':
    """
    Near

    Adds proximity attributes to a feature class that capture the nearest
    feature from another feature class along with coordinates of the nearest
    point on that feature, the distance to the feature, and the angle to
    the nearest feature.
    """
    search_radius: UNIT | None
    with QueryNear(source, operator=operator, search_radius=search_radius,
                   search_option=search_option, length_unit=length_unit,
                   where_clause=where_clause) as query:
        query_insert = query.insert
        # noinspection bad-context-manager
        with query.source.geopackage.connection as cin:
            for records in query.find_nearest():
                cin.executemany(query_insert, records)
            cin.execute(query.update)
    return query.target
# End near function


if __name__ == '__main__':  # pragma: no cover
    pass
