# -*- coding: utf-8 -*-
"""
Linear Units
"""


from typing import Any

from spyops.shared.hint import UNIT
from spyops.shared.util import safe_float
from spyops.unit.enumeration import DistanceUnit, LengthUnit


class LinearUnit:
    """
    Linear Unit
    """
    def __init__(self, value: str | float, unit: LengthUnit) -> None:
        """
        Initialize the LinearUnit class
        """
        super().__init__()
        self._value: float | None = safe_float(value)
        self._unit: LengthUnit = unit
    # End init built-in

    def __str__(self) -> str:
        """
        String Representation
        """
        return f'{self.value} {self.unit.value}'
    # End str built-in

    def __repr__(self) -> str:
        """
        Representation Override
        """
        return f'{self.__class__.__name__}({self.value})'
    # End repr built-in

    def __eq__(self, other: Any) -> bool:
        """
        Equals Override
        """
        if not isinstance(other, LinearUnit):
            return NotImplemented
        return (self.value == other.value and self.unit == other.unit) or (
                self.metres == other.metres)
    # End eq built-in

    @property
    def value(self) -> float | None:
        """
        Value
        """
        return self._value

    @value.setter
    def value(self, value: float | None) -> None:
        self._value = value
    # End value property

    @property
    def unit(self) -> LengthUnit:
        """
        Unit
        """
        return self._unit
    # End unit property

    @property
    def metres(self) -> float | None:
        """
        Metres
        """
        if self.value is None:
            return None
        from spyops.unit.util import get_unit_conversion
        # noinspection unsupported-operator
        return self.value * get_unit_conversion(
            from_unit=self.unit, to_unit=LengthUnit.METERS)
    # End metres property
    meters = metres
# End LinearUnit class


class FeetInternational(LinearUnit):
    """
    Feet International
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the FeetInternational class
        """
        super().__init__(value, unit=LengthUnit.FEET_INTERNATIONAL)
    # End init built-in
# End FeetInternational class


class FeetUS(LinearUnit):
    """
    Feet US
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the FeetUS class
        """
        super().__init__(value, unit=LengthUnit.FEET_US)
    # End init built-in
# End FeetUS class


class Kilometres(LinearUnit):
    """
    Kilometres
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the Kilometres class
        """
        super().__init__(value, unit=LengthUnit.KILOMETERS)
    # End init built-in
# End Kilometres class


class Metres(LinearUnit):
    """
    Metres
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the Metres class
        """
        super().__init__(value, unit=LengthUnit.METERS)
    # End init built-in
# End Metres class


class MilesInternational(LinearUnit):
    """
    Miles International
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the MilesInternational class
        """
        super().__init__(value, unit=LengthUnit.MILES_INTERNATIONAL)
    # End init built-in
# End MilesInternational class


class MilesUS(LinearUnit):
    """
    Miles US
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the MilesUS class
        """
        super().__init__(value, unit=LengthUnit.MILES_US)
    # End init built-in
# End MilesUS class


class NauticalMilesInternational(LinearUnit):
    """
    Nautical Miles International
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the NauticalMilesInternational class
        """
        super().__init__(value, unit=LengthUnit.NAUTICAL_MILES_INTERNATIONAL)
    # End init built-in
# End NauticalMilesInternational class


class NauticalMilesUS(LinearUnit):
    """
    Nautical Miles US
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the NauticalMilesUS class
        """
        super().__init__(value, unit=LengthUnit.NAUTICAL_MILES_US)
    # End init built-in
# End NauticalMilesUS class


class YardsInternational(LinearUnit):
    """
    Yards International
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the YardsInternational class
        """
        super().__init__(value, unit=LengthUnit.YARDS_INTERNATIONAL)
    # End init built-in
# End YardsInternational class


class YardsUS(LinearUnit):
    """
    Yards US
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the YardsUS class
        """
        super().__init__(value, unit=LengthUnit.YARDS_US)
    # End init built-in
# End YardsUS class


class DecimalDegrees:
    """
    Decimal Degrees
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the DecimalDegrees class
        """
        super().__init__()
        self._value: float | None = safe_float(value)
    # End init built-in

    def __str__(self) -> str:
        """
        String Representation
        """
        return f'{self.value} dd'
    # End str built-in

    def __repr__(self) -> str:
        """
        Representation Override
        """
        return f'{self.__class__.__name__}({self.value})'
    # End repr built-in

    def __eq__(self, other: Any) -> bool:
        """
        Equals Override
        """
        if not isinstance(other, DecimalDegrees):
            return NotImplemented
        return self.value == other.value
    # End eq built-in

    @property
    def value(self) -> float | None:
        """
        Value
        """
        return self._value

    @value.setter
    def value(self, value: float | None) -> None:
        self._value = value
    # End value property
# End DecimalDegrees class


# Aliases
Feet = FeetInternational
USSurveyFeet = FeetUS
Kilometers = Kilometres
Meters = Metres
Miles = MilesInternational
StatuteMiles = MilesInternational
USSurveyMiles = MilesUS
NauticalMiles = NauticalMilesInternational
USNauticalMiles = NauticalMilesUS
Yards = YardsInternational
USSurveyYards = YardsUS
Degrees = DecimalDegrees


DISTANCE_UNIT_LUT: dict[DistanceUnit, type[UNIT]] = {
    DistanceUnit.KILOMETERS: Kilometers,
    DistanceUnit.METERS: Meters,

    DistanceUnit.MILES_INTERNATIONAL: MilesInternational,
    DistanceUnit.NAUTICAL_MILES_INTERNATIONAL: NauticalMilesInternational,
    DistanceUnit.YARDS_INTERNATIONAL: YardsInternational,
    DistanceUnit.FEET_INTERNATIONAL: FeetInternational,

    DistanceUnit.STATUTE_MILES: StatuteMiles,
    DistanceUnit.MILES: Miles,
    DistanceUnit.YARDS: Yards,
    DistanceUnit.FEET: Feet,

    DistanceUnit.MILES_US: MilesUS,
    DistanceUnit.NAUTICAL_MILES_US: NauticalMilesUS,
    DistanceUnit.YARDS_US: YardsUS,
    DistanceUnit.FEET_US: FeetUS,

    DistanceUnit.US_SURVEY_MILES: USSurveyMiles,
    DistanceUnit.US_SURVEY_YARDS: USSurveyYards,
    DistanceUnit.US_SURVEY_FEET: USSurveyFeet,

    DistanceUnit.DECIMAL_DEGREES: DecimalDegrees,
    DistanceUnit.DEGREES: Degrees,
}


LENGTH_UNIT_LUT: dict[LengthUnit, str | float] = {
    LengthUnit.KILOMETERS: 'kilometre',
    LengthUnit.METERS: 'metre',

    LengthUnit.MILES_INTERNATIONAL: 'Statute mile',
    LengthUnit.NAUTICAL_MILES_INTERNATIONAL: 'nautical mile',
    LengthUnit.YARDS_INTERNATIONAL: 'yard',
    LengthUnit.FEET_INTERNATIONAL: 'foot',

    LengthUnit.STATUTE_MILES: 'Statute mile',
    LengthUnit.MILES: 'Statute mile',
    LengthUnit.YARDS: 'yard',
    LengthUnit.FEET: 'foot',

    LengthUnit.MILES_US: 'US survey mile',
    LengthUnit.NAUTICAL_MILES_US: 1853.248,
    LengthUnit.YARDS_US: 0.9144018288036576,
    LengthUnit.FEET_US: 'US survey foot',

    LengthUnit.US_SURVEY_FEET: 'US survey foot',
    LengthUnit.US_SURVEY_MILES: 'US survey mile',
    LengthUnit.US_SURVEY_YARDS: 0.9144018288036576,
}


if __name__ == '__main__':  # pragma: no cover
    pass
