# -*- coding: utf-8 -*-
"""
Query Classes for analysis.overlay module
"""


from abc import abstractmethod
from collections import defaultdict
from functools import cache, cached_property
from typing import Optional, TYPE_CHECKING

from fudgeo import MemoryGeoPackage
from fudgeo.enumeration import ShapeType
from shapely import MultiPoint
from shapely.constructive import point_on_surface
from shapely.strtree import STRtree

from spyops.environment.base import FeatureClassProxy
from spyops.environment.util import tolerance_scale_factor
from spyops.geometry.config import geometry_config
from spyops.geometry.extent import is_degenerate
from spyops.geometry.vertex import get_midpoints
from spyops.query.analysis.extract import QueryClip
from spyops.query.base import (
    AbstractQueryFeatureClasses, AbstractQueryFeatureClassesPolygon,
    AbstractSpatialAttribute, AbstractSpatialQuery)
from spyops.query.mixin import CountOverlapMixin
from spyops.query.planar import planarize_factory
from spyops.shared.base import QueryConfig
from spyops.shared.constant import EMPTY
from spyops.shared.enumeration import (
    AttributeOption, FieldCompareOption, OutputTypeOption)
from spyops.shared.field import (
    common_fields, make_field_names, make_fields_nullable, make_unique_fields,
    validate_fields)
from spyops.shared.hint import (
    ELEMENT, FEATURE_CLASSES, FIELDS, GRID_SIZE, XY_TOL)
from spyops.shared.records import process_disjoint


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass, Field, Table
    from shapely.geometry.base import BaseGeometry


class QueryErase(QueryClip):
    """
    Queries for Erase
    """
    def process_disjoint(self) -> None:
        """
        Process Disjoint
        """
        query = QueryConfig(
            source=self.source, target=self.target,
            disjoint=self.select_disjoint, insert=self.insert,
            config=self.geometry_config, transformer=self.source_transformer)
        process_disjoint(query=query, grid_size=self.grid_size)
    # End process_disjoint method
# End QueryErase class


class ClassicMixin:
    """
    Mixin for Shared Classic Capabilities
    """
    # noinspection unresolved-references
    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields and Rename Primary Key Columns if included
        """
        if self._attr_option == AttributeOption.ALL:
            src_fields = self._get_fields(self.source)[1:]
            op_fields = self._get_fields(self.operator)[1:]
            op_fields = make_unique_fields(src_fields, op_fields)
            fields = [*src_fields, *op_fields]
        elif self._attr_option == AttributeOption.ONLY_FID:
            fields = [self.output_fid_source, self.output_fid_operator]
        else:
            src_fields = self._get_fields(self.source)[1:]
            op_fields = self._get_fields(self.operator)[1:]
            op_fields = make_unique_fields(src_fields, op_fields)
            fields = [*src_fields, *op_fields]
        return self._make_fields_nullable(fields)
    # End _get_unique_fields method

    # noinspection unresolved-references
    @cache
    def _field_names_and_count(self, element: ELEMENT) -> tuple[int, str, str]:
        """
        Override field names for Selection -- ignore insert names and count
        """
        fields = self._get_fields(element)[1:]
        select_names = make_field_names(fields)
        element: 'FeatureClass'
        geom_type = self._get_geom_col_and_type(element)
        return 0, EMPTY, self._concatenate(geom_type, select_names)
    # End _field_names_and_count method

    # noinspection unresolved-references
    def _get_fields(self, element: ELEMENT) -> FIELDS:
        """
        Get Fields from Element based on Attribute Option
        """
        if self._attr_option in (AttributeOption.ALL, AttributeOption.SANS_FID):
            fields = validate_fields(element, fields=element.fields)
        else:
            if element is self.source:
                fields = [self.output_fid_source]
            else:
                fields = [self.output_fid_operator]
        if self._attr_option in (AttributeOption.ALL, AttributeOption.ONLY_FID):
            fields = [element.primary_key_field, *fields]
        # noinspection bad-return
        return fields
    # End _get_fields method

    # noinspection unresolved-references
    @property
    def input_fid_source(self) -> 'Field':
        """
        Input FID for Source
        """
        return self._input_fid_source
    # End input_fid_source property

    # noinspection unresolved-references
    @property
    def input_fid_operator(self) -> 'Field':
        """
        Input FID for Operator
        """
        return self._input_fid_operator
    # End input_fid_operator property
# End ClassicMixin class


class QueryIntersectPairwise(AbstractSpatialAttribute):
    """
    Queries for Intersect (Pairwise)
    """
    def __init__(self, source: 'FeatureClass', target: 'FeatureClass',
                 operator: 'FeatureClass', *, attribute_option: AttributeOption,
                 output_type_option: OutputTypeOption,
                 xy_tolerance: XY_TOL) -> None:
        """
        Initialize the QueryIntersectPairwise class
        """
        super().__init__(
            source=source, target=target, operator=operator,
            attribute_option=attribute_option, where_clause=EMPTY,
            xy_tolerance=xy_tolerance)
        self._output_type_option: OutputTypeOption = output_type_option
    # End init built-in

    def _get_target_shape_type(self) -> ShapeType:
        """
        Get Target Shape Type based on Output Type Option and Source Shape Type
        """
        if self._output_type_option == OutputTypeOption.LINE:
            if self.source.is_multi_part:
                return ShapeType.multi_linestring
            return ShapeType.linestring
        elif self._output_type_option == OutputTypeOption.POINT:
            if self.source.is_multi_part:
                return ShapeType.multi_point
            return ShapeType.point
        return self.source.shape_type
    # End _get_target_shape_type method
# End QueryIntersectPairwise class


class QueryIntersectClassic(ClassicMixin, QueryIntersectPairwise):
    """
    Queries for Intersect (Classic)
    """
    def __init__(self, source: 'FeatureClass', target: 'FeatureClass',
                 operator: 'FeatureClass', *,
                 attribute_option: AttributeOption,
                 output_type_option: OutputTypeOption,
                 xy_tolerance: XY_TOL) -> None:
        """
        Initialize the QueryIntersectClassic class
        """
        source, source_fid, operator, operator_fid = planarize_factory(
            source, operator=operator, use_full_extent=False,
            xy_tolerance=xy_tolerance)
        super().__init__(
            source=source, target=target, operator=operator,
            attribute_option=attribute_option, xy_tolerance=xy_tolerance,
            output_type_option=output_type_option)
        self._input_fid_source: 'Field' = source_fid
        self._input_fid_operator: 'Field' = operator_fid
    # End init built-in
# End QueryIntersectClassic class


class QueryUnionPairwise(QueryIntersectPairwise):
    """
    Queries for the intersection portion of Union (Pairwise).  The target
    feature class should already exist and may or may not have features
    depending on the results of symmetrical difference.
    """
    def __init__(self, source: 'FeatureClass', operator: 'FeatureClass',
                 target: 'FeatureClass', *,
                 attribute_option: AttributeOption,
                 xy_tolerance: XY_TOL, **kwargs) -> None:
        """
        Initialize the QueryUnionPairwise class
        """
        super().__init__(
            source=source, target=target, operator=operator,
            attribute_option=attribute_option, xy_tolerance=xy_tolerance,
            output_type_option=OutputTypeOption.SAME)
    # End init built-in

    def _make_fields_nullable(self, fields: FIELDS) -> FIELDS:
        """
        Make Fields Nullable
        """
        return make_fields_nullable(fields, in_place=False)
    # End _make_fields_nullable method

    @property
    def target(self) -> 'FeatureClass':
        """
        Target
        """
        return self.target_full
    # End target property

    @property
    def target_full(self) -> 'FeatureClass':
        """
        Target Full
        """
        return self._target
    # End target_full property

    @property
    def target_empty(self) -> 'FeatureClass':
        """
        Target Empty
        """
        return self._target
    # End target_empty property
# End QueryUnionPairwise class


class QueryUnionClassic(ClassicMixin, QueryUnionPairwise):
    """
    Queries for the intersection portion of Union (Classic). The source and
    operator feature classes must already be planarized and coming from
    symmetrical difference, need to do it in this order since the
    symmetrical difference planarizing process retains the full extent of
    the source and operator feature classes.
    """
    def __init__(self, source: 'FeatureClass', source_fid: 'Field',
                 operator: 'FeatureClass', operator_fid: 'Field',
                 target: 'FeatureClass', *,
                 attribute_option: AttributeOption,
                 xy_tolerance: XY_TOL) -> None:
        """
        Initialize the QueryUnionClassic class
        """
        super().__init__(
            source=source, target=target, operator=operator,
            attribute_option=attribute_option, xy_tolerance=xy_tolerance)
        self._input_fid_source: 'Field' = source_fid
        self._input_fid_operator: 'Field' = operator_fid
    # End init built-in
# End QueryUnionClassic class


class BaseQuerySymmetricalDifference(AbstractSpatialAttribute):
    """
    Base Query Symmetrical Difference
    """
    @property
    def _disjoint_source(self) -> str:
        """
        Select Disjoint Features from Source (already available, this is
        just an alias)
        """
        return self.select_disjoint
    # End _disjoint_source property

    @property
    def _disjoint_operator(self) -> str:
        """
        Select Disjoint Features from Operator
        """
        return self._make_disjoint_select(self.operator)
    # End _disjoint_operator property

    def _make_fields_nullable(self, fields: FIELDS) -> FIELDS:
        """
        Make Fields Nullable
        """
        return make_fields_nullable(fields, in_place=False)
    # End _make_fields_nullable method

    def _get_insert_fields(self, element: 'FeatureClass') -> FIELDS:
        """
        Get Fields for Disjoint Insert Statements
        """
        is_source = element is self.source
        if self._attr_option == AttributeOption.ALL:
            _, *src_fields = self._get_fields(self.source)
            _, *op_fields = self._get_fields(self.operator)
            src_fields = [self.output_fid_source, *src_fields]
            if is_source:
                return src_fields
            else:
                op_fields = make_unique_fields(src_fields, op_fields)
                return [self.output_fid_operator, *op_fields]
        elif self._attr_option == AttributeOption.ONLY_FID:
            if is_source:
                return self.output_fid_source,
            else:
                return self.output_fid_operator,
        else:
            src_fields = self._get_fields(self.source)
            if is_source:
                return src_fields
            else:
                op_fields = self._get_fields(self.operator)
                return make_unique_fields(src_fields, op_fields)
    # End _get_insert_fields method

    @property
    def _insert_source(self) -> str:
        """
        Insert statement for use with Disjoint Source Features and Target
        """
        return self._build_insert(
            self.target_empty, fields=self._get_insert_fields(self.source))
    # End _insert_source property

    @property
    def _insert_operator(self) -> str:
        """
        Insert statement for use with Disjoint Operator Features and Target
        """
        return self._build_insert(
            self.target_empty, fields=self._get_insert_fields(self.operator))
    # End _insert_operator property

    @property
    def target(self) -> 'FeatureClass':
        """
        Target
        """
        return self.target_full
    # End target property

    @cached_property
    def target_full(self) -> 'FeatureClass':
        """
        Target Full
        """
        process_disjoint(self.source_config, grid_size=self.grid_size)
        process_disjoint(self.operator_config, grid_size=self.grid_size)
        return self.target_empty
    # End target_full property

    @property
    def source_config(self) -> QueryConfig:
        """
        Source Query Configuration
        """
        target = self.target_empty
        config = geometry_config(target, cast_geom=self.zm_config.is_different)
        return QueryConfig(
            source=self.source, target=target, config=config,
            disjoint=self._disjoint_source, insert=self._insert_source,
            transformer=self.source_transformer)
    # End source_config property

    @property
    def operator_config(self) -> QueryConfig:
        """
        Operator Query Configuration
        """
        target = self.target_empty
        config = geometry_config(target, cast_geom=self.zm_config.is_different)
        return QueryConfig(
            source=self.operator, target=target, config=config,
            disjoint=self._disjoint_operator, insert=self._insert_operator,
            transformer=self.operator_transformer)
    # End operator_config property
# End BaseQuerySymmetricalDifference class


class QuerySymmetricalDifferencePairwise(BaseQuerySymmetricalDifference):
    """
    Query Symmetrical Difference Pairwise
    """
# End QuerySymmetricalDifferencePairwise class


class QuerySymmetricalDifferenceClassic(
        ClassicMixin, BaseQuerySymmetricalDifference):
    """
    Query Symmetrical Difference Classic
    """
    def __init__(self, source: 'FeatureClass', target: 'FeatureClass',
                 operator: 'FeatureClass', *, attribute_option: AttributeOption,
                 xy_tolerance: XY_TOL, **kwargs) -> None:
        """
        Initialize the QuerySymmetricalDifferenceClassic class
        """
        source, source_fid, operator, operator_fid = planarize_factory(
            source, operator=operator, use_full_extent=True,
            xy_tolerance=xy_tolerance)
        super().__init__(
            source=source, target=target, operator=operator,
            attribute_option=attribute_option, where_clause=EMPTY,
            xy_tolerance=xy_tolerance)
        self._input_fid_source: 'Field' = source_fid
        self._input_fid_operator: 'Field' = operator_fid
    # End init built-in

    def _get_insert_fields(self, element: 'FeatureClass') -> FIELDS:
        """
        Get Fields for Disjoint Insert Statements
        """
        fields = super()._get_insert_fields(element)
        if len(fields) == 1:
            return fields
        return fields[1:]
    # End _get_insert_fields method
# End QuerySymmetricalDifferenceClassic class


class QueryCountOverlappingFeaturesPolygon(
        CountOverlapMixin, AbstractQueryFeatureClassesPolygon):
    """
    Query Count Overlapping Features - Polygon
    """
    def __init__(self, source: FEATURE_CLASSES, target: 'FeatureClass',
                 min_count: int, overlap: Optional['Table'],
                 xy_tolerance: XY_TOL) -> None:
        """
        Initialize the QueryCountOverlappingFeaturesPolygon class
        """
        super().__init__(source, target=target, xy_tolerance=xy_tolerance)
        self._min_count: int = min_count
        self._overlap: Optional['Table'] = overlap
    # End init built-in

    @staticmethod
    def _make_tree(planarized: list) -> STRtree:
        """
        Make Tree from Planarized geometries
        """
        return STRtree(point_on_surface(planarized))
    # End _make_tree method
# End QueryCountOverlappingFeaturesPolygon class


class AbstractQueryFeatureClassesGeneral(
        CountOverlapMixin, AbstractQueryFeatureClasses):
    """
    Abstract Query Feature Classes General
    """
    def __init__(self, source: FEATURE_CLASSES, target: 'FeatureClass',
                 min_count: int, overlap: Optional['Table'],
                 xy_tolerance: XY_TOL) -> None:
        """
        Initialize the AbstractQueryFeatureClassesGeneral class
        """
        super().__init__(source, target=target, xy_tolerance=xy_tolerance)
        self._min_count: int = min_count
        self._overlap: Optional['Table'] = overlap
    # End init built-in
    
    @staticmethod
    @abstractmethod
    def _make_tree(planarized: list) -> STRtree:
        """
        Make Tree from Planarized geometries
        """
        pass
    # End _make_tree method

    def build_features(self) -> list[tuple['BaseGeometry', tuple]]:
        """
        Planarized Features - Lines
        """
        with MemoryGeoPackage.create() as scratch:
            geoms, queries, grid_size = self._get_geoms(scratch)
            if not len(geoms):
                return []
            if not (planarized := self._build_features(geoms)):
                return []
            results = self._add_attributes(planarized, queries, grid_size)
        return results
    # End build_features method

    def _index_overlay(self, tree: STRtree, geoms: list,
                       grid_size: GRID_SIZE) -> defaultdict[int, list[int]]:
        """
        Build cross-reference between planarized and other geometries
        """
        distance = self._get_within_distance(tree, grid_size)
        intersects = tree.query(geoms, predicate='dwithin', distance=distance)
        grouper = defaultdict(list)
        for geom_idx, poly_idx in intersects.T.tolist():
            grouper[poly_idx].append(geom_idx)
        return grouper
    # End _index_overlay method

    def _get_within_distance(self, tree: STRtree,
                             grid_size: GRID_SIZE) -> float:
        """
        Get Search Distance based on Grid Size when set otherwise derive
        from the geometry and spatial reference system.
        """
        if grid_size:
            return grid_size
        milli = 10 ** -3
        extent = MultiPoint(tree.geometries).bounds
        srs = self.spatial_reference_system
        if is_degenerate(extent) or srs is None:
            return milli
        fc = FeatureClassProxy(
            extent=extent, spatial_reference_system=srs)
        return tolerance_scale_factor(fc) * milli
    # End _get_within_distance method

    def _build_features(self, geoms: list['BaseGeometry']) \
            -> list['BaseGeometry']:
        """
        Build Features
        """
        return list(geoms)
    # End _build_features method
# End AbstractQueryFeatureClassesGeneral class


class QueryCountOverlappingFeaturesLine(AbstractQueryFeatureClassesGeneral):
    """
    Query Count Overlapping Features - Line
    """
    @staticmethod
    def _make_tree(planarized: list) -> STRtree:
        """
        Make Tree from Planarized geometries
        """
        return STRtree(get_midpoints(planarized))
    # End _make_tree method
# End QueryCountOverlappingFeaturesLine class


class QueryCountOverlappingFeaturesPoint(AbstractQueryFeatureClassesGeneral):
    """
    Query Count Overlapping Features - Point
    """
    @staticmethod
    def _make_tree(planarized: list) -> STRtree:
        """
        Make Tree from Planarized geometries
        """
        return STRtree(planarized)
    # End _make_tree method
# End QueryCountOverlappingFeaturesPoint class


class QueryUpdate(AbstractSpatialQuery):
    """
    Query Update
    """
    def _get_element_fields(self, element: ELEMENT) -> FIELDS:
        """
        Get Element Fields
        """
        return self._get_unique_fields()
    # End _get_element_fields method

    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        fields = common_fields(self.source, self.operator,
                               option=FieldCompareOption.COMPATIBLE)
        return make_fields_nullable(fields)
    # End _get_unique_fields method

    @property
    def insert(self) -> str:
        """
        Insert
        """
        elm = self.target
        field_count, insert_field_names, _ = self._field_names_and_count(elm)
        return self._make_insert(
            elm.escaped_name, field_names=insert_field_names,
            field_count=field_count)
    # End insert property
# End QueryUpdate class


if __name__ == '__main__':  # pragma: no cover
    pass
