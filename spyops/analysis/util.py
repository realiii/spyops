# -*- coding: utf-8 -*-
"""
Internal functions for analysis package
"""


from collections import defaultdict
from typing import Callable, TYPE_CHECKING, Union

from fudgeo import FeatureClass, Field, MemoryGeoPackage, Table
from fudgeo.constant import FETCH_SIZE
from fudgeo.context import ExecuteMany
from fudgeo.enumeration import FieldType, ShapeType
from numpy import concatenate
from shapely import STRtree, difference

from spyops.crs.util import get_crs_from_source
from spyops.environment import ANALYSIS_SETTINGS
from spyops.environment.context import Swap
from spyops.environment.core import zm_config
from spyops.environment.enumeration import OutputMOption, OutputZOption, Setting
from spyops.geometry.config import geometry_config
from spyops.geometry.convert import get_geometry_converters
from spyops.geometry.format import to_shapely
from spyops.geometry.multi import build_multi
from spyops.geometry.validate import get_validated_geometries
from spyops.geometry.wa.sp import set_precision
from spyops.query.analysis.extract import (
    QueryClip, QuerySplitByAttributesFeatureClass, QuerySplitByAttributesTable)
from spyops.query.analysis.statistics import (
    QueryTabulateIntersectionSummarizeWithin)
from spyops.query.analysis.overlay import (
    QuerySymmetricalDifferenceClassic, QuerySymmetricalDifferencePairwise,
    QueryUnionClassic, QueryUnionPairwise)
from spyops.shared.constant import EMPTY, UNDERSCORE
from spyops.shared.element import copy_element
from spyops.shared.enumeration import (
    AlgorithmOption, AttributeOption, GeometryAttribute, OutputTypeOption)
from spyops.shared.hint import (
    ELEMENT, FIELDS, GPKG, GRID_SIZE, OPT_FIELD, STATS_FIELDS, XY_TOL)
from spyops.shared.records import bulk_features, bulk_records, extend_records
from spyops.shared.sql import SQL_NO_ID
from spyops.shared.stats import Count
from spyops.shared.util import (
    element_names, make_unique_name, make_valid_table_name)
from spyops.unit.enumeration import AreaUnit, LengthUnit


if TYPE_CHECKING:  # pragma: no cover
    from numpy import ndarray
    from spyops.geometry.config import GeometryConfig
    from spyops.query.analysis.overlay import (
        QueryIntersectClassic, QueryIntersectPairwise)


type QUERY_INT = Union[QueryIntersectClassic, QueryIntersectPairwise]
type QUERY_SYM = Union[
    QuerySymmetricalDifferenceClassic, QuerySymmetricalDifferencePairwise]


def _clip(*, source: FeatureClass, operator: FeatureClass,
          target: FeatureClass, where_clause: str,
          xy_tolerance: XY_TOL) -> FeatureClass:
    """
    Internal Clip
    """
    query = QueryClip(source=source, target=target, operator=operator,
                      where_clause=where_clause, xy_tolerance=xy_tolerance)
    if not query.has_intersection:
        return query.target_empty
    records = []
    geometry = query.geometry
    insert_sql = query.insert
    grid_size = query.grid_size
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
            # noinspection unresolved-references
            intersects = geometry.intersects(geometries)
            if not intersects.any():
                continue
            keepers = [f for f, has_intersection in zip(features, intersects)
                       if has_intersection]
            # noinspection unresolved-references
            geoms = geometry.intersection(
                geometries[intersects], grid_size=grid_size)
            results = [(g, attrs) for g, (_, *attrs) in zip(geoms, keepers)]
            extend_records(results, records=records, config=config)
            executor(sql=insert_sql, data=records)
            records.clear()
    return query.target
# End _clip function


def _split_by_attributes(*, source: ELEMENT, group_fields: FIELDS,
                         geopackage: GPKG, ignore_zm_settings: bool,
                         where_clause: str) \
        -> dict[tuple, ELEMENT]:
    """
    Internal Split by Attributes
    """
    elements = {}
    if is_feature_class := isinstance(source, FeatureClass):
        cls = FeatureClass
        query_cls = QuerySplitByAttributesFeatureClass
    else:
        cls = Table
        query_cls = QuerySplitByAttributesTable
    # noinspection bad-argument-type
    query = query_cls(element=source, fields=group_fields,
                      where_clause=where_clause)
    target_names = element_names(geopackage)
    query_select = query.select
    query_insert = query.insert
    source_name = query.source.name
    if ignore_zm_settings:
        z_option = OutputZOption.SAME
        m_option = OutputMOption.SAME
    else:
        z_option = ANALYSIS_SETTINGS.output_z_option
        m_option = ANALYSIS_SETTINGS.output_m_option
    # noinspection bad-context-manager
    with (geopackage.connection as cout,
          query.source.geopackage.connection as cin,
          Swap(Setting.OUTPUT_Z_OPTION, z_option),
          Swap(Setting.OUTPUT_M_OPTION, m_option)):
        if is_feature_class:
            source: FeatureClass
            is_different = zm_config(source).is_different
        else:
            is_different = False
        transformer = getattr(query, 'source_transformer', None)
        cursor = cin.execute(query.groups)
        groups = cursor.fetchall()
        for i, *group in groups:
            name = UNDERSCORE.join([str(g).strip() for g in group])
            name = make_valid_table_name(name, prefix=source_name)
            name = make_unique_name(name, names=target_names)
            element = copy_element(
                source=source, where_clause=SQL_NO_ID,
                target=cls(geopackage=geopackage, name=name))
            elements[tuple(group)] = element
            cursor = cin.execute(query_select, (i,))
            insert_sql = query_insert.format(element.escaped_name)
            with ExecuteMany(connection=cout, table=element) as executor:
                if is_feature_class:
                    element: FeatureClass
                    config = geometry_config(element, cast_geom=is_different)
                    bulk_features(
                        cursor, config=config, executor=executor,
                        transformer=transformer, insert_sql=insert_sql)
                else:
                    while records := cursor.fetchmany(FETCH_SIZE):
                        executor(sql=insert_sql, data=records)
    return elements
# End _split_by_attributes function


def _difference(*, source: FeatureClass, source_transformer: Callable | None,
                select_sql: str, insert_sql: str,
                overlay_geoms: 'ndarray', overlay_transformer: Callable | None,
                target: FeatureClass, config: 'GeometryConfig',
                grid_size: GRID_SIZE) -> None:
    """
    Internal Difference
    """
    records = []
    tree = STRtree(overlay_geoms)
    # noinspection bad-context-manager
    with (target.geopackage.connection as cout,
          source.geopackage.connection as cin,
          ExecuteMany(connection=cout, table=target) as executor):
        cursor = cin.execute(select_sql)
        while features := cursor.fetchmany(FETCH_SIZE):
            features, geometries = to_shapely(
                features, transformer=source_transformer, filter_empty=True)
            if not features:
                continue
            intersects = tree.query(geometries, predicate='intersects')
            if not len(intersects):
                results = [(g, attr) for g, (_, *attr) in
                           zip(geometries, features)]
                extend_records(results, records=records, config=config)
                executor(sql=insert_sql, data=records)
                records.clear()
                continue
            change_indexes, indexes = intersects
            change_indexes = set(change_indexes)
            keeper_indexes = list(set(range(len(geometries))) - change_indexes)
            keepers = [features[i] for i in keeper_indexes]
            geoms = geometries[keeper_indexes]
            if grid_size is not None:
                geoms = set_precision(geoms, grid_size=grid_size)
            results = [(geom, attrs) for geom, (_, *attrs) in
                       zip(geoms, keepers)]
            extend_records(results, records=records, config=config)

            overlay = build_multi(
                overlay_geoms[list(set(indexes))],
                transformer=overlay_transformer, select_sql=None)
            change_indexes = list(change_indexes)
            changers = [features[i] for i in change_indexes]
            differences = difference(
                geometries[change_indexes], overlay, grid_size=grid_size)
            results = [(geom, attrs) for geom, (_, *attrs) in
                       zip(differences, changers)]
            extend_records(results, records=records, config=config)

            executor(sql=insert_sql, data=records)
            records.clear()
# End _difference function


def _symmetrical_difference(*, source: FeatureClass, operator: FeatureClass,
                            target: FeatureClass,
                            algorithm_option: AlgorithmOption,
                            attribute_option: AttributeOption,
                            xy_tolerance: XY_TOL,
                            only_source: bool = False) -> QUERY_SYM:
    """
    Internal Symmetrical Difference
    """
    if algorithm_option == AlgorithmOption.CLASSIC:
        cls = QuerySymmetricalDifferenceClassic
    else:
        cls = QuerySymmetricalDifferencePairwise
    query = cls(source=source, target=target, operator=operator,
                attribute_option=attribute_option, where_clause=EMPTY,
                xy_tolerance=xy_tolerance)
    geoms = get_validated_geometries(
        query.operator, select_sql=query.select_operator,
        transformer=query.operator_transformer)
    _difference(
        source=query.source, source_transformer=query.source_transformer,
        select_sql=query.select_source, insert_sql=query.source_config.insert,
        overlay_geoms=geoms, overlay_transformer=query.operator_transformer,
        target=query.target, config=query.geometry_config,
        grid_size=query.grid_size)
    if only_source:
        return query
    geoms = get_validated_geometries(
        query.source, select_sql=query.select_source,
        transformer=query.source_transformer)
    _difference(
        source=query.operator, source_transformer=query.operator_transformer,
        select_sql=query.select_operator,
        insert_sql=query.operator_config.insert, overlay_geoms=geoms,
        overlay_transformer=query.source_transformer, target=query.target,
        config=query.geometry_config, grid_size=query.grid_size)
    return query
# End _symmetrical_difference function


def _union_intersection(query: QUERY_SYM, *, attribute_option: AttributeOption,
                        algorithm_option: AlgorithmOption,
                        xy_tolerance: XY_TOL) -> FeatureClass:
    """
    Internal Union handling of the intersection of feature classes
    """
    if algorithm_option == AlgorithmOption.CLASSIC:
        cls = QueryUnionClassic
    else:
        cls = QueryUnionPairwise
    query = cls(source=query.source, source_fid=query.input_fid_source,
                operator=query.operator, operator_fid=query.input_fid_operator,
                target=query.target, attribute_option=attribute_option,
                xy_tolerance=xy_tolerance)
    if not query.has_intersection:
        return query.target
    src_convert, op_convert = get_geometry_converters(
        query.source, operator=query.operator,
        output_type_option=OutputTypeOption.SAME)
    op_features, op_geoms = _get_converted_operator(
        query=query, converter=op_convert,
        transformer=query.operator_transformer)
    return _intersect(query=query, op_features=op_features, op_geoms=op_geoms,
                      src_convert=src_convert)
# End _union_intersection function


def _get_converted_operator(*, query: QUERY_INT, converter: Callable,
                            transformer: Callable | None) \
        -> tuple[list[tuple], 'ndarray']:
    """
    Get Converted Operator Features and Geometries
    """
    op_geoms = []
    op_features = []
    # noinspection bad-context-manager
    with query.operator.geopackage.connection as cin:
        cursor = cin.execute(query.select_operator)
        while features := cursor.fetchmany(FETCH_SIZE):
            features, geometries = to_shapely(
                features, transformer=transformer, filter_empty=True)
            if not features:
                continue
            op_features.extend(features)
            op_geoms.append(geometries)
    return op_features, converter(concatenate(op_geoms))
# End _get_converted_operator function


def _intersect(*, query: QUERY_INT, op_features: list[tuple],
               op_geoms: 'ndarray', src_convert: Callable) -> FeatureClass:
    """
    Internal Intersect
    """
    records = []
    tree = STRtree(op_geoms)
    insert_sql = query.insert
    grid_size = query.grid_size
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
            geometries = src_convert(geometries)
            intersects = tree.query(geometries, predicate='intersects')
            if not len(intersects):
                continue
            grouper = defaultdict(list)
            for src_idx, op_idx in intersects.T.tolist():
                grouper[op_idx].append(src_idx)
            results = []
            for op_idx, indexes in grouper.items():
                op_attr = op_features[op_idx][1:]
                op_geom = op_geoms[op_idx]
                src_attrs = [features[idx][1:] for idx in indexes]
                # noinspection unresolved-references
                intersections = op_geom.intersection(
                    geometries[indexes], grid_size=grid_size)
                results.extend([
                    (g, (*src_attr, *op_attr))
                    for g, src_attr in zip(intersections, src_attrs)])
            extend_records(results, records=records, config=config)
            executor(sql=insert_sql, data=records)
            records.clear()
    return query.target
# End _intersect function


def _add_geometry_attribute_fields(feature_class: FeatureClass, *,
                                   length_unit: LengthUnit,
                                   area_unit: AreaUnit) \
        -> tuple[OPT_FIELD, OPT_FIELD, OPT_FIELD]:
    """
    Add and Calculate Geometry Attribute Fields for Point Count, Length, and
    Area as applicable, return the added fields.
    """
    count_field = length_field = area_field = None
    if not len(feature_class):
        return count_field, length_field, area_field
    shape_type = feature_class.shape_type
    if ShapeType.point in shape_type:
        attr = GeometryAttribute.POINT_COUNT
        count_field = _add_geom_attr_field(
            feature_class, name=attr, attr=attr, length_unit=length_unit,
            area_unit=area_unit, data_type=FieldType.integer)
        return count_field, length_field, area_field
    is_line = ShapeType.linestring in shape_type
    is_projected = get_crs_from_source(feature_class).is_projected
    if is_projected and is_line:
        attr = GeometryAttribute.LENGTH
    elif not is_projected and is_line:
        attr = GeometryAttribute.LENGTH_GEODESIC
    elif is_projected and not is_line:
        attr = GeometryAttribute.PERIMETER
    else:
        attr = GeometryAttribute.PERIMETER_GEODESIC
    length_field = _add_geom_attr_field(
        feature_class, name=GeometryAttribute.LENGTH, attr=attr,
        length_unit=length_unit, area_unit=area_unit)
    if is_line:
        return count_field, length_field, area_field
    if is_projected:
        attr = GeometryAttribute.AREA
    else:
        attr = GeometryAttribute.AREA_GEODESIC
    area_field = _add_geom_attr_field(
        feature_class, name=GeometryAttribute.AREA, attr=attr,
        length_unit=length_unit, area_unit=area_unit)
    return count_field, length_field, area_field
# End _add_geometry_attribute_fields function


def _add_geom_attr_field(feature_class: FeatureClass, *,
                         name: GeometryAttribute, attr: GeometryAttribute,
                         length_unit: LengthUnit, area_unit: AreaUnit,
                         data_type: str = FieldType.real) -> Field:
    """
    Make Unique Field for Geometry Attribute, Add Field to the Feature Class,
    and Calculate Geometry Attribute.
    """
    from spyops.management import calculate_geometry_attributes

    names = {f.casefold() for f in feature_class.field_names}
    field = Field(name=str(name).upper(), data_type=data_type)
    field.name = make_unique_name(field.name, names=names)
    feature_class.add_fields([field])
    calculate_geometry_attributes(
        feature_class, field=field, geometry_attribute=attr,
        length_unit=length_unit, area_unit=area_unit)
    return field
# End _add_geom_attr_field function


def _combine_inputs(*, scratch: MemoryGeoPackage,
                    attribute_option: AttributeOption,
                    source: FeatureClass, operator: FeatureClass,
                    target: ELEMENT, algorithm_option: AlgorithmOption,
                    length_unit: LengthUnit, area_unit: AreaUnit,
                    where_clause: str, xy_tolerance: XY_TOL) \
        -> tuple[FeatureClass, FeatureClass, OPT_FIELD, OPT_FIELD, OPT_FIELD]:
    """
    Combine inputs for summary
    """
    from spyops.analysis import intersect

    if where_clause and attribute_option == AttributeOption.SANS_FID:
        source = source.copy(
            geopackage=scratch, name=f'{source.name}_subset',
            where_clause=where_clause)
    intermediate = FeatureClass(scratch, name=target.name)
    with (Swap(Setting.OUTPUT_M_OPTION, OutputMOption.DISABLED),
          Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.DISABLED),
          Swap(Setting.Z_VALUE, None)):
        # NOTE reverse source / operator to stay consistent with validation
        # NOTE raw xy_tolerance used, avoid repeated conversion
        intersect(operator, operator=source, target=intermediate,
                  attribute_option=attribute_option,
                  algorithm_option=algorithm_option,
                  xy_tolerance=xy_tolerance)
    count_field, length_field, area_field = _add_geometry_attribute_fields(
        intermediate, length_unit=length_unit, area_unit=area_unit)
    return source, intermediate, count_field, length_field, area_field
# End _combine_inputs function


def _summarize_by_feature(*, scratch: MemoryGeoPackage, source: FeatureClass,
                          operator: FeatureClass, intermediate: FeatureClass,
                          geom_fields: list[OPT_FIELD],
                          least_most: STATS_FIELDS,
                          stats_fields: STATS_FIELDS) -> tuple[Table, Field]:
    """
    Summarize by Feature e.g. a summary record per feature
    """
    summary = Table(scratch, name='per_feature_summary')
    count_field, length_field, area_field = geom_fields
    # NOTE FID from source will be used as group field
    group_field = intermediate.fields[len(operator.fields) + 1]
    extended_stats_fields = Count(group_field), *least_most
    with QueryTabulateIntersectionSummarizeWithin(
            source, operator=operator, intermediate=intermediate,
            target=summary, group_fields=[group_field], class_fields=[],
            statistics=(*extended_stats_fields, *stats_fields),
            count_field=count_field, length_field=length_field,
            area_field=area_field) as query:
        summary = bulk_records(query)
    return summary, group_field
# End _summarize_by_feature function


def _summarize_by_class(*, scratch: MemoryGeoPackage, source: FeatureClass,
                        operator: FeatureClass, intermediate: FeatureClass,
                        group_field: Field, class_fields: FIELDS,
                        geom_fields: list[OPT_FIELD],
                        stats_fields: STATS_FIELDS) -> Table:
    """
    Summarize by class and FID e.g. a summary record per feature per class
    """
    summary = Table(scratch, name='per_feature_per_class_summary')
    count_field, length_field, area_field = geom_fields
    statistics = Count(group_field), *stats_fields
    with QueryTabulateIntersectionSummarizeWithin(
            source, operator=operator, intermediate=intermediate,
            target=summary, group_fields=[group_field],
            class_fields=class_fields, statistics=statistics,
            count_field=count_field, length_field=length_field,
            area_field=area_field) as query:
        summary = bulk_records(query)
    return summary
# End _summarize_by_class function


if __name__ == '__main__':  # pragma: no cover
    pass
