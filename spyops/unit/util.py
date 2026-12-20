# -*- coding: utf-8 -*-
"""
Utility Functions
"""


from functools import cache
from typing import Any, Optional, TYPE_CHECKING

from pyproj import get_units_map

from spyops.crs.constant import EPSG
from spyops.crs.util import (
    get_crs_from_source, get_crs_horizontal_component,
    get_crs_vertical_component)
from spyops.shared.exception import CoordinateSystemNotSupportedError
from spyops.shared.hint import ANY_UNIT, NUMBER, UNIT
from spyops.shared.util import nada, safe_float
from spyops.unit.area import AREA_UNIT_LUT, ArealUnit, SquareMetres
from spyops.unit.enumeration import AreaUnit, LengthUnit
from spyops.unit.linear import LENGTH_UNIT_LUT
from spyops.unit.shared import (
    AREAL_UNIT_CLASS_MAP, LINEAR_NAME_TO_AREAL_CLASS_MAP, LINEAR_UNIT_CLASS_MAP)


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass
    from pyproj import CRS
    from pyproj.database import Unit


def get_linear_unit_conversion_factor(from_name: str, to_name: str) -> float:
    """
    Get Linear Unit Conversion Factor
    """
    if from_name == to_name:
        return 1.
    from_unit = _get_unit_by_name(from_name)
    to_unit = _get_unit_by_name(to_name)
    if None in (from_unit, to_unit):
        return 1.
    # noinspection unresolved-references
    return from_unit.conv_factor / to_unit.conv_factor
# End get_linear_unit_conversion_factor function


def get_unit_name(crs: 'CRS', use_horizontal: bool = True) -> str | None:
    """
    Get Unit Name from a CRS
    """
    if use_horizontal:
        crs = get_crs_horizontal_component(crs)
    else:
        crs = get_crs_vertical_component(crs)
    try:
        # noinspection unresolved-references
        return crs.coordinate_system.axis_list[0].unit_name
    except (AttributeError, IndexError):  # pragma: no cover
        return None
# End get_unit_name function


def get_unit_conversion(from_unit: LengthUnit | AreaUnit,
                        to_unit: LengthUnit | AreaUnit) -> float:
    """
    Get Unit Conversion for Length to Length or Area to Area.
    """
    is_length = isinstance(from_unit, LengthUnit)
    if ((is_length and not isinstance(to_unit, LengthUnit)) or
            (not is_length and isinstance(to_unit, LengthUnit))):
        raise TypeError('Cannot convert Length Unit to/from Area Unit')
    if from_unit == to_unit:
        return 1.
    if is_length:
        # noinspection bad-index
        from_factor = get_conv_factor(LENGTH_UNIT_LUT[from_unit])
        # noinspection bad-index
        to_factor = get_conv_factor(LENGTH_UNIT_LUT[to_unit])
        return from_factor / to_factor
    else:
        # noinspection bad-index
        from_value, from_factor = AREA_UNIT_LUT[from_unit]
        from_factor *= get_conv_factor(from_value) ** 2
        # noinspection bad-index
        to_value, to_factor = AREA_UNIT_LUT[to_unit]
        to_factor *= get_conv_factor(to_value) ** 2
        return from_factor / to_factor
# End get_unit_conversion function


def get_conv_factor(value: str | float):
    """
    Get Conversion Factor
    """
    if isinstance(value, str):
        unit = _get_unit_by_name(value)
        if unit is None:
            raise ValueError(f'Unknown unit: {value}')
        return unit.conv_factor
    return value
# End get_conv_factor function


def unit_factory(value: str) -> ANY_UNIT | None:
    """
    Unit Factory for Linear Units, Areal Units, or Decimal Degrees
    """
    if not value:
        return None
    parts = str(value).strip().split(maxsplit=1)
    if len(parts) != 2:
        return None
    value, name = parts
    # noinspection bad-argument-type
    if (value := safe_float(value)) is None:
        return None
    lookups = LINEAR_UNIT_CLASS_MAP, AREAL_UNIT_CLASS_MAP
    adjustments = nada, abs
    for lut, adjust in zip(lookups, adjustments):
        if unit_class := lut.get(name.strip().casefold()):
            return unit_class(adjust(value))
    return None
# End unit_factory function


def _unit_from_number(value: float, *, crs: 'CRS', name: str,
                      base_name: str, fc_name: str, lut: dict[str, Any]) -> Any:
    """
    Unit from Number
    """
    # noinspection bad-assignment
    unit_name: str = get_unit_name(crs)
    if cls := lut.get(unit_name.casefold()):
        return cls(value)
    raise CoordinateSystemNotSupportedError(
        f'{fc_name} has unsupported CRS axis units {unit_name}, '
        f'use a {base_name} object instead of a number for {name}')
# End _unit_from_number function


def linear_unit_from_number(value: NUMBER, feature_class: 'FeatureClass',
                            name: str) -> UNIT:
    """
    Build a Linear Unit or Decimal Degrees from a number and the unit of
    the feature class spatial reference system
    """
    return _unit_from_number(
        value, crs=get_crs_from_source(feature_class), name=name,
        base_name='LinearUnit', fc_name=feature_class.name,
        lut=LINEAR_UNIT_CLASS_MAP)
# End linear_unit_from_number function


def areal_unit_from_number(value: float, feature_class: 'FeatureClass',
                           name: str) -> ArealUnit:
    """
    Build an Areal Unit from a number and the unit of the feature class
    spatial reference system.  Account for geographic coordinate systems
    by converting to square meters.
    """
    crs = get_crs_from_source(feature_class)
    if crs.is_projected:
        return _unit_from_number(
            value, crs=get_crs_from_source(feature_class), name=name,
            base_name='ArealUnit', fc_name=feature_class.name,
            lut=LINEAR_NAME_TO_AREAL_CLASS_MAP)
    else:
        from spyops.environment.util import tolerance_scale_factor
        scale_factor = tolerance_scale_factor(feature_class)
        value /= scale_factor ** 2
    return SquareMetres(value)
# End areal_unit_from_number function


@cache
def _get_unit_by_name(name: str) -> Optional['Unit']:
    """
    Get Unit by unit name
    """
    units = get_units_map(EPSG.casefold(), category='linear')
    return units.get(name)
# End _get_unit_by_name function


if __name__ == '__main__':  # pragma: no cover
    pass
