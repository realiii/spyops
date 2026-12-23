# -*- coding: utf-8 -*-
"""
Generalization
"""


from typing import TYPE_CHECKING

from spyops.cartography.util import _simplify, _smooth
from spyops.query.cartography.generalization import (
    QuerySimplifyLine, QuerySimplifyPolygon, QuerySmoothLine,
    QuerySmoothPolygon)
from spyops.shared.enumeration import (
    SimplifyAlgorithmOption, SmoothAlgorithmOption)
from spyops.shared.field import GEOM_TYPE_LINES, GEOM_TYPE_POLYGONS
from spyops.shared.hint import UNIT_TOLERANCE, XY_TOL
from spyops.shared.keywords import ALGORITHM_OPTION, SOURCE, TOLERANCE
from spyops.validation import (
    validate_linear_unit, validate_overwrite_source, validate_result,
    validate_source_feature_class, validate_str_enumeration,
    validate_target_feature_class, validate_xy_tolerance)


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass


__all__ = ['simplify_line', 'simplify_polygon', 'smooth_line', 'smooth_polygon']


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_LINES)
@validate_target_feature_class()
@validate_linear_unit(TOLERANCE, feature_class_name=SOURCE,
                      as_number=True, use_source_crs=False)
@validate_str_enumeration(ALGORITHM_OPTION, SimplifyAlgorithmOption)
@validate_xy_tolerance()
@validate_overwrite_source()
def simplify_line(source: 'FeatureClass', target: 'FeatureClass',
                  tolerance: UNIT_TOLERANCE, *,
                  preserve_topology: bool = True,
                  algorithm_option: SimplifyAlgorithmOption = (
                          SimplifyAlgorithmOption.POINT_REMOVE),
                  where_clause: str = '',
                  xy_tolerance: XY_TOL = None) -> 'FeatureClass':
    """
    Simplify Line

    Removes vertices from line features while retaining overall line shape
    based on the specified tolerance.
    """
    tolerance: float
    query = QuerySimplifyLine(
        source, target=target, where_clause=where_clause,
        xy_tolerance=xy_tolerance, algorithm_option=algorithm_option)
    return _simplify(
        query, tolerance=tolerance, preserve_topology=preserve_topology)
# End simplify_line function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_POLYGONS)
@validate_target_feature_class()
@validate_linear_unit(TOLERANCE, feature_class_name=SOURCE,
                      as_number=True, use_source_crs=False)
@validate_str_enumeration(ALGORITHM_OPTION, SimplifyAlgorithmOption)
@validate_xy_tolerance()
@validate_overwrite_source()
def simplify_polygon(source: 'FeatureClass', target: 'FeatureClass',
                     tolerance: UNIT_TOLERANCE, *,
                     preserve_topology: bool = True,
                     algorithm_option: SimplifyAlgorithmOption = (
                             SimplifyAlgorithmOption.POINT_REMOVE),
                     where_clause: str = '',
                     xy_tolerance: XY_TOL = None) -> 'FeatureClass':
    """
    Simplify Polygon

    Removes vertices from polygon features while retaining overall polygon
    shape based on the specified tolerance.
    """
    tolerance: float
    query = QuerySimplifyPolygon(
        source, target=target, where_clause=where_clause,
        xy_tolerance=xy_tolerance, algorithm_option=algorithm_option)
    return _simplify(
        query, tolerance=tolerance, preserve_topology=preserve_topology)
# End simplify_polygon function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_LINES)
@validate_target_feature_class()
@validate_linear_unit(TOLERANCE, feature_class_name=SOURCE,
                      as_number=True, use_source_crs=False)
@validate_str_enumeration(ALGORITHM_OPTION, SmoothAlgorithmOption)
@validate_xy_tolerance()
@validate_overwrite_source()
def smooth_line(source: 'FeatureClass', target: 'FeatureClass',
                tolerance: UNIT_TOLERANCE = 0, *,
                algorithm_option: SmoothAlgorithmOption = (
                          SmoothAlgorithmOption.PAEK),
                where_clause: str = '',
                xy_tolerance: XY_TOL = None) -> 'FeatureClass':
    """
    Smooth Line

    Smooth line features to give a more aesthetically pleasing shape while
    retaining overall line shape.  Algorithm options include Polynomial
    Approximation with Exponential Kernel (PAEK) and Cubic Bezier
    Curves (BEZIER).  The tolerance specified applies to PAEK only.
    """
    tolerance: float
    query = QuerySmoothLine(
        source, target=target, where_clause=where_clause,
        xy_tolerance=xy_tolerance, algorithm_option=algorithm_option)
    return _smooth(query, tolerance=tolerance)
# End simplify_line function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_POLYGONS)
@validate_target_feature_class()
@validate_linear_unit(TOLERANCE, feature_class_name=SOURCE,
                      as_number=True, use_source_crs=False)
@validate_str_enumeration(ALGORITHM_OPTION, SmoothAlgorithmOption)
@validate_xy_tolerance()
@validate_overwrite_source()
def smooth_polygon(source: 'FeatureClass', target: 'FeatureClass',
                   tolerance: UNIT_TOLERANCE = 0, *,
                   algorithm_option: SmoothAlgorithmOption = (
                           SmoothAlgorithmOption.PAEK),
                   where_clause: str = '',
                   xy_tolerance: XY_TOL = None) -> 'FeatureClass':
    """
    Smooth Polygon

    Smooth polygon features to give a more aesthetically pleasing shape while
    retaining overall polygon shape.  Algorithm options include Polynomial
    Approximation with Exponential Kernel (PAEK) and Cubic Bezier
    Curves (BEZIER).  The tolerance specified applies to PAEK only.
    """
    tolerance: float
    query = QuerySmoothPolygon(
        source, target=target, where_clause=where_clause,
        xy_tolerance=xy_tolerance, algorithm_option=algorithm_option)
    return _smooth(query, tolerance=tolerance)
# End smooth_polygon function


if __name__ == '__main__':  # pragma: no cover
    pass
