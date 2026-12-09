# -*- coding: utf-8 -*-
"""
Package Initialization
"""


from spyops.analysis.extract import (
    clip, extract_features, extract_rows,
    select, split, split_by_attributes, table_select)
from spyops.analysis.overlay import (
    count_overlapping_features, erase, identity, intersect,
    symmetrical_difference, union, update)
from spyops.analysis.proximity import (
    buffer, create_thiessen_polygons, generate_near_table,
    generate_origin_destination_links, multiple_buffer, near)
from spyops.analysis.statistics import (
    frequency, statistics, summarize_within, tabulate_intersection)
from spyops.shared.enumeration import (
    AlgorithmOption, AttributeOption, BufferTypeOption, DissolveOption,
    EndOption, OutputTypeOption, SearchRadiusOption, SideOption)
from spyops.shared.stats import (
    Average, Avg, CV, CoefficientOfVariation, Concat, Concatenate, Count,
    CountNonNull, CountNull, CountOutlier, First, FirstQuartile, IQR,
    InterquartileRange, Kurt, Kurtosis, Last, Least, LeastCommon, Max, Maximum,
    Mean, Median, Min, Minimum, Mode, Most, MostCommon, Outliers, Q1, Q3, Range,
    Skew, Skewness, StandardDeviation, StdDev, Sum, Summation, ThirdQuartile,
    Unique, Var, Variance, Variation)
from spyops.unit.enumeration import AreaUnit, DistanceUnit, LengthUnit
from spyops.unit.linear import (
    DecimalDegrees, Degrees, Feet, FeetInternational, FeetUS, Kilometers,
    Kilometres, Meters, Metres, Miles, MilesInternational, MilesUS,
    NauticalMiles, NauticalMilesInternational, NauticalMilesUS, StatuteMiles,
    USNauticalMiles, USSurveyFeet, USSurveyMiles, USSurveyYards, Yards,
    YardsInternational, YardsUS)


__all__ = [
    'clip',
    'extract_features',
    'extract_rows',
    'select',
    'split',
    'split_by_attributes',
    'table_select',

    'count_overlapping_features',
    'erase',
    'identity',
    'intersect',
    'symmetrical_difference',
    'union',
    'update',

    'buffer',
    'create_thiessen_polygons',
    'generate_near_table',
    'generate_origin_destination_links',
    'multiple_buffer',
    'near',

    'frequency',
    'statistics',
    'summarize_within',
    'tabulate_intersection',

    'AlgorithmOption',
    'AttributeOption',
    'BufferTypeOption',
    'DissolveOption',
    'EndOption',
    'OutputTypeOption',
    'SearchRadiusOption',
    'SideOption',

    'AreaUnit',
    'DistanceUnit',
    'LengthUnit',

    'DecimalDegrees',
    'Degrees',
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
