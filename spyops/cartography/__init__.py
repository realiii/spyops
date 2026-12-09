# -*- coding: utf-8 -*-
"""
Package Initialization
"""


from spyops.cartography.generalization import (
    simplify_line, simplify_polygon, smooth_line, smooth_polygon)
from spyops.shared.enumeration import (
    SimplifyAlgorithmOption, SmoothAlgorithmOption)
from spyops.unit.linear import (
    DecimalDegrees, Degrees, Feet, FeetInternational, FeetUS, Kilometers,
    Kilometres, Meters, Metres, Miles, MilesInternational, MilesUS,
    NauticalMiles, NauticalMilesInternational, NauticalMilesUS, StatuteMiles,
    USNauticalMiles, USSurveyFeet, USSurveyMiles, USSurveyYards, Yards,
    YardsInternational, YardsUS)


__all__ = [
    'simplify_line',
    'simplify_polygon',
    'smooth_line',
    'smooth_polygon',

    'SimplifyAlgorithmOption',
    'SmoothAlgorithmOption',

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
]


if __name__ == '__main__':  # pragma: no cover
    pass
