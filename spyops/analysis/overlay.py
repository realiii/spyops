# -*- coding: utf-8 -*-
"""
Overlay
"""


from typing import TYPE_CHECKING, Optional

from fudgeo import FeatureClass, MemoryGeoPackage
from fudgeo.context import ExecuteMany

from spyops.analysis.util import (
    _difference, _get_converted_operator, _intersect, _symmetrical_difference,
    _union_intersection)
from spyops.geometry.convert import get_geometry_converters
from spyops.geometry.validate import get_validated_geometries
from spyops.query.analysis.overlay import (
    QueryCountOverlappingFeaturesLine, QueryCountOverlappingFeaturesPoint,
    QueryCountOverlappingFeaturesPolygon, QueryErase, QueryIntersectClassic,
    QueryIntersectPairwise, QueryUpdate)
from spyops.shared.keywords import (
    ALGORITHM_OPTION, ATTRIBUTE_OPTION, MIN_COUNT, OPERATOR, OUTPUT_TYPE_OPTION,
    OVERLAP, SOURCE, TARGET)
from spyops.shared.enumeration import (
    AlgorithmOption, AttributeOption, OutputTypeOption)
from spyops.shared.field import GEOM_TYPE_LINES, GEOM_TYPE_POLYGONS
from spyops.shared.hint import FEATURE_CLASSES, XY_TOL
from spyops.shared.records import etl_operator, etl_source, extend_records
from spyops.validation import (
    validate_feature_classes, validate_range, validate_str_enumeration,
    validate_geometry_dimension, validate_operator_feature_class,
    validate_output_type, validate_overwrite_input, validate_result,
    validate_supported_crs, validate_source_feature_class, validate_table,
    validate_target_feature_class, validate_xy_tolerance)


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import Table


__all__ = [
    'count_overlapping_features',
    'erase',
    'identity',
    'intersect',
    'symmetrical_difference',
    'union',
    'update',
]


@validate_result()
@validate_feature_classes(SOURCE, same_type=True)
@validate_target_feature_class()
@validate_range(MIN_COUNT, default=1, min_value=1, type_=int)
@validate_table(OVERLAP, exists=False, is_output=True, is_optional=True)
@validate_xy_tolerance()
@validate_overwrite_input(TARGET, SOURCE)
@validate_overwrite_input(OVERLAP, SOURCE)
def count_overlapping_features(source: FEATURE_CLASSES, target: FeatureClass,
                               *, min_count: int = 1,
                               overlap: Optional['Table'] = None,
                               xy_tolerance: XY_TOL = None) \
        -> tuple[FeatureClass, Optional['Table']]:
    """
    Count Overlapping Features

    Creates a planarized representation of the source feature class(es) with a
    count of overlapping features and count of overlapping features class(es).
    Optionally create an overlap table of cross-references between the
    target feature class FID and the overlapping source features FID.
    """
    src, *_ = source
    if src.shape_type in GEOM_TYPE_POLYGONS:
        cls = QueryCountOverlappingFeaturesPolygon
    elif src.shape_type in GEOM_TYPE_LINES:
        cls = QueryCountOverlappingFeaturesLine
    else:
        cls = QueryCountOverlappingFeaturesPoint
    query = cls(source, target=target, min_count=min_count,
                overlap=overlap, xy_tolerance=xy_tolerance)
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        records = []
        results = query.build_features()
        extend_records(results, records=records, config=query.geometry_config)
        executor(sql=query.insert, data=records)
    return query.target, query.overlap_table
# End count_overlapping_features function


@validate_result()
@validate_source_feature_class()
@validate_operator_feature_class()
@validate_target_feature_class()
@validate_xy_tolerance()
@validate_geometry_dimension(SOURCE, OPERATOR)
@validate_supported_crs(SOURCE, OPERATOR)
@validate_overwrite_input(TARGET, SOURCE, OPERATOR)
def erase(source: FeatureClass, operator: FeatureClass,
          target: FeatureClass, *,
          xy_tolerance: XY_TOL = None) -> FeatureClass:
    """
    Erase

    Removes the portion of the input feature class that overlaps with the
    operator feature class.
    """
    query = QueryErase(source, target=target, operator=operator,
                       xy_tolerance=xy_tolerance)
    if not query.has_intersection:
        return query.target_full
    query.process_disjoint()
    geoms = get_validated_geometries(
        query.operator, select_sql=query.select_operator,
        transformer=query.operator_transformer)
    _difference(
        source=query.source, source_transformer=query.source_transformer,
        select_sql=query.select_source, insert_sql=query.insert,
        overlay_geoms=geoms, overlay_transformer=query.operator_transformer,
        target=query.target, config=query.geometry_config,
        grid_size=query.grid_size)
    return query.target
# End erase function


@validate_result()
@validate_source_feature_class()
@validate_operator_feature_class()
@validate_target_feature_class()
@validate_str_enumeration(ATTRIBUTE_OPTION, AttributeOption)
@validate_str_enumeration(ALGORITHM_OPTION, AlgorithmOption)
@validate_xy_tolerance()
@validate_geometry_dimension(SOURCE, OPERATOR)
@validate_supported_crs(SOURCE, OPERATOR)
@validate_overwrite_input(TARGET, SOURCE, OPERATOR)
def identity(source: FeatureClass, operator: FeatureClass,
             target: FeatureClass, *,
             attribute_option: AttributeOption = AttributeOption.ALL,
             algorithm_option: AlgorithmOption = AlgorithmOption.PAIRWISE,
             xy_tolerance: XY_TOL = None) -> FeatureClass:
    """
    Identity

    Generates a new feature class representing all the input features and
    for those that overlap the operator feature class will be adjusted based
    on the intersection.  Attributes from the operator feature class will be
    added to the output feature class.
    """
    query = _symmetrical_difference(
        source=source, target=target, operator=operator,
        algorithm_option=algorithm_option, attribute_option=attribute_option,
        xy_tolerance=xy_tolerance, only_source=True)
    return _union_intersection(
        query=query, attribute_option=attribute_option,
        algorithm_option=algorithm_option, xy_tolerance=xy_tolerance)
# End identity function


@validate_result()
@validate_source_feature_class()
@validate_operator_feature_class()
@validate_target_feature_class()
@validate_str_enumeration(ATTRIBUTE_OPTION, AttributeOption)
@validate_str_enumeration(OUTPUT_TYPE_OPTION, OutputTypeOption)
@validate_str_enumeration(ALGORITHM_OPTION, AlgorithmOption)
@validate_xy_tolerance()
@validate_geometry_dimension(SOURCE, OPERATOR)
@validate_supported_crs(SOURCE, OPERATOR)
@validate_output_type(OUTPUT_TYPE_OPTION, SOURCE)
@validate_overwrite_input(TARGET, SOURCE, OPERATOR)
def intersect(source: FeatureClass, operator: FeatureClass,
              target: FeatureClass, *,
              attribute_option: AttributeOption = AttributeOption.ALL,
              output_type_option: OutputTypeOption = OutputTypeOption.SAME,
              algorithm_option: AlgorithmOption = AlgorithmOption.PAIRWISE,
              xy_tolerance: XY_TOL = None) -> FeatureClass:
    """
    Intersect

    Extracts the portion of the input feature class that overlaps with the
    operator feature class.  Optionally, extends the output feature class
    with attributes from the operator feature class.
    """
    if algorithm_option == AlgorithmOption.CLASSIC:
        cls = QueryIntersectClassic
    else:
        cls = QueryIntersectPairwise
    query = cls(source=source, target=target, operator=operator,
                attribute_option=attribute_option,
                output_type_option=output_type_option,
                xy_tolerance=xy_tolerance)
    if not query.has_intersection:
        return query.target_empty
    src_convert, op_convert = get_geometry_converters(
        source, operator=operator, output_type_option=output_type_option)
    op_features, op_geoms = _get_converted_operator(
        query=query, converter=op_convert,
        transformer=query.operator_transformer)
    return _intersect(query=query, op_features=op_features, op_geoms=op_geoms,
                      src_convert=src_convert)
# End intersect function


@validate_result()
@validate_source_feature_class()
@validate_operator_feature_class()
@validate_target_feature_class()
@validate_str_enumeration(ATTRIBUTE_OPTION, AttributeOption)
@validate_str_enumeration(ALGORITHM_OPTION, AlgorithmOption)
@validate_xy_tolerance()
@validate_geometry_dimension(SOURCE, OPERATOR, same=True)
@validate_supported_crs(SOURCE, OPERATOR)
@validate_overwrite_input(TARGET, SOURCE, OPERATOR)
def symmetrical_difference(source: FeatureClass, operator: FeatureClass,
                           target: FeatureClass, *,
                           attribute_option: AttributeOption = (
                                   AttributeOption.ALL),
                           algorithm_option: AlgorithmOption = (
                                   AlgorithmOption.PAIRWISE),
                           xy_tolerance: XY_TOL = None) -> FeatureClass:
    """
    Symmetrical Difference

    Extracts the portion of the input feature class and operator feature class
    that do not intersect.  Optionally, extends the output feature class
    with attributes from the operator feature class.
    """
    query = _symmetrical_difference(
        source=source, target=target, operator=operator,
        algorithm_option=algorithm_option, attribute_option=attribute_option,
        xy_tolerance=xy_tolerance)
    return query.target
# End symmetrical_difference function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_POLYGONS)
@validate_operator_feature_class(geometry_types=GEOM_TYPE_POLYGONS)
@validate_target_feature_class()
@validate_str_enumeration(ATTRIBUTE_OPTION, AttributeOption)
@validate_str_enumeration(ALGORITHM_OPTION, AlgorithmOption)
@validate_xy_tolerance()
@validate_supported_crs(SOURCE, OPERATOR)
@validate_overwrite_input(TARGET, SOURCE, OPERATOR)
def union(source: FeatureClass, operator: FeatureClass,
          target: FeatureClass, *,
          attribute_option: AttributeOption = AttributeOption.ALL,
          algorithm_option: AlgorithmOption = AlgorithmOption.PAIRWISE,
          xy_tolerance: XY_TOL = None) -> FeatureClass:
    """
    Union

    Combines the geometries from the source and operator feature classes into
    a single output feature class. The output contains all features from both
    inputs, with overlapping areas split into separate features. Optionally,
    extends the output feature class with attributes from the operator feature
    class. Only polygon geometry types are supported.
    """
    query = _symmetrical_difference(
        source=source, target=target, operator=operator,
        algorithm_option=algorithm_option, attribute_option=attribute_option,
        xy_tolerance=xy_tolerance)
    return _union_intersection(
        query=query, attribute_option=attribute_option,
        algorithm_option=algorithm_option, xy_tolerance=xy_tolerance)
# End union function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_POLYGONS)
@validate_operator_feature_class(geometry_types=GEOM_TYPE_POLYGONS)
@validate_target_feature_class()
@validate_xy_tolerance()
@validate_supported_crs(SOURCE, OPERATOR)
@validate_overwrite_input(TARGET, SOURCE, OPERATOR)
def update(source: FeatureClass, operator: FeatureClass,
           target: FeatureClass, *, keep_borders: bool = True,
           xy_tolerance: XY_TOL = None) -> FeatureClass:
    """
    Update

    Finds the intersection of the source and operator feature classes.  For the
    intersecting features the source geometries are modified and the operator
    features are added to the target geometries.  The target feature class
    attribute table will only have columns that are common between the source
    and the operator feature classes.
    """
    from spyops.analysis.extract import clip

    with MemoryGeoPackage.create() as scratch:
        if not keep_borders:
            clipped = clip(
                operator, operator=source, xy_tolerance=xy_tolerance,
                target=FeatureClass(scratch, name='op_clip'))
        else:
            clipped = operator
        if has_op := bool(len(clipped)):
            erased = erase(source, operator=operator, xy_tolerance=xy_tolerance,
                           target=FeatureClass(scratch, name='src_erase'))
        else:
            erased = source
        has_src = bool(len(erased))
        if (not has_src and not has_op) or (has_src and has_op):
            query = QueryUpdate(
                source=erased, operator=clipped, target=target,
                xy_tolerance=xy_tolerance)
            if not has_src and not has_op:
                target = query.target_empty
            else:
                etl_source(query)
                target = etl_operator(query)
        elif has_src and not has_op:
            query = QueryUpdate(
                source=erased, operator=operator, target=target,
                xy_tolerance=xy_tolerance)
            target = etl_source(query)
        else:
            query = QueryUpdate(
                source=source, operator=clipped, target=target,
                xy_tolerance=xy_tolerance)
            target = etl_operator(query)
    return target
# End update function


if __name__ == '__main__':  # pragma: no cover
    pass
