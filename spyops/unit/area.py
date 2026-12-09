# -*- coding: utf-8 -*-
"""
Area Units
"""


from spyops.unit.enumeration import AreaUnit, LengthUnit
from spyops.unit.linear import LENGTH_UNIT_LUT


AREA_UNIT_LUT: dict[AreaUnit, tuple[str | float, float]] = {
    AreaUnit.ACRES_INTERNATIONAL: ('foot', 43560.),
    AreaUnit.ACRES_US: ('US survey foot', 43560.),
    AreaUnit.HECTARES: ('kilometre', 100.),
    AreaUnit.SQUARE_FEET_INTERNATIONAL: ('foot', 1.),
    AreaUnit.SQUARE_FEET_US: ('US survey foot', 1.),
    AreaUnit.SQUARE_KILOMETERS: ('kilometre', 1.),
    AreaUnit.SQUARE_METERS: ('metre', 1.),
    AreaUnit.SQUARE_MILES_INTERNATIONAL: ('Statute mile', 1.),
    AreaUnit.SQUARE_MILES_US: ('US survey mile', 1.),
    AreaUnit.SQUARE_NAUTICAL_MILES_INTERNATIONAL: ('nautical mile', 1.),
    AreaUnit.SQUARE_NAUTICAL_MILES_US: (
        LENGTH_UNIT_LUT[LengthUnit.NAUTICAL_MILES_US], 1.),
    AreaUnit.SQUARE_YARDS_INTERNATIONAL: ('yard', 1.),
    AreaUnit.SQUARE_YARDS_US: (LENGTH_UNIT_LUT[LengthUnit.YARDS_US], 1.),
}


if __name__ == '__main__':  # pragma: no cover
    pass
