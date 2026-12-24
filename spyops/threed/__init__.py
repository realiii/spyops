# -*- coding: utf-8 -*-
"""
Package Initialization
"""


from spyops.shared.enumeration import DistanceTypeOption, PlacementOption
from spyops.threed.conversion import feature_to_3d_by_attribute
from spyops.threed.features import (
    calculate_missing_z_values, generate_points_along_3d_lines)


__all__ = [
    'calculate_missing_z_values',
    'generate_points_along_3d_lines',

    'feature_to_3d_by_attribute',

    'DistanceTypeOption',
    'PlacementOption',
]


if __name__ == '__main__':  # pragma: no cover
    pass
