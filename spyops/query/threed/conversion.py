# -*- coding: utf-8 -*-
"""
Queries for Conversion
"""


from functools import cached_property, partial
from operator import itemgetter
from typing import Callable, TYPE_CHECKING

from fudgeo.enumeration import ShapeType

from spyops.environment.core import HasZM, ZMConfig, zm_config
from spyops.geometry.zassign import GEOMETRY_ASSIGN_Z
from spyops.query.base import BaseQuerySelect
from spyops.shared.element import create_feature_class
from spyops.shared.field import add_orig_fid
from spyops.shared.hint import FIELDS


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass, Field


class QueryFeatureTo3DByAttribute(BaseQuerySelect):
    """
    Query Feature to 3D by Attribute
    """
    def __init__(self, source: 'FeatureClass', target: 'FeatureClass',
                 height_field: 'Field', where_clause: str) -> None:
        """
        Initialize the QueryFeatureTo3DByAttribute class
        """
        super().__init__(source, target=target, where_clause=where_clause)
        self._height_field: Field = height_field
    # End init built-in

    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields and add ORIG_FID
        """
        return add_orig_fid(self.source)
    # End _get_unique_fields method

    def _create_feature_class(self, shape_type: ShapeType,
                              has_zm: HasZM) -> 'FeatureClass':
        """
        Create Feature Class with the configured output dimensions
        """
        # noinspection bad-argument-type
        return create_feature_class(
            geopackage=self._target.geopackage, name=self._target.name,
            shape_type=shape_type, fields=self._get_unique_fields(),
            srs=self.spatial_reference_system, override_zm=True,
            z_enabled=has_zm.has_z, m_enabled=has_zm.has_m)
    # End _create_feature_class method

    @property
    def select(self) -> str:
        """
        Select from Source including FID
        """
        return self.select_with_fid
    # End select property

    @property
    def height_getter(self) -> itemgetter:
        """
        Height Getter
        """
        names = [f.name.casefold() for f in self._get_unique_fields()]
        # NOTE offset by 1 to account for the geometry field
        index = names.index(self._height_field.name.casefold()) + 1
        return itemgetter(index)
    # End height_getter property

    @cached_property
    def zm_config(self) -> 'ZMConfig':
        """
        ZM Configuration

        Always generating a Z enabled feature class regardless of the input
        feature class dimensions, react to M enabled in the source and the
        possible override of this within environment settings.
        """
        zm = zm_config(self.source)
        diff_z = not self.source.has_z
        diff_m = self.source.has_m != zm.m_enabled
        return ZMConfig(
            is_different=diff_z or diff_m, z_enabled=True,
            m_enabled=zm.m_enabled)
    # End zm_config property

    @property
    def _has_zm(self) -> HasZM:
        """
        Has ZM
        """
        return HasZM(has_z=True, has_m=self.zm_config.m_enabled)
    # End _has_zm property

    @property
    def assigner(self) -> Callable:
        """
        Assignment Function
        """
        func = GEOMETRY_ASSIGN_Z[self.source.shape_type]
        return partial(func, has_m=self.source.has_m)
    # End assigner property
# End QueryFeatureTo3DByAttribute class


if __name__ == '__main__':  # pragma: no cover
    pass
