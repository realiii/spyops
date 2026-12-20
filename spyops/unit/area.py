# -*- coding: utf-8 -*-
"""
Area Units
"""


from spyops.shared.util import safe_float
from spyops.unit.enumeration import AreaUnit, LengthUnit
from spyops.unit.linear import LENGTH_UNIT_LUT


AREA_UNIT_LUT: dict[AreaUnit, tuple[str | float, float]] = {
    AreaUnit.ACRES_INTERNATIONAL: ('foot', 43560.),
    AreaUnit.ACRES_US: ('US survey foot', 43560.),
    AreaUnit.HECTARES: ('kilometre', 0.01),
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


class ArealUnit:
    """
    Areal Unit
    """
    def __init__(self, value: str | float, unit: AreaUnit) -> None:
        """
        Initialize the ArealUnit class
        """
        super().__init__()
        self._value: float | None = safe_float(value)
        self._unit: AreaUnit = unit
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

    def __eq__(self, other) -> bool:
        """
        Equals Override
        """
        if not isinstance(other, ArealUnit):
            return NotImplemented
        return self.square_metres == other.square_metres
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
    def unit(self) -> AreaUnit:
        """
        Unit
        """
        return self._unit
    # End unit property

    @property
    def square_metres(self) -> float | None:
        """
        Square Metres
        """
        if self.value is None:
            return None
        from spyops.unit.util import get_unit_conversion
        # noinspection unsupported-operator
        return self.value * get_unit_conversion(
            from_unit=self.unit, to_unit=AreaUnit.SQUARE_METERS)
    # End square_metres property
    square_meters = square_metres
# End ArealUnit class


class SquareMetres(ArealUnit):
    """
    Square Metres
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the SquareMetres class
        """
        super().__init__(value, unit=AreaUnit.SQUARE_METERS)
    # End init built-in
# End SquareMetres class


class SquareKilometres(ArealUnit):
    """
    Square Kilometres
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the SquareKilometres class
        """
        super().__init__(value, unit=AreaUnit.SQUARE_KILOMETERS)
    # End init built-in
# End SquareKilometres class


class SquareMilesInternational(ArealUnit):
    """
    Square Miles International
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the SquareMilesInternational class
        """
        super().__init__(value, unit=AreaUnit.SQUARE_MILES_INTERNATIONAL)
    # End init built-in
# End SquareMilesInternational class


class SquareNauticalMilesInternational(ArealUnit):
    """
    Square Nautical Miles International
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the SquareNauticalMilesInternational class
        """
        super().__init__(value, unit=AreaUnit.SQUARE_NAUTICAL_MILES_INTERNATIONAL)
    # End init built-in
# End SquareNauticalMilesInternational class


class SquareYardsInternational(ArealUnit):
    """
    Square Yards International
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the SquareYardsInternational class
        """
        super().__init__(value, unit=AreaUnit.SQUARE_YARDS_INTERNATIONAL)
    # End init built-in
# End SquareYardsInternational class


class SquareFeetInternational(ArealUnit):
    """
    Square Feet International
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the SquareFeetInternational class
        """
        super().__init__(value, unit=AreaUnit.SQUARE_FEET_INTERNATIONAL)
    # End init built-in
# End SquareFeetInternational class


class SquareMilesUS(ArealUnit):
    """
    Square Miles US
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the SquareMilesUS class
        """
        super().__init__(value, unit=AreaUnit.SQUARE_MILES_US)
    # End init built-in
# End SquareMilesUS class


class SquareNauticalMilesUS(ArealUnit):
    """
    Square Nautical Miles US
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the SquareNauticalMilesUS class
        """
        super().__init__(value, unit=AreaUnit.SQUARE_NAUTICAL_MILES_US)
    # End init built-in
# End SquareNauticalMilesUS class


class SquareYardsUS(ArealUnit):
    """
    Square Yards US
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the SquareYardsUS class
        """
        super().__init__(value, unit=AreaUnit.SQUARE_YARDS_US)
    # End init built-in
# End SquareYardsUS class


class SquareFeetUS(ArealUnit):
    """
    Square Feet US
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the SquareFeetUS class
        """
        super().__init__(value, unit=AreaUnit.SQUARE_FEET_US)
    # End init built-in
# End SquareFeetUS class


class Hectares(ArealUnit):
    """
    Hectares
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the Hectares class
        """
        super().__init__(value, unit=AreaUnit.HECTARES)
    # End init built-in
# End Hectares class


class AcresInternational(ArealUnit):
    """
    Acres International
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the AcresInternational class
        """
        super().__init__(value, unit=AreaUnit.ACRES_INTERNATIONAL)
    # End init built-in
# End AcresInternational class


class AcresUS(ArealUnit):
    """
    Acres US
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the AcresUS class
        """
        super().__init__(value, unit=AreaUnit.ACRES_US)
    # End init built-in
# End AcresUS class


SquareFeet = SquareFeetInternational
SquareUSSurveyFeet = SquareFeetUS
SquareKilometers = SquareKilometres
SquareMeters = SquareMetres
SquareMiles = SquareMilesInternational
SquareStatuteMiles = SquareMilesInternational
SquareUSSurveyMiles = SquareMilesUS
SquareNauticalMiles = SquareNauticalMilesInternational
SquareUSNauticalMiles = SquareNauticalMilesUS
SquareYards = SquareYardsInternational
SquareUSSurveyYards = SquareYardsUS
Acres = AcresInternational


if __name__ == '__main__':  # pragma: no cover
    pass
