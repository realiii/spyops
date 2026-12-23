# -*- coding: utf-8 -*-
"""
Query Classes for management.general module
"""


from functools import cached_property
from typing import Callable, TYPE_CHECKING

from fudgeo.constant import COMMA_SPACE

from spyops.crs.transform import make_transformer_function
from spyops.environment import ANALYSIS_SETTINGS
from spyops.environment.core import HasZM, ZMConfig
from spyops.query.base import (
    AbstractElementGroupQuery, AbstractFeatureClassGroupQuery,
    BaseQuerySelect, BaseQuerySelectOrderBy)
from spyops.query.mixin import IntermediateTableContextMixin
from spyops.shared.constant import DOT, DRID, EMPTY, SPLAT
from spyops.shared.enumeration import (
    FieldCompareOption, FieldMatchOption, SpatialSortOption)
from spyops.shared.field import (
    MAX_X, MAX_Y, MIN_X, MIN_Y, ORIG_FID, REPEAT_FID, add_orig_fid,
    common_fields, make_field_names)
from spyops.shared.hint import (
    ELEMENT, FIELDS, GRID_SIZE, M_TOL, SORT_FIELDS, XY_TOL, Z_TOL)
from spyops.shared.sort import AbstractSortField, Ascending, Descending
from spyops.shared.sql import IN, SQL_NO_ID


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass, SpatialReferenceSystem, Table


class IdenticalMixin:
    """
    Find Identical Mixin
    """
    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        return ORIG_FID, REPEAT_FID
    # End _get_unique_fields method

    @property
    def insert(self) -> str:
        """
        Insert Query
        """
        fields = self._get_unique_fields()
        insert_names = make_field_names(fields)
        # noinspection unresolved-references
        return self._make_insert(
            self.target.escaped_name, field_names=insert_names,
            field_count=len(fields))
    # End insert property

    # noinspection unresolved-references
    @property
    def repeats(self) -> str:
        """
        SQL for Groups with Repeats
        """
        elm = self.source
        index_where = self._spatial_index_where(elm)
        where_clause = self._get_where_clause()
        if index_where:
            index_where = f'{index_where} AND ({where_clause})'
        else:
            index_where = f'WHERE {where_clause}'
        key = elm.primary_key_field.name
        return f"""
        SELECT {key}, {DRID}
        FROM (SELECT {key}, dense_rank() OVER (
                ORDER BY {self._group_names}) AS {DRID}
              FROM {elm.escaped_name} {index_where})
        WHERE {DRID} IN (
            SELECT {DRID} 
            FROM (SELECT {key}, dense_rank() OVER (
                ORDER BY {self._group_names}) AS {DRID}
            FROM {elm.escaped_name} {index_where}) 
            GROUP BY {DRID}
            HAVING COUNT({key}) > 1)
        """
    # End repeats property

    @property
    def target(self) -> 'Table':
        """
        Target
        """
        return self.target_empty
    # End target property

    @cached_property
    def target_empty(self) -> 'Table':
        """
        Target Empty
        """
        # noinspection unresolved-references
        return self._target.geopackage.create_table(
            self._target.name, fields=self._get_unique_fields(),
            description='Results from Find Identical',
            overwrite=ANALYSIS_SETTINGS.overwrite)
    # End target_empty property
# End IdenticalMixin class


class IntermediateTableContextDeleteMixin(IntermediateTableContextMixin):
    """
    Intermediate Table Context Delete Mixin
    """
    @property
    def delete(self) -> str:
        """
        Delete
        """
        # noinspection unresolved-references
        source = self.source
        return f"""
            DELETE FROM {source.escaped_name} 
            WHERE {source.primary_key_field.name} IN (
                SELECT {REPEAT_FID.name} 
                FROM {self._intermediate_table})
        """
    # End delete property

    @property
    def _short_name(self) -> str:
        """
        Short Name
        """
        return 'del_ident'
    # End _short_name property

    def _prepare_source(self) -> None:
        """
        Source Preparation Steps
        """
        pass
    # End _prepare_source method

    @property
    def _intermediate_fields(self) -> FIELDS:
        """
        Intermediate Fields
        """
        return ORIG_FID, REPEAT_FID
    # End _intermediate_fields property
# End IntermediateTableContextDeleteMixin class


class BaseQueryIdenticalTable(IdenticalMixin, AbstractElementGroupQuery):
    """
    Base Query Identical for Table
    """
    def __init__(self, source: 'Table', fields: FIELDS,
                 where_clause: str, **kwargs) -> None:
        """
        Initialize the BaseQueryIdenticalTable class
        """
        super().__init__(source, fields=fields, where_clause=where_clause)
    # End init built-in

    @property
    def select(self) -> str:
        """
        Selection Query
        """
        return EMPTY
    # End select property

    @property
    def has_zm(self) -> HasZM:
        """
        Has ZM
        """
        return HasZM(has_z=False, has_m=False)
    # End has_zm property
# End BaseQueryIdenticalTable class


class QueryDeleteIdenticalTable(IntermediateTableContextDeleteMixin,
                                BaseQueryIdenticalTable):
    """
    Query Delete Identical for Table
    """
# End QueryDeleteIdenticalTable class


class QueryFindIdenticalTable(BaseQueryIdenticalTable):
    """
    Query Find Identical for Table
    """
    def __init__(self, source: 'Table', target: 'Table', fields: FIELDS, *,
                 where_clause: str = EMPTY, **kwargs) -> None:
        """
        Initialize the QueryFindIdenticalTable class
        """
        super().__init__(source, fields=fields, where_clause=where_clause)
        self._target: 'Table' = target
    # End init built-in
# End QueryFindIdenticalTable class


class BaseQueryIdenticalFeatureClass(IdenticalMixin,
                                     AbstractFeatureClassGroupQuery):
    """
    Base Query Identical for Feature Class
    """
    def __init__(self, source: 'FeatureClass', fields: FIELDS,
                 *, include_geometry: bool, xy_tolerance: XY_TOL,
                 z_tolerance: Z_TOL, m_tolerance: M_TOL,
                 where_clause: str = EMPTY) -> None:
        """
        Initialize the BaseQueryIdenticalFeatureClass class
        """
        super().__init__(source, fields=fields, where_clause=where_clause,
                         xy_tolerance=xy_tolerance)
        self._include_geometry: bool = include_geometry
        self._z_tolerance: Z_TOL = z_tolerance
        self._m_tolerance: M_TOL = m_tolerance
    # End init built-in

    @cached_property
    def grid_size(self) -> GRID_SIZE:
        """
        Grid Size Overload, use xy tolerance as-is
        """
        return self._xy_tolerance
    # End grid_size property

    @property
    def has_zm(self) -> HasZM:
        """
        Has ZM
        """
        return HasZM(has_z=self.source.has_z, has_m=self.source.has_m)
    # End has_zm property

    @property
    def select(self) -> str:
        """
        Selection Query
        """
        if not self._include_geometry:
            return EMPTY
        elm = self.source
        geom_type = self._get_geom_col_and_type(elm)
        # noinspection unresolved-references
        select_names = self._concatenate(geom_type, elm.primary_key_field.name)
        where_clause = self._build_spatial_rank(
            elm, where_clause=self._get_where_clause())
        return self._make_select(
            elm, field_names=select_names, where_clause=where_clause)
    # End select property
# End BaseQueryIdenticalFeatureClass class


class QueryDeleteIdenticalFeatureClass(IntermediateTableContextDeleteMixin,
                                       BaseQueryIdenticalFeatureClass):
    """
    Query Delete Identical for Feature Class
    """
# End QueryDeleteIdenticalFeatureClass class


class QueryFindIdenticalFeatureClass(BaseQueryIdenticalFeatureClass):
    """
    Query Find Identical for Feature Class
    """
    def __init__(self, source: 'FeatureClass', target: 'Table', fields: FIELDS,
                 *, include_geometry: bool, xy_tolerance: XY_TOL,
                 z_tolerance: Z_TOL, m_tolerance: M_TOL,
                 where_clause: str = EMPTY) -> None:
        """
        Initialize the QueryFindIdenticalFeatureClass class
        """
        super().__init__(
            source, fields=fields, include_geometry=include_geometry,
            xy_tolerance=xy_tolerance, z_tolerance=z_tolerance,
            m_tolerance=m_tolerance, where_clause=where_clause)
        self._target: 'Table' = target
    # End init built-in
# End QueryFindIdenticalFeatureClass class


class QuerySortTable(BaseQuerySelectOrderBy):
    """
    Query Sort Table
    """
    def __init__(self, source: 'Table', target: 'Table',
                 sort_fields: SORT_FIELDS, where_clause: str,
                 **kwargs) -> None:
        """
        Initialize the QuerySortTable class
        """
        # noinspection bad-argument-type
        super().__init__(source=source, target=target, sort_fields=sort_fields,
                         where_clause=where_clause)
    # End init built-in

    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields and add ORIG_FID
        """
        return add_orig_fid(self.source)
    # End _get_unique_fields method

    def _get_select_fields(self) -> FIELDS:
        """
        Get Select Fields
        """
        _, *fields = self._get_unique_fields()
        # noinspection bad-return
        return [self.source.primary_key_field, *fields]
    # End _get_select_fields method

    @property
    def select(self) -> str:
        """
        Select
        """
        sql = self._build_select(self._get_select_fields())
        return self._add_order_by(sql)
    # End select property

    # noinspection method-overriding
    @cached_property
    def target_empty(self) -> 'Table':
        """
        Target Empty
        """
        return self._target.geopackage.create_table(
            self._target.name, fields=self._get_unique_fields(),
            overwrite=ANALYSIS_SETTINGS.overwrite)
    # End target_empty property
# End QuerySortTable class


class QuerySortFeatureClass(QuerySortTable):
    """
    Query Sort Feature Class
    """
    def __init__(self, source: 'FeatureClass', target: 'FeatureClass',
                 sort_fields: SORT_FIELDS,
                 spatial_sort_option: SpatialSortOption,
                 where_clause: str) -> None:
        """
        Initialize the QuerySortFeatureClass class
        """
        # noinspection bad-argument-type
        super().__init__(source=source, target=target, sort_fields=sort_fields,
                         where_clause=where_clause)
        self._spatial_sort_option: SpatialSortOption = spatial_sort_option
    # End init built-in

    def _make_sort_subquery(self, feature_class: 'FeatureClass') -> str:
        """
        Make Spatial Sort Subquery
        """
        sorts = self._build_sorts(alias='A', sorters=self._sort_fields)
        spatial_sorts = self._build_sorts(
            alias='B', sorters=self._get_spatial_sorters())
        sorts = self._concatenate(spatial_sorts, sorts)
        name = feature_class.escaped_name
        index_name = feature_class.spatial_index_name
        # noinspection unresolved-references
        key_name = feature_class.primary_key_field.escaped_name
        return f"""
            SELECT A.* 
            FROM {name} AS A JOIN {index_name} AS B ON A.{key_name} = B.id
            ORDER BY {sorts}
        """
    # End _make_sort_subquery method

    @staticmethod
    def _build_sorts(alias: str, sorters: SORT_FIELDS) -> str:
        """
        Build Sorts
        """
        return COMMA_SPACE.join([f'{alias}{DOT}{field!r}' for field in sorters])
    # End _build_sorts method

    def _get_spatial_sorters(self) -> tuple[AbstractSortField, AbstractSortField]:
        """
        Get Sort Order for Spatial Sort
        """
        sorting = {
            SpatialSortOption.UPPER_LEFT_ASCENDING: (
                Descending(MAX_Y), Descending(MIN_X)),
            SpatialSortOption.UPPER_LEFT_DESCENDING: (
                Ascending(MAX_Y), Ascending(MIN_X)),
            SpatialSortOption.UPPER_RIGHT_ASCENDING: (
                Descending(MAX_Y), Descending(MAX_X)),
            SpatialSortOption.UPPER_RIGHT_DESCENDING: (
                Ascending(MAX_Y), Ascending(MAX_X)),
            SpatialSortOption.LOWER_LEFT_ASCENDING: (
                Descending(MIN_Y), Descending(MIN_X)),
            SpatialSortOption.LOWER_LEFT_DESCENDING: (
                Ascending(MIN_Y), Ascending(MIN_X)),
            SpatialSortOption.LOWER_RIGHT_ASCENDING: (
                Descending(MIN_Y), Descending(MAX_X)),
            SpatialSortOption.LOWER_RIGHT_DESCENDING: (
                Ascending(MIN_Y), Ascending(MAX_X))
        }
        return sorting.get(
            self._spatial_sort_option, (Descending(MAX_Y), Descending(MAX_X)))
    # End _get_spatial_sorters method

    @property
    def select(self) -> str:
        """
        Select
        """
        if self._spatial_sort_option == SpatialSortOption.NONE:
            return super().select
        element = self.source
        field_names = self._get_select_names(self._get_select_fields())
        subquery = self._make_sort_subquery(element)
        sql = f"""SELECT {field_names} FROM ({subquery})"""
        if not ANALYSIS_SETTINGS.extent:
            return sql
        if where := self._spatial_index_where(
                element, extent=self._shared_extent(element)):
            sql = f'{sql} WHERE {where.format(IN)}'
        return sql
    # End select property

    # noinspection method-overriding
    @cached_property
    def target_empty(self) -> 'FeatureClass':
        """
        Target Empty
        """
        shape_type = self._get_target_shape_type()
        return self._create_feature_class(shape_type, has_zm=self._has_zm)
    # End target_empty property
# End QuerySortFeatureClass class


class BaseQueryAppend(BaseQuerySelect):
    """
    Base Query Append
    """
    def __init__(self, source: ELEMENT, target: ELEMENT,
                 field_match_option: FieldMatchOption,
                 field_compare_option: FieldCompareOption,
                 where_clause: str) -> None:
        """
        Initialize the BaseQueryAppend class
        """
        # noinspection bad-argument-type
        super().__init__(source, target=target, where_clause=where_clause)
        self._match_option: FieldMatchOption = field_match_option
        self._compare_option: FieldCompareOption = field_compare_option
    # End init built-in

    def _select_empty(self, offset: int) -> str:
        """
        Select Empty Record Set as a means of skipping the append operation.
        Offset is the number of special fields to exclude from counting.
        """
        if self._match_option != FieldMatchOption.TEST_AND_SKIP:
            return EMPTY
        source_count = len(self.source.fields) - offset
        target_count = len(self.target.fields) - offset
        if source_count != target_count:
            return self._select_splat()
        common_count = len(self._get_unique_fields())
        if common_count == target_count:
            return EMPTY
        return self._select_splat()
    # End _select_empty method

    def _select_splat(self) -> str:
        """
        Select Splat
        """
        return self._make_select(
            self.source, field_names=SPLAT, where_clause=SQL_NO_ID)
    # End _select_splat method

    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        return common_fields(
            self.target, self.source, option=self._compare_option)
    # End _get_unique_fields method

    def _get_element_fields(self, element: ELEMENT) -> FIELDS:
        """
        Get Element Fields
        """
        return self._get_unique_fields()
    # End _get_element_fields method

    # noinspection method-overriding
    @property
    def target_full(self) -> ELEMENT:
        """
        Target Full
        """
        return self._target
    # End target_full property

    # noinspection method-overriding
    @property
    def target_empty(self) -> ELEMENT:
        """
        Target Empty
        """
        return self._target
    # End target_empty property
# End BaseQueryAppend class


class QueryAppendTable(BaseQueryAppend):
    """
    Query Append Table
    """
    def __init__(self, source: 'Table', target: 'Table',
                 field_match_option: FieldMatchOption,
                 field_compare_option: FieldCompareOption,
                 where_clause: str) -> None:
        """
        Initialize the QueryAppendTable class
        """
        # noinspection bad-argument-type
        super().__init__(
            source, target=target, field_match_option=field_match_option,
            field_compare_option=field_compare_option,
            where_clause=where_clause)
    # End init built-in

    @property
    def select(self) -> str:
        """
        Select
        """
        if sql := self._select_empty(offset=1):
            return sql
        elm = self.source
        *_, select_field_names = self._field_names_and_count(elm)
        if not select_field_names:
            return self._select_splat()
        where_clause = self._get_where_clause()
        return self._make_select(
            elm, field_names=select_field_names, where_clause=where_clause)
    # End select property

    # noinspection method-overriding
    @property
    def target(self) -> 'Table':
        """
        Target
        """
        # noinspection bad-return
        return self.target_full
    # End target property
# End QueryAppendTable class


class QueryAppendFeatureClass(BaseQueryAppend):
    """
    Query Append Feature Class
    """
    def __init__(self, source: 'FeatureClass', target: 'FeatureClass',
                 field_match_option: FieldMatchOption,
                 field_compare_option: FieldCompareOption,
                 where_clause: str) -> None:
        """
        Initialize the QueryAppendTable class
        """
        # noinspection bad-argument-type
        super().__init__(
            source, target=target, field_match_option=field_match_option,
            field_compare_option=field_compare_option,
            where_clause=where_clause)
    # End init built-in

    @cached_property
    def source_transformer(self) -> Callable | None:
        """
        Source Transformer
        """
        elm = self.source
        transformer = self._get_transformer(elm)
        return make_transformer_function(
            elm.shape_type, has_z=elm.has_z, has_m=elm.has_m,
            transformer=transformer)
    # End source_transformer property

    @cached_property
    def spatial_reference_system(self) -> 'SpatialReferenceSystem':
        """
        Spatial Reference System, derives for the target feature class
        """
        return self.target.spatial_reference_system
    # End spatial_reference_system property

    @property
    def _has_zm(self) -> HasZM:
        """
        Has ZM
        """
        return HasZM(has_z=self.target.has_z, has_m=self.target.has_m)
    # End _has_zm property

    @property
    def zm_config(self) -> ZMConfig:
        """
        ZM Config
        """
        has_z_source = self.source.has_z
        has_m_source = self.source.has_m
        z_enabled = has_z_target = self.target.has_z
        m_enabled = has_m_target = self.target.has_m
        diff_z = has_z_source != has_z_target
        diff_m = has_m_source != has_m_target
        return ZMConfig(
            is_different=diff_z or diff_m, z_enabled=z_enabled,
            m_enabled=m_enabled)
    # End zm_config property

    @property
    def select(self) -> str:
        """
        Select
        """
        if sql := self._select_empty(offset=2):
            return sql
        return super().select
    # End select property

    @property
    def target(self) -> 'FeatureClass':
        """
        Target
        """
        # noinspection bad-return
        return self.target_full
    # End target property
# End QueryAppendFeatureClass class


if __name__ == '__main__':  # pragma: no cover
    pass
