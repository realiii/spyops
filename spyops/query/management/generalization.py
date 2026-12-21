# -*- coding: utf-8 -*-
"""
Query Classes for management.generalization module
"""


from functools import cached_property, partial
from typing import Callable, TYPE_CHECKING

from fudgeo.enumeration import ShapeType
from pyproj import CRS

from spyops.crs.util import crs_from_srs
from spyops.environment import ANALYSIS_SETTINGS
from spyops.geometry.depart import GEOMETRY_DEPART
from spyops.geometry.elim import eliminate
from spyops.geometry.format import to_shapely
from spyops.geometry.multi import build_dissolved
from spyops.geometry.wa.sp import set_precision
from spyops.query.base import BaseQuerySelect
from spyops.query.management.shared import AbstractQueryDissolveStatistics
from spyops.shared.constant import METRE
from spyops.shared.enumeration import (
    EliminateConditionOption, EliminateMergeOption)
from spyops.shared.field import add_orig_fid, validate_fields
from spyops.shared.hint import FIELDS, XY_TOL
from spyops.unit.util import get_linear_unit_conversion_factor, get_unit_name


if TYPE_CHECKING:  # pragma: no cover
    from sqlite3 import Connection
    from fudgeo import FeatureClass
    from numpy import ndarray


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
                       crs=self._output_crs, area_threshold=self.area,
                       percent_threshold=self._percentage,
                       contained_only=self.contained_only)
    # End eliminator property
# End QueryEliminatePolygonPart class


class QueryEliminate(BaseQuerySelect):
    """
    Query Eliminate
    """
    def __init__(self, source: FeatureClass, target: FeatureClass,
                 expression: str, merge_option: EliminateMergeOption,
                 where_clause: str, xy_tolerance: XY_TOL) -> None:
        """
        Initialize the QueryEliminate class
        """
        super().__init__(source, target=target, where_clause=where_clause,
                         xy_tolerance=xy_tolerance)
        self._expression: str = expression
        self._merge_option: EliminateMergeOption = merge_option
    # End init built-in

    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields and add ORIG_FID
        """
        return add_orig_fid(self.source)
    # End _get_unique_fields method

    @property
    def select(self) -> str:
        """
        Select from Source including FID
        """
        return self.select_with_fid
    # End select property

    def _get_where_clause(self) -> str:
        """
        Get Where Clause
        """
        where_clause = super()._get_where_clause()
        return f'({where_clause}) AND NOT ({self._expression})'
    # End _get_where_clause method

    @property
    def select_polygons(self) -> str:
        """
        Select statement for polygons to be eliminated
        """
        where_clause = self._expression
        fields = validate_fields(self.source, fields=self.source.fields)
        fields = [self.source.primary_key_field, *fields]
        select_names = self._get_select_names(fields)
        if ANALYSIS_SETTINGS.extent:
            return self._make_intersection_query(
                self.source, field_names=select_names, where_clause=where_clause)
        return self._make_select(
            self.source, field_names=select_names, where_clause=where_clause)
    # End select_polygons property

    def _fetch_features_and_geometries(self, connection: 'Connection',
                                       select: str) -> tuple[list, 'ndarray']:
        """
        Fetch features and geometries
        """
        features = connection.execute(select).fetchall()
        return to_shapely(features, transformer=self.source_transformer)
    # End _fetch_features_and_geometries method

    def combine_features(self) -> list:
        """
        Combine Features
        """
        # noinspection bad-context-manager
        with self.source.geopackage.connection as cin:
            features, polygons = self._fetch_features_and_geometries(
                cin, self.select)
            selected_features, selected = self._fetch_features_and_geometries(
                cin, self.select_polygons)
            if not selected_features:
                if self.grid_size:
                    polygons = set_precision(polygons, grid_size=self.grid_size)
                return [(g, attr) for g, (_, *attr) in zip(polygons, features)]
            polygons, indexes, sans_neighbors = eliminate(
                polygons, selected=selected, option=self._merge_option,
                grid_size=self.grid_size)
            results = [(g, attr) for g, (_, *attr) in zip(polygons, features)]
            if not indexes:
                return results
            for idx, poly in zip(indexes, sans_neighbors):
                results.append((poly, selected_features[idx][1:]))
            return results
    # End combine_features method
# End QueryEliminate class


if __name__ == '__main__':  # pragma: no cover
    pass
