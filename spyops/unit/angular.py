# -*- coding: utf-8 -*-
"""
Angular Unit
"""


from abc import ABCMeta, abstractmethod
from math import degrees, pi
from typing import Any

from spyops.shared.util import safe_float
from spyops.unit.enumeration import AngleUnit


class AbstractAngularUnit(metaclass=ABCMeta):
    """
    Abstract Angular Unit
    """
    def __init__(self, value: str | float, unit: AngleUnit) -> None:
        """
        Initialize the AbstractAngularUnit class
        """
        super().__init__()
        self._value: float | None = safe_float(value)
        self._unit: AngleUnit = unit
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
        if not isinstance(other, AbstractAngularUnit):
            return NotImplemented
        return (self.value == other.value and self.unit == other.unit) or (
                self.radians == other.radians)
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
    def unit(self) -> AngleUnit:
        """
        Unit
        """
        return self._unit
    # End unit property

    @property
    def radians(self) -> float | None:
        """
        Radians
        """
        if self.value is None:
            return None
        # noinspection unsupported-operator
        return self.value * self.factor
    # End radians property

    @property
    def degrees(self) -> float | None:
        """
        Degrees
        """
        if not self.radians:
            return None
        # noinspection bad-argument-type
        return degrees(self.radians)
    # End degrees property

    @property
    @abstractmethod
    def factor(self) -> float:
        """
        Factor to convert unit into radians
        """
        pass
    # End factor property
# End AbstractAngularUnit class


class Radians(AbstractAngularUnit):
    """
    Radians
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the Radians class
        """
        super().__init__(value, unit=AngleUnit.RADIANS)
    # End init built-in

    @property
    def factor(self) -> float:
        """
        Factor
        """
        return 1.
    # End factor property
# End Radians class


class Gradians(AbstractAngularUnit):
    """
    Gradians
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the Gradians class
        """
        super().__init__(value, unit=AngleUnit.GRADIANS)
    # End init built-in

    @property
    def factor(self) -> float:
        """
        Factor
        """
        return pi / 200.
    # End factor property
# End Gradians class


class Mils(AbstractAngularUnit):
    """
    Mils
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the Mils class
        """
        super().__init__(value, unit=AngleUnit.MILS)
    # End init built-in

    @property
    def factor(self) -> float:
        """
        Factor
        """
        return 1 / 1000.
    # End factor property
# End Mils class


class Degrees(AbstractAngularUnit):
    """
    Degrees
    """
    def __init__(self, value: str | float) -> None:
        """
        Initialize the Degrees class
        """
        super().__init__(value, unit=AngleUnit.DEGREES)
    # End init built-in

    @property
    def factor(self) -> float:
        """
        Factor
        """
        return pi / 180.
    # End factor property
# End Degrees class


ANGULAR_UNIT_LUT: dict[AngleUnit, type[Radians | Degrees | Gradians | Mils]] = {
    AngleUnit.RADIANS: Radians,
    AngleUnit.DEGREES: Degrees,
    AngleUnit.GRADIANS: Gradians,
    AngleUnit.MILS: Mils,
}


if __name__ == '__main__':  # pragma: no cover
    pass
