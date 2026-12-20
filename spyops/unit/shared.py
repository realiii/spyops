# -*- coding: utf-8 -*-
"""
Shared Unit
"""


from spyops.shared.constant import EMPTY, SPACE, UNDERSCORE
from spyops.shared.hint import UNIT
from spyops.unit.area import (
    AcresInternational, AcresUS, ArealUnit, Hectares, SquareFeetInternational,
    SquareFeetUS, SquareKilometres, SquareMetres, SquareMilesInternational,
    SquareMilesUS, SquareNauticalMilesInternational, SquareNauticalMilesUS,
    SquareStatuteMiles, SquareYardsInternational, SquareYardsUS)
from spyops.unit.linear import (
    DecimalDegrees, FeetInternational, FeetUS, Kilometers, Meters,
    MilesInternational, MilesUS, NauticalMilesInternational, NauticalMilesUS,
    StatuteMiles, YardsInternational, YardsUS)


AREAL_UNIT_CLASS_MAP: dict[str, type[ArealUnit]] = {
    'm2': SquareMetres,
    'sqm': SquareMetres,
    'sq_m': SquareMetres,
    'square_meters': SquareMetres,
    'square_metres': SquareMetres,

    'km2': SquareKilometres,
    'sqkm': SquareKilometres,
    'sq_km': SquareKilometres,
    'square_kilometers': SquareKilometres,
    'square_kilometres': SquareKilometres,

    'mi2': SquareMilesInternational,
    'sqmi': SquareMilesInternational,
    'sq_mi': SquareMilesInternational,
    'square_miles': SquareMilesInternational,
    'square_miles_int': SquareMilesInternational,
    'square_miles_international': SquareMilesInternational,
    'square_statute_miles': SquareMilesInternational,

    'nm2': SquareNauticalMilesInternational,
    'sqnm': SquareNauticalMilesInternational,
    'sq_nm': SquareNauticalMilesInternational,
    'nmi2': SquareNauticalMilesInternational,
    'sqnmi': SquareNauticalMilesInternational,
    'sq_nmi': SquareNauticalMilesInternational,
    'square_nautical_miles': SquareNauticalMilesInternational,
    'square_nautical_miles_international': SquareNauticalMilesInternational,

    'yd2': SquareYardsInternational,
    'sqyd': SquareYardsInternational,
    'sq_yd': SquareYardsInternational,
    'square_yards': SquareYardsInternational,
    'square_yards_int': SquareYardsInternational,
    'square_yards_international': SquareYardsInternational,

    'ft2': SquareFeetInternational,
    'sqft': SquareFeetInternational,
    'sq_ft': SquareFeetInternational,
    'square_feet': SquareFeetInternational,
    'square_feet_int': SquareFeetInternational,
    'square_feet_international': SquareFeetInternational,
    'square_foot': SquareFeetInternational,
    'square_foot_int': SquareFeetInternational,
    'square_foot_international': SquareFeetInternational,

    'square_miles_us': SquareMilesUS,
    'square_us_survey_miles': SquareMilesUS,

    'square_nautical_miles_us': SquareNauticalMilesUS,
    'square_us_nautical_miles': SquareNauticalMilesUS,

    'square_yards_us': SquareYardsUS,
    'square_us_survey_yards': SquareYardsUS,

    'square_feet_us': SquareFeetUS,
    'square_us_survey_feet': SquareFeetUS,
    'square_foot_us': SquareFeetUS,
    'square_us_survey_foot': SquareFeetUS,

    'ha': Hectares,
    'hectares': Hectares,
    'hectare': Hectares,
    'ac': AcresInternational,
    'acres': AcresInternational,
    'acre': AcresInternational,
    'acres_int': AcresInternational,
    'acres_international': AcresInternational,
    'acres_us': AcresUS,
    'us_acres': AcresUS,
}


AREAL_UNIT_CLASS_MAP.update(
    {k.replace(UNDERSCORE, SPACE): v for k, v in AREAL_UNIT_CLASS_MAP.items()})
AREAL_UNIT_CLASS_MAP.update(
    {k.replace(UNDERSCORE, EMPTY): v for k, v in AREAL_UNIT_CLASS_MAP.items()})
AREAL_UNIT_CLASS_MAP.update(
    {k.replace('square', 'sq'): v for k, v in AREAL_UNIT_CLASS_MAP.items()})
AREAL_UNIT_CLASS_MAP.update(
    {k.replace('2', '^2'): v for k, v in AREAL_UNIT_CLASS_MAP.items()})
AREAL_UNIT_CLASS_MAP.update(
    {k.replace('2', '**2'): v for k, v in AREAL_UNIT_CLASS_MAP.items()})
AREAL_UNIT_CLASS_MAP.update(
    {k.replace('2', ' ** 2'): v for k, v in AREAL_UNIT_CLASS_MAP.items()})


LINEAR_UNIT_CLASS_MAP: dict[str, type[UNIT]] = {
    'ft': FeetInternational,
    'feet': FeetInternational,
    'foot': FeetInternational,
    'feet_int': FeetInternational,
    'foot_int': FeetInternational,
    'feet_international': FeetInternational,
    'foot_international': FeetInternational,
    'us_survey_foot': FeetUS,
    'us_survey_feet': FeetUS,
    'feet_us': FeetUS,
    'foot_us': FeetUS,
    'us_feet': FeetUS,
    'us_foot': FeetUS,

    'km': Kilometers,
    'kms': Kilometers,
    'kilometers': Kilometers,
    'kilometres': Kilometers,
    'kilometre': Kilometers,
    'kilometer': Kilometers,

    'm': Meters,
    'ms': Meters,
    'meters': Meters,
    'metres': Meters,
    'meter': Meters,
    'metre': Meters,

    'mi': MilesInternational,
    'miles': MilesInternational,
    'mile': MilesInternational,
    'miles_int': MilesInternational,
    'mile_int': MilesInternational,
    'miles_international': MilesInternational,
    'mile_international': MilesInternational,
    'statute_miles': StatuteMiles,
    'statute_mile': StatuteMiles,
    'us_survey_miles': MilesUS,
    'us_survey_mile': MilesUS,
    'miles_us': MilesUS,
    'mile_us': MilesUS,
    'us_miles': MilesUS,
    'us_mile': MilesUS,

    'nm': NauticalMilesInternational,
    'nautical_miles': NauticalMilesInternational,
    'nautical_mile': NauticalMilesInternational,
    'nautical_miles_international': NauticalMilesInternational,
    'nautical_mile_international': NauticalMilesInternational,
    'nautical_miles_us': NauticalMilesUS,
    'nautical_mile_us': NauticalMilesUS,
    'us_nautical_miles': NauticalMilesUS,
    'us_nautical_mile': NauticalMilesUS,

    'yd': YardsInternational,
    'yds': YardsInternational,
    'yards': YardsInternational,
    'yard': YardsInternational,
    'yards_int': YardsInternational,
    'yard_int': YardsInternational,
    'yards_international': YardsInternational,
    'yard_international': YardsInternational,
    'us_survey_yards': YardsUS,
    'us_survey_yard': YardsUS,
    'yards_us': YardsUS,
    'yard_us': YardsUS,
    'us_yards': YardsUS,
    'us_yard': YardsUS,

    'dd': DecimalDegrees,
    'deg': DecimalDegrees,
    'degrees': DecimalDegrees,
    'degree': DecimalDegrees,
    'decimal_degrees': DecimalDegrees,
    'decimal_degree': DecimalDegrees,
}


LINEAR_UNIT_CLASS_MAP.update(
    {k.replace(UNDERSCORE, SPACE): v for k, v in LINEAR_UNIT_CLASS_MAP.items()})
LINEAR_UNIT_CLASS_MAP.update(
    {k.replace(UNDERSCORE, EMPTY): v for k, v in LINEAR_UNIT_CLASS_MAP.items()})


LINEAR_NAME_TO_AREAL_CLASS_MAP: dict[str, type[ArealUnit]] = {
    'ft': SquareFeetInternational,
    'feet': SquareFeetInternational,
    'foot': SquareFeetInternational,
    'feet_int': SquareFeetInternational,
    'foot_int': SquareFeetInternational,
    'feet_international': SquareFeetInternational,
    'foot_international': SquareFeetInternational,
    'us_survey_foot': SquareFeetUS,
    'us_survey_feet': SquareFeetUS,
    'feet_us': SquareFeetUS,
    'foot_us': SquareFeetUS,
    'us_feet': SquareFeetUS,
    'us_foot': SquareFeetUS,

    'km': SquareKilometres,
    'kms': SquareKilometres,
    'kilometers': SquareKilometres,
    'kilometres': SquareKilometres,
    'kilometre': SquareKilometres,
    'kilometer': SquareKilometres,

    'm': SquareMetres,
    'ms': SquareMetres,
    'meters': SquareMetres,
    'metres': SquareMetres,
    'meter': SquareMetres,
    'metre': SquareMetres,

    'mi': SquareMilesInternational,
    'miles': SquareMilesInternational,
    'mile': SquareMilesInternational,
    'miles_int': SquareMilesInternational,
    'mile_int': SquareMilesInternational,
    'miles_international': SquareMilesInternational,
    'mile_international': SquareMilesInternational,
    'statute_miles': SquareStatuteMiles,
    'statute_mile': SquareStatuteMiles,
    'us_survey_miles': SquareMilesUS,
    'us_survey_mile': SquareMilesUS,
    'miles_us': SquareMilesUS,
    'mile_us': SquareMilesUS,
    'us_miles': SquareMilesUS,
    'us_mile': SquareMilesUS,

    'nm': SquareNauticalMilesInternational,
    'nautical_miles': SquareNauticalMilesInternational,
    'nautical_mile': SquareNauticalMilesInternational,
    'nautical_miles_international': SquareNauticalMilesInternational,
    'nautical_mile_international': SquareNauticalMilesInternational,
    'nautical_miles_us': SquareNauticalMilesUS,
    'nautical_mile_us': SquareNauticalMilesUS,
    'us_nautical_miles': SquareNauticalMilesUS,
    'us_nautical_mile': SquareNauticalMilesUS,

    'yd': SquareYardsInternational,
    'yds': SquareYardsInternational,
    'yards': SquareYardsInternational,
    'yard': SquareYardsInternational,
    'yards_int': SquareYardsInternational,
    'yard_int': SquareYardsInternational,
    'yards_international': SquareYardsInternational,
    'yard_international': SquareYardsInternational,
    'us_survey_yards': SquareYardsUS,
    'us_survey_yard': SquareYardsUS,
    'yards_us': SquareYardsUS,
    'yard_us': SquareYardsUS,
    'us_yards': SquareYardsUS,
    'us_yard': SquareYardsUS,
}


LINEAR_NAME_TO_AREAL_CLASS_MAP.update(
    {k.replace(UNDERSCORE, SPACE): v
     for k, v in LINEAR_NAME_TO_AREAL_CLASS_MAP.items()})
LINEAR_NAME_TO_AREAL_CLASS_MAP.update(
    {k.replace(UNDERSCORE, EMPTY): v
     for k, v in LINEAR_NAME_TO_AREAL_CLASS_MAP.items()})


if __name__ == '__main__':  # pragma: no cover
    pass
