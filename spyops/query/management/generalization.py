# -*- coding: utf-8 -*-
"""
Query Classes for management.generalization module
"""


from functools import cached_property, partial
from typing import Callable, TYPE_CHECKING

from fudgeo.enumeration import ShapeType
from pyproj import CRS

from spyops.crs.util import crs_from_srs
from spyops.geometry.depart import GEOMETRY_DEPART
from spyops.geometry.multi import build_dissolved
from spyops.query.base import BaseQuerySelect
from spyops.query.management.shared import AbstractQueryDissolveStatistics
from spyops.shared.constant import METRE
from spyops.shared.enumeration import EliminateConditionOption
from spyops.shared.field import add_orig_fid
from spyops.shared.hint import FIELDS
from spyops.unit.util import get_linear_unit_conversion_factor, get_unit_name


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass


class QueryDissolve(AbstractQueryDissolveStatistics):
    """
    Queries for Dissolve
    """
    def _get_builder(self, shape_type: ShapeType) -> Callable:
        """
        Get Builder based on Shape Type
        """
        return partial(
            build_dissolved, shape_type=shape_type, grid_size=self.grid_size)
    # End _get_builder method
# End QueryDissolve class


class QueryEliminatePolygonPart(BaseQuerySelect):
    """
    Query Eliminate Polygon Part
    """
    def __init__(self, source: FeatureClass, target: FeatureClass,
                 condition: EliminateConditionOption, area: float,
                 percentage: float, contained_only: bool,
                 where_clause: str) -> None:
        """
        Initialize the QueryEliminatePolygonPart class
        """
        super().__init__(source, target=target, where_clause=where_clause)
        self._condition: EliminateConditionOption = condition
        self._area: float = area
        self._percentage: float = percentage
        self._contained_only: bool = contained_only
    # End init built-in

    @property
    def area(self) -> float:
        """
        Area, in output coordinate system units when projected, square metres
        for geographic coordinate systems
        """
        if not self._output_crs.is_projected:
            return self._area
        if not (unit_name := get_unit_name(self._output_crs)):
            factor = 1.
        else:
            factor = get_linear_unit_conversion_factor(METRE, unit_name) ** 2
        return self._area * factor
    # End area property

    @cached_property
    def _output_crs(self) -> CRS:
        """
        Output CRS
        """
        # noinspection bad-argument-type
        return crs_from_srs(self.spatial_reference_system)
    # End _output_crs method

    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields and add ORIG_FID
        """
        return add_orig_fid(self.source)
    # End _get_unique_fields method

    def _get_target_shape_type(self) -> ShapeType:
        """
        Get Target Shape Type
        """
        return self.source.shape_type
    # End _get_target_shape_type method

    @property
    def select(self) -> str:
        """
        Select from Source including FID
        """
        return self.select_with_fid
    # End select property

    @property
    def contained_only(self) -> bool:
        """
        Contained Only, only applies to MultiPolygon
        """
        if self.source.shape_type == ShapeType.polygon:
            return True
        return self._contained_only
    # End contained_only property

    @property
    def eliminator(self) -> Callable:
        """
        Eliminator
        """
        return partial(GEOMETRY_DEPART[self.source.shape_type],
                       condition=self._condition,
                       crs=self._output_crs, area_threshold=self._area,
                       percent_threshold=self._percentage,
                       contained_only=self.contained_only)
    # End eliminator property
# End QueryEliminatePolygonPart class


if __name__ == '__main__':  # pragma: no cover
    pass
