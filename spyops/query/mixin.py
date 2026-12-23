# -*- coding: utf-8 -*-
"""
Mixins
"""


from _warnings import warn
from collections import defaultdict
from datetime import datetime
from functools import cache, cached_property
from math import nan
from typing import Callable, Optional, Self, TYPE_CHECKING, Union

from bottleneck import nanmean
from fudgeo import FeatureClass, Field, MemoryGeoPackage
from fudgeo.enumeration import GeometryOption
from fudgeo.geometry import LineString
from fudgeo.constant import COMMA_SPACE, FETCH_SIZE
from fudgeo.util import escape_name
from numpy import arctan2, array, asarray, degrees, full, ones_like
from shapely.constructive import centroid
from shapely.coordinates import get_coordinates, transform
from shapely.creation import box
from shapely.linear import shortest_line
from shapely.strtree import STRtree

from spyops.crs.transform import make_transformer_function
from spyops.crs.unit import degrees_to_metres
from spyops.crs.util import (
    crs_from_srs, get_crs_from_source, get_equidistant_from_extent, xy_to_dd)
from spyops.environment import ANALYSIS_SETTINGS, Extent
from spyops.environment.core import HasZM, zm_config
from spyops.geometry.enumeration import DimensionOption
from spyops.geometry.extent import extent_from_feature_class
from spyops.geometry.format import to_shapely
from spyops.geometry.util import get_validity
from spyops.geometry.wa.seg import segmentize
from spyops.shared.constant import (
    DOT, DRID, EMPTY, METRE, SEMI, SKIP_FILE_PREFIXES, TIMESTAMP)
from spyops.shared.database import (
    add_aggregates, check_same_element, remove_aggregates)
from spyops.shared.enumeration import SearchRadiusOption
from spyops.shared.exception import CoordinateSystemNotSupportedWarning
from spyops.shared.field import (
    FC_COUNT, FEAT_COUNT, FROM_X, FROM_Y, NEAR_ANGLE, NEAR_DIST, NEAR_FC,
    NEAR_FID, NEAR_RANK, NEAR_X, NEAR_Y, NUMBERS, ORIG_FID, ORIG_NAME,
    OVERLAP_FID, TYPE_ALIAS_LUT, make_field_names, make_unique_fields)
from spyops.shared.hint import (
    ELEMENT, EXTENT, FIELDS, GRID_SIZE, STATS_FIELDS, UNIT)
from spyops.shared.keywords import (
    GROUP_VALUE, INCLUDE_LINE, METRES_ATTR, VALUE_ATTR)
from spyops.shared.records import etl_source
from spyops.shared.sql import IN, TEMP_SCHEMA
from spyops.unit.enumeration import LengthUnit
from spyops.unit.linear import DecimalDegrees, LinearUnit
from spyops.unit.shared import LINEAR_UNIT_CLASS_MAP
from spyops.unit.util import (
    get_linear_unit_conversion_factor, get_unit_conversion, get_unit_name,
    unit_factory)


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import Table
    from numpy import ndarray
    from pyproj import CRS
    from shapely import Polygon
    from shapely.geometry.base import BaseGeometry
    from spyops.environment.core import ZMConfig
    from spyops.query.base import QueryFeatureIntermediate


class AggregateContextMixin:
    """
    Aggregate Context Mixin
    """
    def __enter__(self) -> Self:
        """
        Context Manager Enter
        """
        # noinspection unresolved-references
        add_aggregates(self.source.geopackage.connection)
        return self
    # End enter built-in

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        """
        Context Manager Exit
        """
        # noinspection unresolved-references
        remove_aggregates(self.source.geopackage.connection)
        return False
    # End exit built-in
# End AggregateContextMixin class


class StatisticsMixin(AggregateContextMixin):
    """
    Statistics Mixin
    """
    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        # noinspection unresolved-references
        fields = self._fields
        stat_fields = [stat.output_field for stat in self.statistics]
        stat_fields = make_unique_fields(fields, stat_fields)
        return [*fields, *stat_fields]
    # End _get_unique_fields method

    @cached_property
    def statistics(self) -> STATS_FIELDS:
        """
        Statistics with repeated output names removed
        """
        keepers = []
        names = set()
        # noinspection unresolved-references
        for stat in self._statistics:
            name = stat.output_name.casefold()
            if name in names:
                continue
            names.add(name)
            keepers.append(stat)
        return keepers
    # End statistics property
# End StatisticsMixin class


class GroupQueryMixin:
    """
    Group Query Mixin
    """
    # noinspection unused-parameter
    def _spatial_index_where(self, element: ELEMENT,
                             extent: EXTENT = (0, 0, 0, 0)) -> str:
        """
        Make a where clause stub that can be used to select features which
        intersect an extent. The query is based on a spatial index (if present).
        """
        if not isinstance(element, FeatureClass):
            return EMPTY
        # noinspection bad-argument-type
        if not (extent := ANALYSIS_SETTINGS.extent):
            return EMPTY
        # noinspection unresolved-references
        polygon = self._get_extent_polygon(
            extent, crs=crs_from_srs(element.spatial_reference_system))
        # noinspection protected-member,unresolved-references
        if index_where := super()._spatial_index_where(
                element, extent=polygon.bounds):
            index_where = f'WHERE ({index_where.format(IN)})'
        return index_where
    # End _spatial_index_where function

    def _group_where_clause(self, element: ELEMENT) -> str:
        """
        Where Clause for Groups
        """
        index_where = self._spatial_index_where(element)
        # noinspection unresolved-references
        where_clause = self._get_where_clause()
        if index_where:
            return f'{index_where} AND ({where_clause})'
        return f'WHERE {where_clause}'
    # End _group_where_clause method

    def _build_spatial_rank(self, element: ELEMENT,
                            where_clause: str = EMPTY) -> str:
        """
        Build Spatial Rank
        """
        # noinspection unresolved-references
        primary = element.primary_key_field.escaped_name
        index_where = self._spatial_index_where(element)
        if where_clause:
            if index_where:
                index_where = f'{index_where} AND ({where_clause})'
            else:
                index_where = f'WHERE {where_clause}'
        # noinspection unresolved-references
        return f"""
            {primary} IN (SELECT {primary}
            FROM (SELECT {primary}, 
                         dense_rank() OVER (ORDER BY {self._group_names}) AS {DRID} 
                  FROM {element.escaped_name} {index_where})
            WHERE {DRID} = ?) 
        """
    # End _build_spatial_rank method
# End GroupQueryMixin class


class IntermediateTableContextMixin:
    """
    Intermediate Table Mixin
    """
    def __enter__(self) -> Self:
        """
        Context Manager Enter
        """
        # noinspection unresolved-references
        self._prepare_source()
        self._delete_intermediate()
        _ = self._intermediate_table
        return self
    # End enter built-in

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        """
        Context Manager Exit
        """
        self._delete_intermediate()
        return False
    # End exit built-in

    def _delete_intermediate(self) -> None:
        """
        Delete Intermediate
        """
        name = self._intermediate_name
        # noinspection unresolved-references
        with self.source.geopackage.connection as cin:
            cin.execute(f"""DROP TABLE IF EXISTS {TEMP_SCHEMA}{DOT}{name}""")
    # End _delete_intermediate method

    @cached_property
    def _intermediate_table(self) -> str:
        """
        Intermediate Table
        """
        name = self._intermediate_name
        # noinspection unresolved-references
        defs = COMMA_SPACE.join(repr(f) for f in self._intermediate_fields)
        # noinspection unresolved-references
        with self.source.geopackage.connection as cin:
            cin.execute(f"""CREATE TEMPORARY TABLE {name} ({defs})""")
        return f'{TEMP_SCHEMA}{DOT}{name}'
    # End _intermediate_table property

    @cached_property
    def _intermediate_name(self) -> str:
        """
        Intermediate Name
        """
        now = datetime.now().strftime(TIMESTAMP)
        # noinspection unresolved-references
        return escape_name(f'tmp_{self.source.name}_{self._short_name}_{now}')
    # End _intermediate_name property

    @property
    def insert(self) -> str:
        """
        Insert Query
        """
        # noinspection unresolved-references
        return self._make_insert(
            self._intermediate_table,
            field_names=make_field_names(self._intermediate_fields),
            field_count=len(self._intermediate_fields))
    # End insert property
# End IntermediateTableContextMixin class


class UnitTypeMixin:
    """
    Unit Type Mixin
    """
    def _convert_unit(self, is_geodesic: bool, crs: 'CRS',
                      geoms: Union[list, 'ndarray'], unit: UNIT,
                      broadcast: bool = True) -> Union['ndarray', float]:
        """
        Convert Unit
        """
        if is_geodesic:
            if isinstance(unit, LinearUnit):
                value = unit.metres
            else:
                coordinates = get_coordinates(centroid(geoms))
                # noinspection bad-argument-type
                values = degrees_to_metres(
                    crs, coordinates=coordinates, value=unit.value)
                if not broadcast:
                    return nanmean(values)
                return values
        else:
            if isinstance(unit, LinearUnit):
                value = unit.metres
                # NOTE return in units of the CRS
                # noinspection argument-list,unresolved-references,unsupported-operator
                value *= self._get_conversion_factor(crs)
            else:
                value = unit.value
        if not broadcast:
            # noinspection bad-return
            return value
        return ones_like(geoms, dtype=float) * value
    # End _convert_unit method

    def _convert_units(self, is_geodesic: bool, crs: 'CRS', geoms: 'ndarray',
                       units: list[UNIT | None]) -> 'ndarray':
        """
        Convert Units
        """
        metres = array([getattr(unit, METRES_ATTR, nan)
                        for unit in units], dtype=float)
        if is_geodesic:
            dd = [(i, unit.value) for i, unit in enumerate(units)
                  if isinstance(unit, DecimalDegrees)]
            if not dd:
                return metres
            ids, values = zip(*dd)
            ids = array(ids, dtype=int)
            coordinates = get_coordinates(centroid(geoms[ids]))
            metres[ids] = degrees_to_metres(
                crs, coordinates=coordinates,
                value=array(values, dtype=float))
            return metres
        else:
            # NOTE planar buffer type only occurs when there is no mixture of
            #  units which means fully linear or fully angular
            has_linear, _ = self._unit_types
            if has_linear:
                # NOTE return in units of the CRS
                # noinspection argument-list
                return metres * self._get_conversion_factor(crs)
            else:
                # NOTE this will be in decimal degrees
                return array([getattr(unit, VALUE_ATTR, nan)
                              for unit in units], dtype=float)
    # End _convert_units method

    @cache
    def _get_conversion_factor(self, crs: 'CRS',
                               use_horizontal: bool = True) -> float:
        """
        Get Conversion Factor
        """
        if not (unit_name := get_unit_name(crs, use_horizontal=use_horizontal)):
            return 1.
        return get_linear_unit_conversion_factor(
            from_name=METRE, to_name=unit_name)
    # End _get_conversion_factor method

    @property
    def _is_distance_from_field(self) -> bool:
        """
        Is Distance from Field?
        """
        # noinspection unresolved-references
        return isinstance(self._config.distance, Field)
    # End _is_distance_from_field property

    @cached_property
    def _is_numeric_field(self) -> bool:
        """
        Is Numeric Field
        """
        if not self._is_distance_from_field:
            return False
        aliases = set(NUMBERS)
        for data_type in NUMBERS:
            aliases.update(TYPE_ALIAS_LUT[data_type])
        aliases = tuple(a.casefold() for a in aliases)
        # noinspection unresolved-references
        return self._config.distance.data_type.casefold().startswith(aliases)
    # End _is_numeric_field property

    @cached_property
    def _unit_types(self) -> tuple[bool, bool]:
        """
        Check for Linear and Angular Units, return tuple of truth
        """
        # noinspection unresolved-references
        elm = self.source
        # noinspection unresolved-references
        distance = self._config.distance
        if not self._is_distance_from_field:
            is_linear = isinstance(distance, LinearUnit)
            return is_linear, not is_linear
        if self._is_numeric_field:
            # noinspection unresolved-references
            is_projected = self.source_crs.is_projected
            return is_projected, not is_projected
        distance: Field
        null_clause = f'{distance.escaped_name} IS NOT NULL'
        # noinspection unresolved-references
        if index_where := self._spatial_index_where(elm):
            where_clause = f'{index_where} AND {null_clause}'
            where_clause = where_clause.format(IN)
        else:
            where_clause = f'WHERE {null_clause}'
        has_linear = has_angular = False
        with elm.geopackage.connection as cin:
            cursor = cin.execute(f"""
                SELECT DISTINCT {distance.escaped_name}
                FROM {elm.escaped_name} {where_clause}
            """)
            while rows := cursor.fetchmany(FETCH_SIZE):
                units = sum([[unit_factory(v) for v in value.split(SEMI)]
                             for value, in rows], [])
                units = [unit for unit in units if unit]
                has_linear = has_linear or any(
                    isinstance(u, LinearUnit) for u in units)
                has_angular = has_angular or any(
                    isinstance(u, DecimalDegrees) for u in units)
                if has_linear and has_angular:
                    return has_linear, has_angular
        return has_linear, has_angular
    # End _unit_types property
# End UnitTypeMixin class


class DropEmptyMixin:
    """
    Drop Empty Mixin
    """
    @property
    def drop_empty(self) -> str:
        """
        Drop Empty Features from Source Feature Class
        """
        # noinspection unresolved-references
        name = self._intermediate_table
        # noinspection unresolved-references
        orig_fid, _ = self._intermediate_fields
        # noinspection unresolved-references
        key_name = self.source.primary_key_field.escaped_name
        # noinspection unresolved-references
        return f"""
            DELETE FROM {self.source.escaped_name} 
            WHERE {key_name} IN (SELECT {orig_fid.name} FROM {name})
        """
    # End drop_empty property

    @property
    def truncate(self) -> str:
        """
        Truncate Query for Intermediate Table
        """
        # noinspection unresolved-references
        name = self._intermediate_table
        # noinspection SqlWithoutWhere
        return f"""DELETE FROM {name}"""
    # End truncate method

    @property
    def insert_identifiers(self) -> str:
        """
        Insert Query for Identifiers
        """
        # noinspection unresolved-references
        orig_fid, _ = self._intermediate_fields
        fields = [orig_fid]
        # noinspection unresolved-references
        return self._make_insert(
            self._intermediate_table,
            field_names=make_field_names(fields), field_count=len(fields))
    # End insert_identifiers property
# End DropEmptyMixin class


class OperatorMixin:
    """
    Operator Mixin
    """
    @property
    def _has_zm(self) -> HasZM:
        """
        Has ZM
        """
        # noinspection unresolved-references
        has_z = self.source.has_z or self.operator.has_z
        # noinspection unresolved-references
        has_m = self.source.has_m or self.operator.has_m
        return HasZM(has_z=has_z, has_m=has_m)
    # End _has_zm property

    def _shared_extent(self, element: FeatureClass) -> EXTENT:
        """
        Shared Extent between source and operator
        """
        # noinspection unresolved-references
        source_box: 'Polygon' = box(*self.source_extent)
        # noinspection unresolved-references
        operator_box: 'Polygon' = box(*self.operator_extent)
        # noinspection unresolved-references
        if element is self.source:
            # noinspection unresolved-references
            transformer = self._get_transformer_or_guess(
                from_crs=self.operator_crs, to_crs=self.source_crs)
            if transformer:
                operator_box = transform(
                    operator_box, transformer.transform, interleaved=False)
        else:
            # noinspection unresolved-references
            transformer = self._get_transformer_or_guess(
                from_crs=self.source_crs, to_crs=self.operator_crs)
            if transformer:
                source_box = transform(
                    source_box, transformer.transform, interleaved=False)
        return operator_box.intersection(source_box).bounds
    # End _shared_extent method

    def _get_extent_where(self, element: FeatureClass) -> str:
        """
        Get where clause that accounts for the analysis extent
        """
        if not (extent := ANALYSIS_SETTINGS.extent):
            return EMPTY
        # noinspection unresolved-references
        if element is self.source:
            # noinspection unresolved-references
            crs = self.source_crs
        else:
            crs = self.operator_crs
        # noinspection unresolved-references
        polygon = self._get_extent_polygon(extent, crs=crs)
        # noinspection unresolved-references
        return self._spatial_index_where(
            element, extent=polygon.bounds).format(IN)
    # End _get_extent_where method

    @cached_property
    def has_intersection(self) -> bool:
        """
        Has Intersection between source and operator
        """
        # noinspection unresolved-references
        transformer = self._get_transformer_or_guess(
            from_crs=self.operator_crs, to_crs=self.source_crs)
        operator_box: 'Polygon' = box(*self.operator_extent)
        if transformer:
            operator_box = transform(
                operator_box, transformer.transform, interleaved=False)
        # noinspection unresolved-references
        return operator_box.intersects(box(*self.source_extent))
    # End has_intersection property

    @cached_property
    def zm_config(self) -> 'ZMConfig':
        """
        ZM Configuration
        """
        # noinspection unresolved-references
        return zm_config(self.source, self.operator)
    # End zm_config property

    @property
    def select_operator(self) -> str:
        """
        Selection Query for Operator
        """
        elm = self.operator
        # noinspection unresolved-references
        *_, field_names = self._field_names_and_count(elm)
        # noinspection unresolved-references
        return self._make_intersection_query(elm, field_names=field_names)
    # End select_operator property

    @property
    def select_disjoint(self) -> str:
        """
        Selection query for disjoint
        """
        # noinspection unresolved-references
        return self._make_disjoint_select(self.source)
    # End select_disjoint property

    @property
    def operator(self) -> FeatureClass:
        """
        Operator
        """
        # noinspection unresolved-references
        return self._operator
    # End operator property

    @cached_property
    def operator_crs(self) -> 'CRS':
        """
        Operator CRS
        """
        return get_crs_from_source(self.operator)
    # End operator_crs property

    @cached_property
    def operator_extent(self) -> EXTENT:
        """
        Operator Extent
        """
        return extent_from_feature_class(self.operator)
    # End operator_extent property

    @cached_property
    def operator_transformer(self) -> Callable | None:
        """
        Operator Transformer
        """
        elm = self.operator
        # noinspection unresolved-references
        transformer = self._get_transformer(elm)
        return make_transformer_function(
            elm.shape_type, has_z=elm.has_z, has_m=elm.has_m,
            transformer=transformer)
    # End operator_transformer property
# End OperatorMixin class


class CountOverlapMixin:
    """
    Count Overlap Mixin
    """
    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        return FEAT_COUNT, FC_COUNT
    # End _get_unique_fields method

    def _build_attribute_groups(self, tree: STRtree,
                                queries: list['QueryFeatureIntermediate'],
                                grid_size: GRID_SIZE) -> dict[int, list[tuple]]:
        """
        Build Attributes Groups where key is planarized geometry index and
        values are the list of intersecting (fid, fc_name)
        """
        grouped = defaultdict(list)
        for query in queries:
            geoms, fids = self._get_geoms_attributes(query.target)
            if not geoms:
                continue
            # noinspection unresolved-references
            if not (grouper := self._index_overlay(tree, geoms, grid_size)):
                continue
            name = query.source.name
            attributes = [(fid, name) for fid in fids]
            for i, indexes in grouper.items():
                grouped[i].extend([attributes[idx] for idx in indexes])
        # noinspection unresolved-references
        threshold = self._min_count
        return {idx: attrs for idx, attrs in grouped.items()
                if len(attrs) >= threshold}
    # End _build_attribute_groups method

    def _add_attributes(self, geoms: list,
                        queries: list['QueryFeatureIntermediate'],
                        grid_size: GRID_SIZE) \
            -> list[tuple['BaseGeometry', tuple]]:
        """
        Add Attributes, keeping all matches between planarized geometries
        (using representative point) and source geometries.
        """
        # noinspection unresolved-references
        tree = self._make_tree(geoms)
        grouped = self._build_attribute_groups(tree, queries, grid_size)
        self._build_overlaps_table(grouped)
        return self._summarize_by_planarized(geoms, grouped)
    # End _add_attributes method

    @staticmethod
    def _summarize_by_planarized(geoms: list, grouped: dict[int, list[tuple]]) \
            -> list[tuple['BaseGeometry', tuple]]:
        """
        Summarize grouped attributes on a per planarized geometry basis
        keeping only the geometries that have at least the minimum number of
        intersecting features.
        """
        results = []
        for idx, attrs in grouped.items():
            geom = geoms[idx]
            _, names = zip(*attrs)
            feature_count = len(names)
            fc_count = len(set(names))
            results.append((geom, (feature_count, fc_count)))
        return results
    # End _summarize_by_planarized method

    def _build_overlaps_table(self, grouped: dict[int, list[tuple]]) -> None:
        """
        Build Overlaps table
        """
        if not grouped or not self.overlap_table:
            return
        records = []
        for i, (_, attrs) in enumerate(grouped.items(), 1):
            records.extend([(i, fid, name) for fid, name in attrs])
        tbl = self.overlap_table
        names = [f.escaped_name for f in self._get_overlap_fields()]
        # noinspection SqlInsertValues
        sql_insert = f"""
            INSERT INTO {tbl.escaped_name} ({COMMA_SPACE.join(names)}) 
            VALUES (?, ?, ?)
        """
        # noinspection unresolved-references
        with tbl.geopackage.connection as cout:
            cout.executemany(sql_insert, records)
    # End _build_overlaps_table method

    @cached_property
    def overlap_table(self) -> Optional['Table']:
        """
        Optional Overlap Table
        """
        # noinspection unresolved-references
        table = self._overlap
        if table is None:
            return None
        return table.geopackage.create_table(
            table.name, fields=self._get_overlap_fields(),
            overwrite=ANALYSIS_SETTINGS.overwrite)
    # End overlap_table property

    @staticmethod
    def _get_overlap_fields() -> FIELDS:
        """
        Get Overlap Fields
        """
        return OVERLAP_FID, ORIG_FID, ORIG_NAME
    # End _get_overlap_fields method

    def _get_geoms_attributes(self, feature_class: FeatureClass | None) \
            -> tuple[list['BaseGeometry'], list]:
        """
        Get Geometries and Attributes
        """
        fids = []
        geoms = []
        if not feature_class:
            return geoms, fids
        cursor = feature_class.select(
            fields=[ORIG_FID], geometry_option=GeometryOption.wkb)
        while features := cursor.fetchmany(FETCH_SIZE):
            features, geometries = to_shapely(
                features, transformer=None, option=DimensionOption.TWO_D,
                filter_empty=True)
            if not features:
                continue
            fids.extend([fid for _, fid in features])
            geoms.extend(geometries)
        return geoms, fids
    # End _get_geoms_attributes method
# End CountOverlapMixin class


class NearMixin:
    """
    Near Mixin
    """
    def _get_calculator(self) -> Callable:
        """
        Get Calculator
        """
        if self._is_geodesic:
            return self._calculate_geodesic
        return self._calculate_planar
    # End _get_calculator method

    def _find_nearest(self, name: str, exclusive: bool,
                      src_geoms: 'ndarray', src_fids: 'ndarray',
                      op_geoms: 'ndarray', op_fids: 'ndarray',
                      **kwargs) -> list[tuple]:
        """
        Find Closest (just one match)
        """
        tree = STRtree(op_geoms)
        (src_indexes, op_indexes), distances = tree.query_nearest(
            src_geoms, max_distance=self._distance_radius, return_distance=True,
            all_matches=False, exclusive=exclusive)
        if not len(distances):
            return []
        else:
            lines = shortest_line(src_geoms[src_indexes], op_geoms[op_indexes])
            # noinspection bad-argument-type
            return self._build_records(
                src_fids=src_fids[src_indexes], op_fids=op_fids[op_indexes],
                distances=distances, lines=lines, name=name, **kwargs)
    # End _find_nearest method

    def _build_records(self, src_fids: 'ndarray', op_fids: 'ndarray',
                       distances: 'ndarray', lines: 'ndarray', name: str,
                       **kwargs) -> list[tuple]:
        """
        Build Records
        """
        coords = get_coordinates(lines)
        calculator = self._get_calculator()
        records, distances = calculator(distances, coords)
        if INCLUDE_LINE not in kwargs:
            return [(oid, nid, dist, name, 1, *rec)
                    for oid, nid, dist, rec in
                    zip(src_fids, op_fids, distances, records)]
        mask = distances > 0
        distances = distances[mask]
        lines, validity = self._prepare_lines(lines[mask], distances)
        src_fids = src_fids[mask][validity]
        op_fids = op_fids[mask][validity]
        records = records[mask][validity]
        if GROUP_VALUE not in kwargs:
            return [(line, oid, nid, dist, name, 1, *rec)
                    for oid, nid, dist, rec, line in
                    zip(src_fids, op_fids, distances, records, lines)]
        else:
            group_value = kwargs[GROUP_VALUE]
            return [(line, group_value, oid, nid, dist, name, 1, *rec)
                    for oid, nid, dist, rec, line in
                    zip(src_fids, op_fids, distances, records, lines)]
    # End _build_records method

    def _prepare_lines(self, lines: 'ndarray', distances: 'ndarray') \
            -> tuple[list[LineString], 'ndarray']:
        """
        Prepare Lines by densifying (useful for long lines, apply to all)
        and transform to the source CRS from the distance CRS.
        """
        # noinspection unresolved-references
        crs = get_crs_from_source(self.source)
        # noinspection unresolved-references
        srs_id = self.source.spatial_reference_system.srs_id
        lines = [segmentize(line, max_segment_length=dist)
                 for line, dist in zip(lines, distances / 10.)]
        lines = asarray(lines, dtype=object)
        # noinspection unresolved-references
        transformer = self._get_transformer_or_guess(self._distance_crs, crs)
        # noinspection unresolved-references
        transformer = make_transformer_function(
            self._get_target_shape_type(), has_z=False,
            has_m=False, transformer=transformer)
        if not (skip := transformer is None):
            lines = transformer(lines)
        validity = get_validity(lines, skip)
        lines = [LineString.from_wkb(line.wkb, srs_id=srs_id) for line in lines]
        return lines, validity
    # End _prepare_lines method

    def _get_operator_data(self, scratch: MemoryGeoPackage,
                           operator: FeatureClass, id_: int,
                           src_geoms: 'ndarray', src_fids: 'ndarray',
                           src_grps: Union[list, 'ndarray'], fields: FIELDS) \
            -> tuple[bool, 'ndarray', 'ndarray', Union[list, 'ndarray']]:
        """
        Get Operator Geometries in the Distance CRS and the Feature IDs
        """
        # noinspection unresolved-references
        if exclusive := check_same_element(self.source, operator):
            op_geoms = src_geoms
            op_fids = src_fids
            op_grps = src_grps
        else:
            # noinspection unresolved-references
            query = self._make_query(operator, scratch, id_)
            fc = etl_source(query)
            if not len(fc):
                return (exclusive, array([], dtype=object),
                        array([], dtype=int), [])
            op_geoms, op_fids, op_grps = self._get_geoms_and_ids(fc, fields)
        return exclusive, op_geoms, op_fids, op_grps
    # End _get_operator_data method

    @property
    def _intermediate_fields(self) -> FIELDS:
        """
        Intermediate Fields
        """
        return (ORIG_FID, NEAR_FID, NEAR_DIST, NEAR_FC, NEAR_RANK,
                FROM_X, FROM_Y, NEAR_X, NEAR_Y, NEAR_ANGLE)
    # End _intermediate_fields property

    @property
    def _is_geodesic(self) -> bool:
        """
        Is Geodesic
        """
        # noinspection unresolved-references
        if not self.source_crs.is_projected:
            return True
        # noinspection unresolved-references
        return self._option == SearchRadiusOption.GEODESIC
    # End _is_geodesic property

    @cached_property
    def _distance_crs(self) -> 'CRS':
        """
        Distance CRS
        """
        if not self._is_geodesic:
            # noinspection unresolved-references
            return self.source_crs
        # noinspection unresolved-references
        return get_equidistant_from_extent(
            self._overall_extent) or self.source_crs
    # End _distance_crs method

    @cached_property
    def _overall_extent(self) -> Extent:
        """
        Get Overall Extent
        """
        if extent := ANALYSIS_SETTINGS.extent:
            return extent
        # noinspection unresolved-references
        fcs = self.source, *self._operator
        transformations = ANALYSIS_SETTINGS.geographic_transformations
        return Extent.from_feature_classes(fcs, transformations)
    # End _overall_extent property

    def _get_source_data(self) -> tuple['ndarray', 'ndarray', list]:
        """
        Get Source Feature Class Geometries, track Feature Identifiers,
        and retrieve grouping values.
        """
        fids = []
        groups = []
        geometries = []
        # noinspection unresolved-references
        transformer = self._get_distance_transformer(self.source)
        # noinspection unresolved-references
        with self.source.geopackage.connection as cin:
            # noinspection unresolved-references
            cursor = cin.execute(self.select_only_fid)
            while features := cursor.fetchmany(FETCH_SIZE):
                features, geoms = to_shapely(
                    features, transformer=transformer,
                    option=DimensionOption.TWO_D, filter_empty=True)
                if not features:
                    continue
                _, ids, *grps = zip(*features)
                fids.extend(ids)
                if grps:
                    grps, = grps
                groups.extend(grps)
                geometries.extend(geoms)
        if not groups:
            groups = ones_like(geometries, dtype=int).tolist()
        return asarray(geometries, dtype=object), array(fids, dtype=int), groups
    # End _get_source_data method

    def _get_distance_transformer(self, feature_class: FeatureClass) \
            -> Callable | None:
        """
        Get Distance Transformer
        """
        crs = get_crs_from_source(feature_class)
        # noinspection unresolved-references
        transformer = self._get_transformer_or_guess(crs, self._distance_crs)
        return make_transformer_function(
            feature_class.shape_type, has_z=feature_class.has_z,
            has_m=feature_class.has_m, transformer=transformer)
    # End _get_distance_transformer method

    @cached_property
    def _distance_radius(self) -> float | None:
        """
        Get Radius in Distance CRS Units
        """
        # noinspection unresolved-references
        if (unit := self._radius) is None:
            return None
        if isinstance(unit, LinearUnit):
            value = unit.metres
        else:
            extent = self._overall_extent
            coordinates = get_coordinates([extent.polygon.centroid])
            # noinspection bad-argument-type,unresolved-references
            value = nanmean(degrees_to_metres(
                extent.crs, coordinates=coordinates, value=unit.value))
        # noinspection bad-argument-type
        if to_unit := LINEAR_UNIT_CLASS_MAP.get(
                get_unit_name(self._distance_crs)):
            # noinspection unsupported-operator
            value *= get_unit_conversion(LengthUnit.METERS, to_unit(0).unit)
        # noinspection bad-return
        return value
    # End _distance_radius method

    @staticmethod
    def _get_geoms_and_ids(feature_class: FeatureClass, fields: FIELDS) \
            -> tuple['ndarray', 'ndarray', list]:
        """
        Get Geometries, Feature Identifiers, and Grouping Data
        """
        fids = []
        geoms = []
        groups = []
        cursor = feature_class.select(
            fields=fields, geometry_option=GeometryOption.wkb)
        while features := cursor.fetchmany(FETCH_SIZE):
            features, geometries = to_shapely(
                features, transformer=None, option=DimensionOption.TWO_D,
                filter_empty=True)
            if not features:
                continue
            _, ids, *grps = zip(*features)
            fids.extend(ids)
            if grps:
                grps, = grps
            groups.extend(grps)
            geoms.extend(geometries)
        if not groups:
            groups = ones_like(geoms, dtype=int).tolist()
        return asarray(geoms, dtype=object), array(fids, dtype=int), groups
    # End _get_geoms_and_ids method

    def _calculate_geodesic(self, distances: 'ndarray', coords: 'ndarray') \
            -> tuple['ndarray', 'ndarray']:
        """
        Calculate Coordinates and Angles for Geodesic
        """
        coords = xy_to_dd(self._distance_crs, coords)
        records = self._flatten_coordinates(coords)
        # noinspection unresolved-references
        distances *= get_unit_conversion(LengthUnit.METERS, self._unit)
        if not (geod := self._distance_crs.get_geod()):  # pragma: no cover
            warn('Cannot calculate angle for a CRS without a Geod',
                 category=CoordinateSystemNotSupportedWarning,
                 skip_file_prefixes=SKIP_FILE_PREFIXES)
            return records, distances
        forward, _, _ = geod.inv(
            lons1=records[:, 0], lats1=records[:, 1],
            lons2=records[:, 2], lats2=records[:, 3])
        records[:, 4] = forward
        return records, distances
    # End _calculate_geodesic method

    def _calculate_planar(self, distances: 'ndarray', coords: 'ndarray') \
            -> tuple['ndarray', 'ndarray']:
        """
        Calculate Coordinates and Angles for Planar
        """
        records = self._flatten_coordinates(coords)
        # noinspection bad-argument-type
        if from_unit := LINEAR_UNIT_CLASS_MAP.get(
                get_unit_name(self._distance_crs)):
            # noinspection unresolved-references
            distances *= get_unit_conversion(from_unit(0).unit, self._unit)
        delta_x = records[:, 2] - records[:, 0]
        delta_y = records[:, 3] - records[:, 1]
        records[:, 4] = degrees(arctan2(delta_y, delta_x))
        return records, distances
    # End _calculate_planar method

    @staticmethod
    def _flatten_coordinates(coords: 'ndarray') -> 'ndarray':
        """
        Flatten Coordinates, structure is from x, from y, near x, near y,
        and a placeholder for angle.
        """
        records = full((len(coords) // 2, 5), fill_value=nan, dtype=float)
        records[:, 0] = coords[:, 0][::2]
        records[:, 1] = coords[:, 1][::2]
        records[:, 2] = coords[:, 0][1::2]
        records[:, 3] = coords[:, 1][1::2]
        return records
    # End _flatten_coordinates method
# End NearMixin class


if __name__ == '__main__':  # pragma: no cover
    pass
