# -*- coding: utf-8 -*-
"""
Package Initialization
"""


from spyops.management.feature_class import (
    create_feature_class, recalculate_feature_class_extent)
from spyops.management.features import (
    add_xy_coordinates, adjust_3d_z, bearing_distance_to_line,
    calculate_geometry_attributes, check_geometry, copy_features,
    delete_features, explode, feature_envelope_to_polygon, feature_to_line,
    feature_to_point, feature_to_polygon, feature_vertices_to_points,
    geodetic_densify, minimum_bounding_geometry, multipart_to_singlepart,
    points_to_line, polygon_to_line, repair_geometry, split_line_at_point,
    split_line_at_vertices, table_to_ellipse, unsplit_line, xy_table_to_line,
    xy_table_to_point, xy_to_line)
from spyops.management.fields import (
    add_field, add_gps_metadata_fields, alter_field, calculate_end_time,
    calculate_field, delete_field, field_statistics_to_table, reclassify_field,
    standardize_field, transform_field)
from spyops.management.general import (
    append, copy, delete, delete_identical, find_identical, rename, sort)
from spyops.management.generalization import (
    dissolve, eliminate, eliminate_polygon_part)
from spyops.management.indexes import (
    add_attribute_index, add_spatial_index, remove_attribute_index,
    remove_spatial_index)
from spyops.management.projections import define_projection, project
from spyops.management.sampling import (
    create_fishnet, generate_points_along_lines, generate_rectangles_along_lines,
    subset_features, generate_transects_along_lines)
from spyops.management.table import (
    copy_rows, create_table, delete_rows, get_count, truncate_table)
from spyops.management.workspace import (
    create_folder, create_geopackage, create_sqlite_database)
from spyops.shared.enumeration import (
    AttributeSource, BearingPathOption, BufferTypeOption, DistanceTypeOption,
    EliminateConditionOption, EliminateMergeOption, EllipseGeometryType,
    FieldCompareOption, FieldMatchOption, FieldProperty, FishnetGeometryType,
    GeodeticPathOption, GeometryAttribute, GeometryCheck, GroupOption,
    LineTypeOption, MinimumGeometryOption, PlacementOption, PointTypeOption,
    SpatialSortOption, StandardDeviationOptions, StandardizationMethod,
    StatisticOutputOption, SubsetSizeOption, TransformationMethod, WeightOption)
from spyops.shared.reclass import (
    DefinedIntervalReclass, EqualIntervalReclass, ManualReclass,
    NaturalBreaksReclass, QuantileReclass, StandardDeviationReclass,
    UniqueValuesReclass)
from spyops.shared.sort import Ascending, Descending
from spyops.shared.stats import (
    Average, Avg, CV, CoefficientOfVariation, Concat, Concatenate, Count,
    CountNonNull, CountNull, CountOutlier, First, FirstQuartile, IQR,
    InterquartileRange, Kurt, Kurtosis, Last, Least, LeastCommon, Max, Maximum,
    Mean, Median, Min, Minimum, Mode, Most, MostCommon, Outliers, Q1, Q3, Range,
    Skew, Skewness, StandardDeviation, StdDev, Sum, Summation, ThirdQuartile,
    Unique, Var, Variance, Variation)
from spyops.unit.enumeration import AngleUnit, AreaUnit, LengthUnit
from spyops.unit.area import (
    Acres, AcresInternational, AcresUS, Hectares, SquareFeet,
    SquareFeetInternational, SquareFeetUS, SquareKilometers, SquareKilometres,
    SquareMeters, SquareMetres, SquareMiles, SquareMilesInternational,
    SquareMilesUS, SquareNauticalMiles, SquareNauticalMilesInternational,
    SquareNauticalMilesUS, SquareStatuteMiles, SquareUSNauticalMiles,
    SquareUSSurveyFeet, SquareUSSurveyMiles, SquareUSSurveyYards, SquareYards,
    SquareYardsInternational, SquareYardsUS)
from spyops.unit.linear import (
    Feet, FeetInternational, FeetUS, Kilometers, Kilometres, Meters, Metres,
    Miles, MilesInternational, MilesUS, NauticalMiles,
    NauticalMilesInternational, NauticalMilesUS, StatuteMiles, USNauticalMiles,
    USSurveyFeet, USSurveyMiles, USSurveyYards, Yards, YardsInternational,
    YardsUS)


__all__ = [
    'create_feature_class',
    'recalculate_feature_class_extent',

    'adjust_3d_z',
    'add_xy_coordinates',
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

    'create_fishnet',

    'add_field',
    'add_gps_metadata_fields',
    'alter_field',
    'calculate_end_time',
    'calculate_field',
    'delete_field',
    'field_statistics_to_table',
    'reclassify_field',
    'standardize_field',
    'transform_field',

    'append',
    'copy',
    'delete',
    'delete_identical',
    'find_identical',
    'rename',
    'sort',

    'dissolve',
    'eliminate',
    'eliminate_polygon_part',

    'add_attribute_index',
    'add_spatial_index',
    'remove_attribute_index',
    'remove_spatial_index',

    'define_projection',
    'project',

    'generate_points_along_lines',
    'generate_rectangles_along_lines',
    'generate_transects_along_lines',
    'subset_features',

    'copy_rows',
    'create_table',
    'delete_rows',
    'get_count',
    'truncate_table',

    'create_folder',
    'create_geopackage',
    'create_sqlite_database',

    'AngleUnit',
    'AreaUnit',
    'AttributeSource',
    'BearingPathOption',
    'BufferTypeOption',
    'DistanceTypeOption',
    'EliminateConditionOption',
    'EliminateMergeOption',
    'EllipseGeometryType',
    'FieldCompareOption',
    'FieldMatchOption',
    'FieldProperty',
    'FishnetGeometryType',
    'GeodeticPathOption',
    'GeometryAttribute',
    'GeometryCheck',
    'GroupOption',
    'LengthUnit',
    'LineTypeOption',
    'MinimumGeometryOption',
    'PlacementOption',
    'PointTypeOption',
    'SubsetSizeOption',
    'SpatialSortOption',
    'StandardDeviationOptions',
    'StandardizationMethod',
    'StatisticOutputOption',
    'TransformationMethod',
    'WeightOption',

    'DefinedIntervalReclass',
    'EqualIntervalReclass',
    'ManualReclass',
    'NaturalBreaksReclass',
    'QuantileReclass',
    'StandardDeviationReclass',
    'UniqueValuesReclass',

    'Ascending',
    'Descending',

    'Feet',
    'FeetInternational',
    'FeetUS',
    'Kilometers',
    'Kilometres',
    'Meters',
    'Metres',
    'Miles',
    'MilesInternational',
    'MilesUS',
    'NauticalMiles',
    'NauticalMilesInternational',
    'NauticalMilesUS',
    'StatuteMiles',
    'USNauticalMiles',
    'USSurveyFeet',
    'USSurveyMiles',
    'USSurveyYards',
    'Yards',
    'YardsInternational',
    'YardsUS',

    'Acres',
    'AcresInternational',
    'AcresUS',
    'Hectares',
    'SquareFeet',
    'SquareFeetInternational',
    'SquareFeetUS',
    'SquareKilometers',
    'SquareKilometres',
    'SquareMeters',
    'SquareMetres',
    'SquareMiles',
    'SquareMilesInternational',
    'SquareMilesUS',
    'SquareNauticalMiles',
    'SquareNauticalMilesInternational',
    'SquareNauticalMilesUS',
    'SquareStatuteMiles',
    'SquareUSNauticalMiles',
    'SquareUSSurveyFeet',
    'SquareUSSurveyMiles',
    'SquareUSSurveyYards',
    'SquareYards',
    'SquareYardsInternational',
    'SquareYardsUS',

    'Average',
    'Avg',
    'CV',
    'CoefficientOfVariation',
    'Concat',
    'Concatenate',
    'Count',
    'CountNonNull',
    'CountNull',
    'CountOutlier',
    'First',
    'FirstQuartile',
    'IQR',
    'InterquartileRange',
    'Kurt',
    'Kurtosis',
    'Last',
    'Least',
    'LeastCommon',
    'Max',
    'Maximum',
    'Mean',
    'Median',
    'Min',
    'Minimum',
    'Mode',
    'Most',
    'MostCommon',
    'Outliers',
    'Q1',
    'Q3',
    'Range',
    'Skew',
    'Skewness',
    'StandardDeviation',
    'StdDev',
    'Sum',
    'Summation',
    'ThirdQuartile',
    'Unique',
    'Var',
    'Variance',
    'Variation',
]


if __name__ == '__main__':  # pragma: no cover
    pass
