# -*- coding: utf-8 -*-
"""
Generalization Data Management
"""


from typing import TYPE_CHECKING

from fudgeo.constant import FETCH_SIZE
from fudgeo.context import ExecuteMany

from spyops.geometry.format import to_shapely
from spyops.query.management.generalization import (
    QueryDissolve, QueryEliminate, QueryEliminatePolygonPart)
from spyops.shared.enumeration import (
    EliminateConditionOption, EliminateMergeOption)
from spyops.shared.field import GEOM_TYPE_POLYGONS
from spyops.shared.hint import FIELDS, FIELD_NAMES, STATS_FIELDS, XY_TOL
from spyops.shared.keywords import (
    AREA, CONDITION, GROUP_FIELDS, MERGE_OPTION, PERCENTAGE, SOURCE, STATISTICS)
from spyops.shared.records import extend_records
from spyops.unit.area import ArealUnit, SquareMetres
from spyops.validation import (
    validate_areal_unit, validate_field, validate_overwrite_source,
    validate_range, validate_result, validate_source_feature_class,
    validate_statistic_field, validate_str_enumeration,
    validate_target_feature_class, validate_xy_tolerance)


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass


__all__ = ['dissolve', 'eliminate', 'eliminate_polygon_part']


@validate_result()
@validate_source_feature_class()
@validate_target_feature_class()
@validate_field(GROUP_FIELDS, element_name=SOURCE)
@validate_statistic_field(STATISTICS, element_name=SOURCE)
@validate_xy_tolerance()
@validate_overwrite_source()
def dissolve(source: 'FeatureClass', target: 'FeatureClass',
             group_fields: FIELDS | FIELD_NAMES, *,
             statistics: STATS_FIELDS | None = None,
             as_multi_part: bool = True, where_clause: str = '',
             xy_tolerance: XY_TOL = None) -> 'FeatureClass':
    """
    Dissolve

    Aggregate features based on one or more group fields and optionally
    generate statistics for attributes.  The as_multi_part option controls
    whether the output is a single-part or multipart feature class.
    """
    records = []
    group_fields: FIELDS
    statistics: STATS_FIELDS
    with QueryDissolve(source, target=target, fields=group_fields,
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
# End dissolve function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_POLYGONS)
@validate_target_feature_class()
@validate_str_enumeration(MERGE_OPTION, EliminateMergeOption)
@validate_xy_tolerance()
@validate_overwrite_source()
def eliminate(source: 'FeatureClass', target: 'FeatureClass', expression: str,
              merge_option: EliminateMergeOption = (
                      EliminateMergeOption.LENGTH_LONGEST),
              where_clause: str = '', xy_tolerance: XY_TOL = None) \
        -> 'FeatureClass':
    """
    Eliminate

    Removes selected polygons by merging them with adjacent polygons. Polygons
    into which the selected polygons are merged is based on longest or shortest
    shared boundary length or largest / smallest area.  Polygon selection is
    based on the where clause provided by the expression argument
    (e.g. 'AREA < 20 AND FID IN (10, 11, 12, 13)')
    """
    records = []
    area: float
    query = QueryEliminate(
        source, target=target, expression=expression, merge_option=merge_option,
        where_clause=where_clause, xy_tolerance=xy_tolerance)
    insert_sql = query.insert
    config = query.geometry_config
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        results = query.combine_features()
        extend_records(results, records=records, config=config)
        executor(sql=insert_sql, data=records)
        records.clear()
    return query.target
# End eliminate function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_POLYGONS)
@validate_target_feature_class()
@validate_str_enumeration(CONDITION, EliminateConditionOption)
@validate_areal_unit(
    AREA, feature_class_name=SOURCE, as_number=True, to_metres=True)
@validate_range(PERCENTAGE, default=0, max_value=100)
@validate_overwrite_source()
def eliminate_polygon_part(source: 'FeatureClass', target: 'FeatureClass',
                           condition: EliminateConditionOption = (
                                   EliminateConditionOption.AREA),
                           area: ArealUnit | str = SquareMetres(0),
                           percentage: float = 0.,
                           contained_only: bool = True,
                           where_clause: str = '') -> 'FeatureClass':
    """
    Eliminate Polygon Part

    Removes parts of polygons smaller than an absolute area, percentage area,
    absolute and percentage area, or absolute or percentage area.  When
    contained_only is False and the source polygons are multipart then any
    polygon in multipart may be removed.
    """
    records = []
    area: float
    query = QueryEliminatePolygonPart(
        source, target=target, condition=condition, area=area,
        percentage=percentage, contained_only=contained_only,
        where_clause=where_clause)
    insert_sql = query.insert
    eliminator = query.eliminator
    config = query.geometry_config
    transformer = query.source_transformer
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
            geoms = eliminator(geometries)
            results = [(geom, attrs)
                       for geom, (_, *attrs) in zip(geoms, features)]
            extend_records(results, records=records, config=config)
            executor(sql=insert_sql, data=records)
            records.clear()
    return query.target
# End eliminate_polygon_part function


if __name__ == '__main__':  # pragma: no cover
    pass
