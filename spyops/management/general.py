# -*- coding: utf-8 -*-
"""
General Data Management
"""


from collections import defaultdict

from fudgeo import Table

from spyops.environment import OutputMOption, OutputZOption, Setting
from spyops.environment.context import Swap
from spyops.geometry.compare import compare_feature_geometry
from spyops.query.management.general import (
    QueryAppendFeatureClass, QueryAppendTable, QueryDeleteIdenticalFeatureClass,
    QueryDeleteIdenticalTable, QueryFindIdenticalFeatureClass,
    QueryFindIdenticalTable, QuerySortFeatureClass, QuerySortTable)
from spyops.shared.enumeration import (
    FieldCompareOption, FieldMatchOption, SpatialSortOption)
from spyops.shared.keywords import (
    FIELDS_ARG, FIELD_COMPARE_OPTION, FIELD_MATCH_OPTION, M_TOLERANCE,
    SORT_FIELDS_ARG, SOURCE, SPATIAL_SORT_OPTION, TARGET, Z_TOLERANCE)
from spyops.shared.element import copy_element
from spyops.shared.hint import (
    ELEMENT, ELEMENTS, FIELDS, FIELD_NAMES, M_TOL, SORT_FIELDS, XY_TOL, Z_TOL)
from spyops.shared.records import bulk_records, etl_source
from spyops.validation import (
    validate_element, validate_elements, validate_field,
    validate_geometry_dimension, validate_overwrite_source, validate_result,
    validate_schema, validate_sort_field, validate_source_element,
    validate_str_enumeration, validate_supported_crs, validate_target_element,
    validate_tolerance, validate_xy_tolerance)


__all__ = [
    'append',
    'copy',
    'delete',
    'delete_identical',
    'find_identical',
    'rename',
    'sort',
]


@validate_result()
@validate_source_element()
@validate_element(TARGET, is_output=True, has_content=False)
@validate_str_enumeration(FIELD_MATCH_OPTION, FieldMatchOption)
@validate_str_enumeration(FIELD_COMPARE_OPTION, FieldCompareOption)
@validate_geometry_dimension(TARGET, SOURCE, same=True)
@validate_schema(TARGET, SOURCE, match_name=FIELD_MATCH_OPTION,
                 compare_name=FIELD_COMPARE_OPTION)
@validate_supported_crs(SOURCE, TARGET)
def append(source: ELEMENT, target: ELEMENT, *,
           field_match_option: FieldMatchOption = FieldMatchOption.TEST,
           field_compare_option: FieldCompareOption = FieldCompareOption.STRICT,
           where_clause: str = '') -> ELEMENT:
    """
    Append

    Inserts features or records from one feature class or table into another.
    Feature classes must have the same geometry type.
    """
    kwargs = dict(source=source, target=target, where_clause=where_clause,
                  field_match_option=field_match_option,
                  field_compare_option=field_compare_option)
    if isinstance(source, Table):
        query = QueryAppendTable(**kwargs)
        return bulk_records(query)
    else:
        query = QueryAppendFeatureClass(**kwargs)
        return etl_source(query)
# End append function


@validate_result()
@validate_source_element(has_content=False)
@validate_target_element()
@validate_overwrite_source()
def copy(source: ELEMENT, target: ELEMENT, *,
         where_clause: str = '') -> ELEMENT:
    """
    Copy

    Copies a source table to a target table or source feature class
    to a target feature class.  This function only honors the
    workspace-related analysis settings.
    """
    with (Swap(Setting.OUTPUT_COORDINATE_SYSTEM, None),
          Swap(Setting.GEOGRAPHIC_TRANSFORMATIONS, []),
          Swap(Setting.EXTENT, None), Swap(Setting.Z_VALUE, None),
          Swap(Setting.OUTPUT_M_OPTION, OutputMOption.SAME),
          Swap(Setting.OUTPUT_Z_OPTION, OutputZOption.SAME)):
        element = copy_element(source, target=target, where_clause=where_clause)
    return element
# End copy function


@validate_elements(SOURCE, has_content=False)
def delete(source: ELEMENT | ELEMENTS) -> bool:
    """
    Delete

    Delete Table(s) and/or Feature Class(es)
    """
    if not source:
        return False
    # noinspection not-iterable
    for element in source:
        element.drop()
    return True
# End delete function


@validate_result()
@validate_source_element()
@validate_field(FIELDS_ARG, element_name=SOURCE)
@validate_xy_tolerance()
@validate_tolerance(Z_TOLERANCE)
@validate_tolerance(M_TOLERANCE)
def delete_identical(source: ELEMENT, fields: FIELDS | FIELD_NAMES,
                     include_geometry: bool = False, *,
                     where_clause: str = '', xy_tolerance: XY_TOL = None,
                     z_tolerance: Z_TOL = None, m_tolerance: M_TOL = None) \
        -> ELEMENT:
    """
    Delete Identical

    Delete Identical rows / features in a Table / Feature Class based on
    selected field names. Use XY, Z, and M tolerances to find geometries that
    are not quite but almost identical.
    """
    records = []
    groups = defaultdict(list)
    if isinstance(source, Table):
        cls = QueryDeleteIdenticalTable
    else:
        cls = QueryDeleteIdenticalFeatureClass
    kwargs = dict(
        source=source, fields=fields, include_geometry=include_geometry,
        where_clause=where_clause, xy_tolerance=xy_tolerance,
        z_tolerance=z_tolerance, m_tolerance=m_tolerance)
    with cls(**kwargs) as query:
        select = query.select
        has_z, has_m = query.has_zm
        # noinspection bad-context-manager
        with query.source.geopackage.connection as cin:
            cursor = cin.execute(query.repeats)
            data = cursor.fetchall()
            for fid, group_id in data:
                groups[group_id].append(fid)
            if select:
                for group_id in groups:
                    cursor = cin.execute(select, (group_id,))
                    features = cursor.fetchall()
                    results = compare_feature_geometry(
                        features, has_z=has_z, has_m=has_m,
                        xy_tolerance=xy_tolerance, z_tolerance=z_tolerance,
                        m_tolerance=m_tolerance)
                    records.extend(results)
            else:
                for values in groups.values():
                    first, *others = values
                    records.extend([(first, other) for other in others])
            cin.executemany(query.insert, records)
            records.clear()
            cin.execute(query.delete)
    return query.source
# End delete_identical function


@validate_result()
@validate_source_element()
@validate_target_element()
@validate_field(FIELDS_ARG, element_name=SOURCE)
@validate_xy_tolerance()
@validate_tolerance(Z_TOLERANCE)
@validate_tolerance(M_TOLERANCE)
@validate_overwrite_source()
def find_identical(source: ELEMENT, target: Table,
                   fields: FIELDS | FIELD_NAMES, include_geometry: bool = False,
                   *, where_clause: str = '', xy_tolerance: XY_TOL = None,
                   z_tolerance: Z_TOL = None,
                   m_tolerance: M_TOL = None) -> Table:
    """
    Find Identical

    Find Identical rows / features in a Table / Feature Class based on selected
    field names. Use XY, Z, and M tolerances to find geometries that are not
    quite but almost identical.

    The target table contains ORIG_FID and REPEAT_FID columns where the ORIG_FID
    is the original identifier and the REPEAT_FID is the identifier of one or
    more identical rows / features. Only the first repeated identifier is
    included in the ORIG_FID column along with its partner repeats.

    The target table does not include identifiers for rows / features that do
    not have repeats.
    """
    if isinstance(source, Table):
        cls = QueryFindIdenticalTable
    else:
        cls = QueryFindIdenticalFeatureClass
    # noinspection bad-argument-type
    query = cls(source, target=target, fields=fields,
                include_geometry=include_geometry,
                xy_tolerance=xy_tolerance, z_tolerance=z_tolerance,
                m_tolerance=m_tolerance, where_clause=where_clause)
    records = []
    insert = query.insert
    select = query.select
    has_z, has_m = query.has_zm
    groups = defaultdict(list)
    # noinspection bad-context-manager
    with (query.source.geopackage.connection as cin,
          query.target.geopackage.connection as cout):
        cursor = cin.execute(query.repeats)
        data = cursor.fetchall()
        for fid, group_id in data:
            groups[group_id].append(fid)
        if not select:
            for values in groups.values():
                first, *others = values
                records.extend([(first, other) for other in others])
            cout.executemany(insert, records)
            records.clear()
            return query.target
        for group_id in groups:
            cursor = cin.execute(select, (group_id,))
            features = cursor.fetchall()
            results = compare_feature_geometry(
                features, has_z=has_z, has_m=has_m, xy_tolerance=xy_tolerance,
                z_tolerance=z_tolerance, m_tolerance=m_tolerance)
            records.extend(results)
        cout.executemany(insert, records)
        records.clear()
    return query.target
# End find_identical function


@validate_result()
@validate_source_element(has_content=False)
def rename(source: ELEMENT, name: str) -> ELEMENT:
    """
    Rename

    Rename Table or Feature Class
    """
    source.rename(name)
    # noinspection bad-return
    return source.geopackage[name]
# End rename function


@validate_result()
@validate_source_element()
@validate_target_element()
@validate_sort_field(SORT_FIELDS_ARG, element_name=SOURCE)
@validate_str_enumeration(SPATIAL_SORT_OPTION, SpatialSortOption)
@validate_overwrite_source()
def sort(source: ELEMENT, target: ELEMENT, *, sort_fields: SORT_FIELDS,
         spatial_sort_option: SpatialSortOption = SpatialSortOption.NONE,
         where_clause: str = '') -> ELEMENT:
    """
    Sort

    Sort features or records in ascending or descending order, based on one or
    more fields. Optionally sort feature classes by geometry.
    """
    kwargs = dict(source=source, target=target, sort_fields=sort_fields,
                  spatial_sort_option=spatial_sort_option,
                  where_clause=where_clause)
    if isinstance(source, Table):
        query = QuerySortTable(**kwargs)
        return bulk_records(query)
    else:
        query = QuerySortFeatureClass(**kwargs)
        return etl_source(query)
# End sort function


if __name__ == '__main__':  # pragma: no cover
    pass
