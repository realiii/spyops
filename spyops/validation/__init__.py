# -*- coding: utf-8 -*-
"""
Validation
"""


from functools import partial

from spyops.shared.keywords import OPERATOR, SOURCE, TARGET
from spyops.shared.field import NUMBERS
from spyops.validation.container import ValidateGeopackage, ValidateValues
from spyops.validation.crs import (
    ValidateSupportedCRS, ValidateCoordinateSystem, ValidateTransform)
from spyops.validation.element import (
    ValidateElement, ValidateElements, ValidateFeatureClass,
    ValidateFeatureClasses, ValidateOverwriteInput, ValidateTable)
from spyops.validation.enumish import (
    ValidateDissolveOption, ValidateGeometryGroupOption, ValidateGroupOption,
    ValidateIntFlagEnumeration, ValidateSideOption, ValidateStrEnumeration,
    ValidateGeometryAttribute, ValidateOutputType)
from spyops.validation.field import (
    ValidateCompatibleFields, ValidateDistance, ValidateField,
    ValidateGeometryDimension, ValidatePlacement, ValidateSchema,
    ValidateSortField, ValidateStatisticField)
from spyops.validation.file import ValidateFile
from spyops.validation.geom import ValidatePoint
from spyops.validation.range import ValidateRange
from spyops.validation.result import ValidateResult
from spyops.validation.setting import ValidateTolerance, ValidateXYTolerance
from spyops.validation.unit import ValidateArealUnit, ValidateLinearUnit


# NOTE aliases, decorators look better as snake case
validate_areal_unit = ValidateArealUnit
validate_compatible_fields = ValidateCompatibleFields
validate_coordinate_system = ValidateCoordinateSystem
validate_dissolve_option = ValidateDissolveOption
validate_distance = ValidateDistance
validate_element = ValidateElement
validate_elements = ValidateElements
validate_feature_class = ValidateFeatureClass
validate_feature_classes = ValidateFeatureClasses
validate_field = ValidateField
validate_file = ValidateFile
validate_geometry_attribute = ValidateGeometryAttribute
validate_geometry_dimension = ValidateGeometryDimension
validate_geometry_group_option = ValidateGeometryGroupOption
validate_geopackage = ValidateGeopackage
validate_group_option = ValidateGroupOption
validate_int_flag_enumeration = ValidateIntFlagEnumeration
validate_linear_unit = ValidateLinearUnit
validate_output_type = ValidateOutputType
validate_overwrite_input = ValidateOverwriteInput
validate_placement = ValidatePlacement
validate_point = ValidatePoint
validate_range = ValidateRange
validate_result = ValidateResult
validate_schema = ValidateSchema
validate_side_option = ValidateSideOption
validate_sort_field = ValidateSortField
validate_statistic_field = ValidateStatisticField
validate_str_enumeration = ValidateStrEnumeration
validate_supported_crs = ValidateSupportedCRS
validate_table = ValidateTable
validate_tolerance = ValidateTolerance
validate_transform = ValidateTransform
validate_values = ValidateValues
validate_xy_tolerance = ValidateXYTolerance


# NOTE commonly used configurations
validate_operator_feature_class = partial(validate_feature_class, name=OPERATOR)
validate_overwrite_source = partial(validate_overwrite_input, TARGET, SOURCE)
validate_source_feature_class = partial(validate_feature_class, name=SOURCE)
validate_source_element = partial(validate_element, name=SOURCE)
validate_source_numeric_field = partial(
    validate_field, single=True, element_name=SOURCE, data_types=NUMBERS)
validate_source_table = partial(validate_table, name=SOURCE)
validate_target_element = partial(
    validate_element, name=TARGET, exists=False, is_output=True)
validate_target_feature_class = partial(
    validate_feature_class, name=TARGET, exists=False, is_output=True)
validate_target_table = partial(
    validate_table, name=TARGET, exists=False, is_output=True)


if __name__ == '__main__':  # pragma: no cover
    pass
