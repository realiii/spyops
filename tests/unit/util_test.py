# -*- coding: utf-8 -*-
"""
Tests for unit utilities
"""
from pyproj import CRS
from pytest import mark, approx, raises

from spyops.unit.area import (
    AcresInternational, SquareFeetInternational,
    SquareKilometres, SquareMetres)
from spyops.unit.enumeration import AreaUnit, LengthUnit
from spyops.unit.util import (
    areal_unit_from_number, get_linear_unit_conversion_factor,
    get_unit_conversion, get_unit_name, unit_factory, linear_unit_from_number)
from spyops.unit.linear import (
    DecimalDegrees, FeetInternational, FeetUS,
    Kilometres, Metres)


pytestmark = [mark.unit]


@mark.parametrize('from_name, to_name, expected', [
    ('metre', 'metre', 1.),
    ('metre', 'foot', 3.280839895013123),
    ('metre', 'US survey foot', 3.2808333333333355),
    ('foot', 'foot', 1.),
    ('foot', 'metre', 0.3048),
    ('foot', 'US survey foot', 0.9999980000000006),
    ('US survey foot', 'US survey foot', 1.),
    ('US survey foot', 'foot', 1.0000020000039993),
    ('US survey foot', 'metre', 0.304800609601219),
])
def test_get_linear_unit_conversion_factor(from_name, to_name, expected):
    """
    Test get linear unit conversion factor
    """
    assert approx(get_linear_unit_conversion_factor(from_name, to_name), abs=10 ** -6) == expected
# End test_get_linear_unit_conversion_factor function


class TestGetUnitConversion:
    """
    Test get_unit_conversion
    """
    @mark.parametrize('from_unit, to_unit', [
        (LengthUnit.FEET_US, AreaUnit.SQUARE_MILES_US),
        (AreaUnit.HECTARES, LengthUnit.METERS),
    ])
    def test_bad_inputs(self, from_unit, to_unit):
        """
        Test bad inputs into get_unit_conversion
        """
        with raises(TypeError):
            get_unit_conversion(from_unit, to_unit)
    # End test_bad_inputs method

    def test_length(self):
        """
        Test length conversions
        """
        values = [get_unit_conversion(item, LengthUnit.METERS)
                  for item in LengthUnit]
        assert approx(values, abs=0.000001) == [
            1000.0, 1.0, 1609.344, 1852.0, 0.9144, 0.3048, 1609.344, 1609.344,
            0.9144, 0.3048, 1609.34721869444, 1853.248, 0.9144018288036576,
            0.304800609601219, 1609.34721869444,
            0.9144018288036576, 0.304800609601219]
    # End test_length method

    def test_area(self):
        """
        Test area conversions
        """
        values = [get_unit_conversion(item, AreaUnit.SQUARE_METERS)
                  for item in AreaUnit]
        assert approx(values, abs=0.000001) == [
            1000000., 1.,
            2589988.110336, 3429904., 0.83612736, 0.09290304,
            2589998.4703195295, 3434528.1495040003, 0.8361307045194736, 0.09290341161327473,
            10000., 4046.8564224, 4046.8726098742472]
    # End test_area method
# End TestGetUnitConversion class


@mark.parametrize('code, use_horizontal, expected', [
    (4326, True, 'degree'),
    (26912, True, 'metre'),
    (32057, True, 'US survey foot'),
    (6655, True, 'metre'),
    (4326, False, None),
    (26912, False, None),
    (32057, False, None),
    (6655, False, 'metre'),
])
def test_get_unit_name(code, use_horizontal, expected):
    """
    Test get unit name
    """
    crs = CRS.from_epsg(code)
    assert get_unit_name(crs, use_horizontal) == expected
# End test_get_unit_name function


@mark.parametrize('value, expected, metres', [
    ('5 metres', Metres(5), 5),
    ('6 METRES', Metres(6), 6),
    ('7 Metres', Metres(7), 7),
    ('8 Metres', Metres(8), 8),
    ('9 Metre', Metres(9), 9),
    ('9   Metre', Metres(9), 9),
    ('  9   Metre', Metres(9), 9),
    ('10 m', Metres(10), 10),
    ('11 km', Kilometres(11), 11_000),
    ('12 km', Kilometres(12), 12_000),
    ('13 kilometres', Kilometres(13), 13_000),
    ('123.456 feet', FeetInternational(123.456), 37.6),
    ('123.456 feet', FeetInternational(123.456), 37.6),
    ('543.210 us survey feet', FeetUS(543.210), 165.57),
    ('-543.210 foot_us', FeetUS(-543.210), -165.57),
    ('-543.210 foot us', FeetUS(-543.210), -165.57),
    ('-543.210 feet us', FeetUS(-543.210), -165.57),
    ('1.0 decimal degrees', DecimalDegrees(1.), None),
    ('45.5 decimal degree', DecimalDegrees(45.5), None),
    ('90 dd', DecimalDegrees(90), None),
    ('1.234 deg', DecimalDegrees(1.234), None),
    ('1.234 degrees', DecimalDegrees(1.234), None),
    ('1.234 degree', DecimalDegrees(1.234), None),
    ('-1.234 degree', DecimalDegrees(-1.234), None),
    ('-10.115 ft**2', SquareFeetInternational(10.115), None),
    ('5 sqkm', SquareKilometres(5), None),
    ('5.4321 acres', AcresInternational(5.4321), None),
])
def test_unit_factory_valid(value, expected, metres):
    """
    Test unit_factory with valid inputs
    """
    result = unit_factory(value)
    assert result == expected
    if metres is not None:
        assert approx(result.metres, abs=0.1) == metres
# End test_unit_factory_valid function


@mark.parametrize('value', [
    None,
    '',
    'sqm',
    'invalid_unit',
    'meter',
    'oo meter',
    123,
    12.34,
    [],
    {},
    object(),
])
def test_unit_factory_invalid(value):
    """
    Test unit_factory with invalid inputs that should return None
    """
    assert unit_factory(value) is None
# End test_unit_factory_invalid function


@mark.parametrize('fc_name, expected', [
    ('hydro_4617_a', DecimalDegrees(100)),
    ('hydro_6654_a', Metres(100)),
    ('hydro_a', DecimalDegrees(100)),
    ('hydro_lcc_a', Metres(100)),
    ('hydro_utm11_a', Metres(100)),
])
def test_linear_unit_from_number(ntdb_zm_small, fc_name, expected):
    """
    Test linear unit from number
    """
    source = ntdb_zm_small[fc_name]
    assert linear_unit_from_number(100, feature_class=source, name='') == expected
# End test_linear_unit_from_number function


@mark.parametrize('fc_name, expected', [
    ('hydro_4617_a', SquareMetres(702181236073.0809)),
    ('hydro_6654_a', SquareMetres(100)),
    ('hydro_a', SquareMetres(702181153979.6403)),
    ('hydro_lcc_a', SquareMetres(100)),
    ('hydro_utm11_a', SquareMetres(100)),
])
def test_areal_unit_from_number(ntdb_zm_small, fc_name, expected):
    """
    Test areal unit from number
    """
    source = ntdb_zm_small[fc_name]
    result = areal_unit_from_number(100, feature_class=source, name='')
    assert isinstance(result, SquareMetres)
    assert approx(result.value, abs=1) == expected.value
# End test_areal_unit_from_number function


if __name__ == '__main__':  # pragma: no cover
    pass
