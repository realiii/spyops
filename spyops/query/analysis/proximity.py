# -*- coding: utf-8 -*-
"""
Query Classes for management.proximity module
"""


import sys
from abc import ABCMeta, abstractmethod
from concurrent.futures.thread import ThreadPoolExecutor as PoolExecutor
from datetime import datetime
from functools import cached_property, partial
from typing import (
    Callable, Generator, Iterator, NamedTuple, TYPE_CHECKING)
from warnings import warn

from fudgeo import FeatureClass, Field, MemoryGeoPackage
from fudgeo.constant import COMMA_SPACE, FETCH_SIZE
from fudgeo.enumeration import FieldType, ShapeType
from fudgeo.util import escape_name
from numpy import array, asarray, isfinite, ones_like, unique
from shapely import GeometryCollection, MultiPolygon
from shapely.linear import shortest_line
from shapely.measurement import length
from shapely.strtree import STRtree

from spyops.crs.transform import make_transformer_function
from spyops.crs.util import crs_from_srs
from spyops.environment import ANALYSIS_SETTINGS, Extent, Setting
from spyops.environment.context import Swap
from spyops.environment.core import HasZM, ZMConfig, zm_config
from spyops.geometry.enumeration import DimensionOption
from spyops.geometry.format import to_shapely
from spyops.geometry.lookup import FUDGEO_GEOMETRY_LOOKUP
from spyops.geometry.multi import build_dissolved
from spyops.geometry.proximity import geodesic_buffer, planar_buffer
from spyops.geometry.util import get_validity
from spyops.query.base import (
    AbstractQueryDissolve, AbstractSourceUpdateQuery, BaseQuerySelect,
    QueryFeatureIntermediate)
from spyops.query.mixin import NearMixin, UnitTypeMixin
from spyops.shared.constant import (
    DOT, DRID, EMPTY, MULTI, SKIP_FILE_PREFIXES, TIMESTAMP)
from spyops.shared.enumeration import (
    BufferTypeOption, EndOption, SearchRadiusOption, SideOption)
from spyops.shared.exception import DistanceCalculationWarning, UnitParseWarning
from spyops.shared.field import (
    ORIG_FID, add_orig_fid, clone_field, get_geometry_column_name,
    make_field_names, make_unique_fields, validate_fields)
from spyops.shared.hint import (
    ELEMENT, FEATURE_CLASSES, FIELDS, NAMES, OPT_FIELD, UNIT, XY_TOL)
from spyops.shared.keywords import (
    CRS_KEY, END_OPTION, GROUP_VALUE, INCLUDE_LINE, RESOLUTION, SHAPE_TYPE_KEY,
    SIDE_OPTION)
from spyops.shared.util import get_smallest_indexes, is_empty_or_none
from spyops.unit.enumeration import DistanceUnit, LengthUnit
from spyops.unit.linear import DISTANCE_UNIT_LUT, Metres
from spyops.unit.util import get_unit_name, unit_factory


if TYPE_CHECKING:  # pragma: no cover
    from sqlite3 import Connection
    from fudgeo import Table
    from numpy import ndarray
    from shapely import Polygon


class BufferConfig(NamedTuple):
    """
    Buffer Config
    """
    distance: Field | UNIT
    buffer_type: BufferTypeOption
    side_option: SideOption
    end_option: EndOption
    resolution: int
# End BufferConfig class


class AbstractQueryBufferDissolve(AbstractQueryDissolve, UnitTypeMixin,
                                  metaclass=ABCMeta):
    """
    Abstract Query Buffer Dissolve Class
    """
    def __init__(self, source: FeatureClass, target: FeatureClass, *,
                 distance: Field | UNIT, buffer_type: BufferTypeOption,
                 fields: FIELDS | None, side_option: SideOption,
                 end_option: EndOption, resolution: int, where_clause: str,
                 xy_tolerance: XY_TOL) -> None:
        """
        Initialize the AbstractQueryBufferDissolve class
        """
        super().__init__(
            source, target=target, fields=fields or [], as_multi_part=True,
            where_clause=where_clause, xy_tolerance=xy_tolerance)
        # noinspection argument-list
        self._config: BufferConfig = BufferConfig(
            distance=distance, buffer_type=buffer_type, side_option=side_option,
            end_option=end_option, resolution=resolution)
        self._counter: int = 0
    # End init built-in

    def _get_where_filter(self, element: FeatureClass) -> str:
        """
        Get Where Filter combining spatial index and attribute clauses
        """
        index_where = self._spatial_index_where(element)
        where_clause = self._get_where_clause()
        if index_where:
            return f'{index_where} AND ({where_clause})'
        return f'WHERE {where_clause}'
    # End _get_where_filter method

    @cached_property
    def buffer_type(self) -> BufferTypeOption:
        """
        Buffer Type
        """
        type_ = self._config.buffer_type
        if type_ == BufferTypeOption.GEODESIC:
            return type_
        has_linear, has_angular = self._unit_types
        if has_linear and has_angular:
            return BufferTypeOption.GEODESIC
        is_projected = self.source_crs.is_projected
        if (is_projected and has_angular) or (not is_projected and has_linear):
            return BufferTypeOption.GEODESIC
        return type_
    # End buffer_type property

    @cached_property
    def _buffer_function(self) -> Callable:
        """
        Buffer Function
        """
        kwargs = {
            CRS_KEY: self.source_crs,
            SHAPE_TYPE_KEY: self.source.shape_type,
            SIDE_OPTION: self._config.side_option,
            END_OPTION: self._config.end_option,
            RESOLUTION: self._config.resolution,
            str(Setting.XY_TOLERANCE): self._xy_tolerance,
        }
        if self.buffer_type == BufferTypeOption.PLANAR:
            func = planar_buffer
        else:
            func = geodesic_buffer
        return partial(func, **kwargs)
    # End _buffer_function property

    def _build_distance_field(self) -> str:
        """
        Build the distance field
        """
        if not self._is_distance_from_field:
            return EMPTY
        # noinspection unresolved-references
        name = self._config.distance.escaped_name
        distance = f'{COMMA_SPACE}{name}'
        if not self._is_numeric_field:
            return distance
        unit = get_unit_name(self.source_crs)
        return f"{distance} || ' {unit}' AS {name}"
    # End _build_distance_field method

    def _get_target_shape_type(self) -> ShapeType:
        """
        Get Target Shape Type based on Output Type Option and Source Shape Type
        """
        return ShapeType.multi_polygon
    # End _get_target_shape_type method

    @cached_property
    def source_transformer(self) -> Callable | None:
        """
        Source Transformer, overloaded since we treat the geometry source
        as being the buffers which will always be MultiPolygons
        """
        elm = self.source
        transformer = self._get_transformer(elm)
        return make_transformer_function(
            self._get_target_shape_type(), has_z=False, has_m=False,
            transformer=transformer)
    # End source_transformer property

    @staticmethod
    def _fetch_features(connection: 'Connection', sql: str, size: int,
                        step: int) -> tuple[list[tuple], 'ndarray']:
        """
        Fetch Features
        """
        start = 1 + (step * size)
        end = (step + 1) * size
        cursor = connection.execute(sql, (start, end))
        features = cursor.fetchall()
        return to_shapely(
            features, transformer=None, option=DimensionOption.TWO_D,
            filter_empty=True)
    # End _fetch_features method

    def show_warning(self) -> None:
        """
        Show Warning
        """
        if not (counter := self._counter):
            return
        distance = self._config.distance
        if self._is_distance_from_field:
            category = UnitParseWarning
            # noinspection unresolved-references
            msg = (f'Unable to parse {counter} distance(s) '
                   f'from {distance.name}')
        else:
            category = DistanceCalculationWarning
            msg = (f'Unable to calculate {counter} distance(s) '
                   f'from {distance !r}')
        warn(msg, category=category, skip_file_prefixes=SKIP_FILE_PREFIXES)
    # End show_warning method

    def dissolved_geometries(self) -> Generator[
            dict[int, MultiPolygon], None, None]:
        """
        Dissolved Geometries stored as a dictionary of Dense Rank IDs
        and Multi-Part Geometries.  Page over the number of groups to
        avoid loading all geometries into memory at once.

        This method builds up a dictionary of geometries and yields it when it
        reaches (or exceeds) fetch size.  There is an expectation that when a
        geometry is stitched together with its aggregate row that the geometry
        will be popped from the dictionary.
        """
        size = FETCH_SIZE // 5
        steps, remainder = divmod(self.group_count, size)
        steps += bool(remainder)
        sql = self.select_geometry
        if self._is_distance_from_field:
            yield from self._from_field(sql, size=size, steps=steps)
        else:
            yield from self._from_distance(sql, size=size, steps=steps)
    # End dissolved_geometries method

    @abstractmethod
    def _from_field(self, sql: str, size: int, steps: int) \
            -> Generator[dict[int, MultiPolygon], None, None]:
        """
        Buffer and Dissolve using Distances from Field
        """
        pass
    # End _from_field method

    @abstractmethod
    def _from_distance(self, sql: str, size: int, steps: int) \
            -> Generator[dict[int, MultiPolygon], None, None]:
        """
        Buffer and Dissolve using Distances from Input Distance
        """
        pass
    # End _from_distance method

    def _dissolve_and_transform(self, geoms: 'ndarray', ids: 'ndarray') \
            -> dict[int, MultiPolygon]:
        """
        Filter out None and Empty Geometries, Dissolve groups of Polygons,
        and then Apply Transform
        """
        mask = ~is_empty_or_none(geoms)
        if not mask.any():
            return {}
        geometries, ids = self._dissolve_polygons(geoms[mask], ids[mask])
        if transformer := self.source_transformer:
            geometries = transformer(geometries)
            validity = get_validity(geometries, skip=transformer is None)
            ids = ids[validity]
            geometries = geometries[validity]
        return dict(zip(ids, geometries))
    # End _dissolve_and_transform method

    def _dissolve_polygons(self, geoms: 'ndarray', ids: 'ndarray') \
            -> tuple[list, 'ndarray']:
        """
        Dissolve Polygons
        """
        builder = partial(build_dissolved, shape_type=ShapeType.multi_polygon,
                          grid_size=self._xy_tolerance)
        unique_ids = unique(ids)
        parts = [geoms[ids == i] for i in unique_ids]
        with PoolExecutor() as executor:
            geoms: list = list(executor.map(builder, parts))
        return geoms, unique_ids
    # End _dissolve_polygons method

    def _get_units(self, features: list[tuple]) \
            -> tuple[list[UNIT | None], 'ndarray']:
        """
        Get Units and Conversion Validity
        """
        units = [unit_factory(feature[-1]) for feature in features]
        valid = array([unit is not None for unit in units], dtype=bool)
        self._counter += (~valid).sum()
        return units, valid
    # End _get_units method

    def _get_distances(self, geoms: 'ndarray', units: list[UNIT | None]) \
            -> tuple['ndarray', 'ndarray']:
        """
        Get Distances and Distance Validity
        """
        distances = self._convert_units(
            self.buffer_type == BufferTypeOption.GEODESIC, crs=self.source_crs,
            geoms=geoms, units=units)
        valid = isfinite(distances)
        self._counter += (~valid).sum()
        return distances, valid
    # End _get_distances method

    def _get_distances_broadcast(self, geoms: 'ndarray', unit: UNIT) \
            -> tuple['ndarray', 'ndarray']:
        """
        Get Distances and Distance Validity, broadcasting unit to all geometries
        """
        distances = self._convert_unit(
            self.buffer_type == BufferTypeOption.GEODESIC, crs=self.source_crs,
            geoms=geoms, unit=unit)
        valid = isfinite(distances)
        self._counter += (~valid).sum()
        # noinspection bad-return
        return distances, valid
    # End _get_distances_broadcast method
# End AbstractQueryBufferDissolve class


class QueryBufferDissolveList(AbstractQueryBufferDissolve):
    """
    Queries for Buffer (Dissolve List)
    """
    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        return self._fields
    # End _get_unique_fields method

    @property
    def select(self) -> str:
        """
        Selection Query
        """
        elm = self.source
        index_where = self._get_where_filter(elm)
        return f"""
            SELECT {DRID}, {self._group_names}
            FROM (SELECT dense_rank() OVER (
                    ORDER BY {self._group_names}) AS {DRID}, {self._group_names} 
                  FROM {elm.escaped_name} {index_where})
            GROUP BY {DRID} 
        """
    # End select property

    @property
    def select_geometry(self) -> str:
        """
        Select Geometry
        """
        elm = self.source
        geom_type = self._get_geom_col_and_type(elm)
        index_where = self._get_where_filter(elm)
        distance = self._build_distance_field()
        return f"""
            SELECT * 
            FROM (SELECT {geom_type}, dense_rank() OVER (
                    ORDER BY {self._group_names}) AS {DRID}{distance}
                  FROM {elm.escaped_name} {index_where})
            WHERE {DRID} BETWEEN ? AND ?
        """
    # End select_geometry property

    def _from_field(self, sql: str, size: int, steps: int) \
            -> Generator[dict[int, MultiPolygon], None, None]:
        """
        Buffer and Dissolve using Distances from Field
        """
        dissolved = {}
        bufferer = self._buffer_function
        # noinspection bad-context-manager
        with self.source.geopackage.connection as cin:
            for step in range(steps):
                features, geometries = self._fetch_features(
                    cin, sql=sql, size=size, step=step)
                if not features:
                    continue
                units, valid = self._get_units(features)
                if not valid.any():
                    continue
                ids = array([i for _, i, _ in features], dtype=int)
                ids = ids[valid]
                geometries = geometries[valid]
                distances, valid = self._get_distances(geometries, units=units)
                if not valid.any():
                    continue
                polygons = bufferer(geometries[valid], distances[valid])
                dissolved.update(
                    self._dissolve_and_transform(polygons, ids[valid]))
                if len(dissolved) >= FETCH_SIZE:
                    yield dissolved
        yield dissolved
    # End _from_field method

    def _from_distance(self, sql: str, size: int, steps: int) \
            -> Generator[dict[int, MultiPolygon], None, None]:
        """
        Buffer and Dissolve using Distances from Input Distance
        """
        dissolved = {}
        bufferer = self._buffer_function
        unit = self._config.distance
        # noinspection bad-context-manager
        with self.source.geopackage.connection as cin:
            for step in range(steps):
                features, geometries = self._fetch_features(
                    cin, sql=sql, size=size, step=step)
                if not features:
                    continue
                # noinspection bad-argument-type
                distances, valid = self._get_distances_broadcast(
                    geometries, unit=unit)
                if not valid.any():
                    continue
                ids = array([i for _, i in features], dtype=int)
                polygons = bufferer(geometries[valid], distances[valid])
                dissolved.update(
                    self._dissolve_and_transform(polygons, ids[valid]))
                if len(dissolved) >= FETCH_SIZE:
                    yield dissolved
        yield dissolved
    # End _from_distance method
# End QueryBufferDissolveList class


class QueryBufferDissolveAll(AbstractQueryBufferDissolve):
    """
    Queries for Buffer (Dissolve All)
    """
    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        return []
    # End _get_unique_fields method

    @property
    def select(self) -> str:
        """
        Selection Query
        """
        return EMPTY
    # End select property

    @property
    def select_geometry(self) -> str:
        """
        Select Geometry
        """
        elm = self.source
        geom_type = self._get_geom_col_and_type(elm)
        index_where = self._get_where_filter(elm)
        distance = self._build_distance_field()
        return f"""
            SELECT {geom_type}{distance} 
            FROM {elm.escaped_name} {index_where}
        """
    # End select_geometry property

    @cached_property
    def group_count(self) -> int:
        """
        Group Count
        """
        return len(self.source)
    # End group_count property

    def _from_field(self, sql: str, size: int, steps: int) \
            -> Generator[dict[int, MultiPolygon], None, None]:
        """
        Buffer and Dissolve using Distances from Field
        """
        counter = 0
        dissolved = {}
        bufferer = self._buffer_function
        # noinspection bad-context-manager
        with self.source.geopackage.connection as cin:
            cursor = cin.execute(sql)
            while features := cursor.fetchmany(size):
                features, geometries = to_shapely(
                    features, transformer=None, option=DimensionOption.TWO_D,
                    filter_empty=True)
                if not features:
                    continue
                units, valid = self._get_units(features)
                if not valid.any():
                    continue
                geometries = geometries[valid]
                distances, valid = self._get_distances(geometries, units=units)
                if not valid.any():
                    continue
                polygons = bufferer(geometries[valid], distances[valid])
                ids = ones_like(polygons, dtype=int) * counter
                dissolved.update(self._dissolve_and_transform(polygons, ids))
                counter += 1
        yield from self._build_single_polygon(dissolved)
    # End _from_field method

    def _from_distance(self, sql: str, size: int, steps: int) \
            -> Generator[dict[int, MultiPolygon], None, None]:
        """
        Buffer and Dissolve using Distances from Input Distance
        """
        counter = 0
        dissolved = {}
        crs = self.source_crs
        is_geodesic = self.buffer_type == BufferTypeOption.GEODESIC
        bufferer = self._buffer_function
        unit = self._config.distance
        # noinspection bad-context-manager
        with self.source.geopackage.connection as cin:
            cursor = cin.execute(sql)
            while features := cursor.fetchmany(size):
                features, geometries = to_shapely(
                    features, transformer=None, option=DimensionOption.TWO_D,
                    filter_empty=True)
                if not features:
                    continue
                # noinspection bad-argument-type
                distances = self._convert_unit(
                    is_geodesic, crs=crs, geoms=geometries, unit=unit)
                # NOTE distance validity
                valid = isfinite(distances)
                self._counter += (~valid).sum()
                if not valid.any():
                    continue
                polygons = bufferer(geometries[valid], distances[valid])
                ids = ones_like(polygons, dtype=int) * counter
                dissolved.update(self._dissolve_and_transform(polygons, ids))
                counter += 1
        yield from self._build_single_polygon(dissolved)
    # End _from_distance method

    def _build_single_polygon(self, dissolved: dict[int, MultiPolygon]) \
            -> Generator[dict[int, MultiPolygon], None, None]:
        """
        Build Single Dissolved Polygon from Page-Dissolved Geometries
        """
        key = 1
        if not dissolved:
            yield {key: MultiPolygon([])}
        elif len(dissolved) == 1:
            _, result = dissolved.popitem()
            yield {key: result}
        else:
            geometries = array(list(dissolved.values()))
            # NOTE grid size is used here since we are dealing with
            #  geometry post-transformation
            # noinspection bad-assignment
            result: MultiPolygon = build_dissolved(
                geometries, shape_type=ShapeType.multi_polygon,
                grid_size=self.grid_size)
            yield {key: result}
    # End _build_single_polygon method
# End QueryBufferDissolveAll class


class QueryBufferDissolveNone(AbstractQueryBufferDissolve):
    """
    Queries for Buffer (Dissolve None)
    """
    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        return add_orig_fid(self.source)
    # End _get_unique_fields method

    @property
    def select(self) -> str:
        """
        Selection Query
        """
        elm = self.source
        # noinspection unresolved-references
        name = self.source.primary_key_field.escaped_name
        field_names = make_field_names(self._get_unique_fields()[1:])
        # NOTE double up on the key name, first value is used for lookup in
        #  the geometry dictionary, the second is used to store in ORIG_FID
        key_names = self._concatenate(name, name)
        field_names = self._concatenate(key_names, field_names)
        index_where = self._get_where_filter(elm)
        return f"""
            SELECT {field_names} 
            FROM {elm.escaped_name} {index_where}
        """
    # End select property

    @property
    def select_geometry(self) -> str:
        """
        Select Geometry
        """
        elm = self.source
        geom_type = self._get_geom_col_and_type(elm)
        index_where = self._get_where_filter(elm)
        distance = self._build_distance_field()
        # noinspection unresolved-references
        name = self.source.primary_key_field.escaped_name
        geom_and_fid = self._concatenate(geom_type, name)
        return f"""
            SELECT {geom_and_fid}{distance} 
            FROM {elm.escaped_name} {index_where}
        """
    # End select_geometry property

    @cached_property
    def group_count(self) -> int:
        """
        Group Count
        """
        return len(self.source)
    # End group_count property

    def _from_field(self, sql: str, size: int, steps: int) \
            -> Generator[dict[int, MultiPolygon], None, None]:
        """
        Buffer and Dissolve using Distances from Field
        """
        dissolved = {}
        bufferer = self._buffer_function
        # noinspection bad-context-manager
        with self.source.geopackage.connection as cin:
            cursor = cin.execute(sql)
            while features := cursor.fetchmany(size):
                features, geometries = to_shapely(
                    features, transformer=None, option=DimensionOption.TWO_D,
                    filter_empty=True)
                if not features:
                    continue
                units, valid = self._get_units(features)
                if not valid.any():
                    continue
                ids = array([i for _, i, _ in features], dtype=int)
                ids = ids[valid]
                geometries = geometries[valid]
                distances, valid = self._get_distances(geometries, units=units)
                if not valid.any():
                    continue
                polygons = bufferer(geometries[valid], distances[valid])
                dissolved.update(
                    self._dissolve_and_transform(polygons, ids[valid]))
                if len(dissolved) >= FETCH_SIZE:
                    yield dissolved
        yield dissolved
    # End _from_field method

    def _from_distance(self, sql: str, size: int, steps: int) \
            -> Generator[dict[int, MultiPolygon], None, None]:
        """
        Buffer and Dissolve using Distances from Input Distance
        """
        dissolved = {}
        bufferer = self._buffer_function
        unit = self._config.distance
        # noinspection bad-context-manager
        with self.source.geopackage.connection as cin:
            cursor = cin.execute(sql)
            while features := cursor.fetchmany(size):
                features, geometries = to_shapely(
                    features, transformer=None, option=DimensionOption.TWO_D,
                    filter_empty=True)
                if not features:
                    continue
                # noinspection bad-argument-type
                distances, valid = self._get_distances_broadcast(
                    geometries, unit=unit)
                if not valid.any():
                    continue
                ids = array([i for _, i in features], dtype=int)
                polygons = bufferer(geometries[valid], distances[valid])
                dissolved.update(
                    self._dissolve_and_transform(polygons, ids[valid]))
                if len(dissolved) >= FETCH_SIZE:
                    yield dissolved
        yield dissolved
    # End _from_distance method

    # noinspection method-overriding
    def _dissolve_polygons(self, geoms: 'ndarray', ids: 'ndarray') \
            -> tuple['ndarray', 'ndarray']:
        """
        Dissolve Polygons
        """
        return geoms, ids
    # End _dissolve_polygons method
# End QueryBufferDissolveNone class


class QueryMultipleBuffer(AbstractQueryBufferDissolve):
    """
    Query Multiple Buffer
    """
    def __init__(self, source: FeatureClass, target: FeatureClass,
                 distance_unit: DistanceUnit, distances: list[float], *,
                 buffer_type: BufferTypeOption, overlapping: bool,
                 only_outside: bool, field_name: str | None, resolution: int,
                 where_clause: str, xy_tolerance: XY_TOL) -> None:
        """
        Initialize the QueryMultipleBuffer class
        """
        side_option = self._get_side_option(source, only_outside=only_outside)
        super().__init__(source=source, target=target, distance=Metres(0),
                         buffer_type=buffer_type, fields=None,
                         side_option=side_option, end_option=EndOption.ROUND,
                         resolution=resolution, where_clause=where_clause,
                         xy_tolerance=xy_tolerance)
        self._distance_unit: DistanceUnit = distance_unit
        self._distances: list[float] = sorted(set(distances))
        self._overlapping: bool = overlapping
        self._only_outside: bool = only_outside
        self._field_name: str | None = field_name
    # End init built-in

    def __iter__(self) -> Iterator[tuple[QueryBufferDissolveNone, str]]:
        """
        Iterate over the query results
        """
        config = self._config
        units, labels = self._distances_and_labels()
        for unit, label in reversed(list(zip(units, labels))):
            # noinspection bad-argument-type
            query = QueryBufferDissolveNone(
                source=self.source, target=None, buffer_type=self.buffer_type,
                fields=None, distance=unit, side_option=config.side_option,
                end_option=config.end_option, resolution=config.resolution,
                where_clause=self._where_clause,
                xy_tolerance=self._xy_tolerance)
            update_sql = self._make_update_sql(label)
            yield query, update_sql
    # End iter built-in

    def _make_update_sql(self, distance: UNIT) -> str:
        """
        Make Update SQL
        """
        if not self._distance_field:
            return EMPTY
        field = self._get_unique_fields()[-1]
        return f"""
            UPDATE {self.target.escaped_name}
            SET {field.escaped_name} = '{distance}'
            WHERE {field.escaped_name} IS NULL
        """
    # End _make_update_sql method

    def _distances_and_labels(self) -> tuple[list[UNIT], list[str]]:
        """
        Distances as Units and Corresponding Labels
        """
        unit = DISTANCE_UNIT_LUT[self._distance_unit]
        if ShapeType.polygon not in self.source.shape_type:
            units = [unit(d) for d in self._distances if d > 0]
            return units, self._make_labels(units)
        if self._overlapping:
            return self._distances_labels_overlap(unit)
        else:
            return self._distance_labels_sans(unit)
    # End _distances_and_labels method

    def _distances_labels_overlap(self, unit: type[UNIT]) \
            -> tuple[list[UNIT], list[str]]:
        """
        Distances and Labels for Overlapping Polygons (aka Dissolve NONE)
        """
        if self._only_outside:
            negatives = [d for d in self._distances if d < 0][::-1]
            positives = [d for d in self._distances if d > 0]
            units = [unit(d) for d in [*negatives, *positives]]
            labels = self._make_labels(units)
        else:
            units = self._include_original_polygon(unit)
            if 0 in self._distances:
                labels = self._make_labels(units)
            else:
                labels = [str(unit) if unit.value else EMPTY for unit in units]
        return units, labels
    # End _distances_labels_overlap method

    def _distance_labels_sans(self, unit: type[UNIT]) \
            -> tuple[list[UNIT], list[str]]:
        """
        Distance Labels for Non-Overlapping Polygons (aka Dissolve ALL)
        """
        if self._only_outside:
            units = [unit(d) for d in self._distances if d]
        else:
            units = self._include_original_polygon(unit)
        return units, self._make_labels(units)
    # End _distance_labels_sans method

    @staticmethod
    def _make_labels(units: list[UNIT]) -> list[str]:
        """
        Make Labels
        """
        return [str(unit) for unit in units]
    # End _make_labels method

    def _include_original_polygon(self, unit: type[UNIT]) -> list[UNIT]:
        """
        Include Original Polygon
        """
        if min(self._distances) < 0:
            return [unit(d) for d in sorted({0, *self._distances})]
        return [unit(d) for d in self._distances]
    # End _include_original_polygon method

    @cached_property
    def _distance_field(self) -> OPT_FIELD:
        """
        Distance Field
        """
        if not (name := self._field_name):
            return None
        if isinstance(name, Field):
            name = name.name
        if not isinstance(name, str):
            return None
        if not (name := name.strip()):
            return None
        return Field(name, data_type=FieldType.text)
    # End _distance_field property

    # noinspection method-overriding
    def dissolved_geometries(self) -> list[tuple[MultiPolygon, tuple]]:
        """
        Overload
        """
        ordered = []
        distances = []
        config = self._config
        has_field = self._distance_field is not None
        with MemoryGeoPackage.create() as scratch:
            source = self._create_dissolved_source(scratch)
            units, labels = self._distances_and_labels()
            for unit, label in zip(units, labels):
                # noinspection bad-argument-type
                query = QueryBufferDissolveAll(
                    source=source, target=None, buffer_type=self.buffer_type,
                    fields=None, distance=unit, side_option=config.side_option,
                    end_option=config.end_option, resolution=config.resolution,
                    where_clause=self._where_clause,
                    xy_tolerance=self._xy_tolerance)
                if not (geoms := next(query.dissolved_geometries(), {})):
                    continue
                geom, = geoms.values()
                if geom.is_empty:
                    continue
                if has_field:
                    attrs = label,
                else:
                    attrs = ()
                ordered.append((geom, attrs))
                distances.append(unit.value)
        return self._resolve_overlaps(ordered, distances=distances)
    # End dissolved_geometries method

    def _create_dissolved_source(self, memory: MemoryGeoPackage) \
            -> FeatureClass:
        """
        Create Dissolved Feature Class
        """
        geoms = []
        shape_type = self.source.shape_type
        # noinspection bad-context-manager
        with self.source.geopackage.connection as cin:
            cursor = cin.execute(self.select_geometry)
            while features := cursor.fetchmany(FETCH_SIZE):
                features, geometries = to_shapely(
                    features, transformer=None, option=DimensionOption.TWO_D,
                    filter_empty=True)
                if not features:
                    continue
                geom = build_dissolved(
                    geometries, shape_type=shape_type,
                    grid_size=self._xy_tolerance)
                geoms.append(geom)
        if len(geoms) == 1:
            geom, = geoms
        else:
            geom = build_dissolved(
                asarray(geoms, dtype=object), shape_type=shape_type,
                grid_size=self._xy_tolerance)
        if not self.source.is_multi_part:
            shape_type = f'{MULTI}{shape_type}'
        fc = memory.create_feature_class(
            name=f'memory_{shape_type}_dissolved', overwrite=True,
            shape_type=ShapeType(shape_type),
            srs=self.source.spatial_reference_system)
        if geom is None:
            return fc
        cls = FUDGEO_GEOMETRY_LOOKUP[shape_type][False, False]
        # noinspection bad-context-manager
        with fc.geopackage.connection as cout:
            srs_id = fc.spatial_reference_system.srs_id
            cout.executemany(f"""
                INSERT INTO {fc.escaped_name} ({fc.geometry_column_name}) 
                VALUES (?)
            """, [(cls.from_wkb(geom.wkb, srs_id=srs_id),)])
        return fc
    # End dissolved_geometries method

    def _resolve_overlaps(self, ordered: list[tuple[MultiPolygon, tuple]],
                          distances: list[float]) \
            -> list[tuple[MultiPolygon, tuple]]:
        """
        Resolve Overlaps
        """
        if len(ordered) <= 1:
            return ordered
        geoms, attributes = zip(*ordered)
        if self._only_outside:
            polygons = self._build_only_outside(geoms, distances)
        else:
            polygons = self._build_no_overlaps(geoms)
        if len(distances) != len([d for d in distances if d]):
            attributes = [attrs for attrs, d in zip(attributes, distances) if d]
            if self._distance_field:
                first = None,
            else:
                first = ()
            attributes = [first, *attributes]
        return list(zip(polygons, attributes))
    # End _resolve_overlaps method

    def _build_only_outside(self, geoms: list[MultiPolygon],
                            distances: list[float]) -> list[MultiPolygon]:
        """
        Build Non-Overlapping Polygons for Only Outside
        """
        negatives = []
        negs = [g for g, d in zip(geoms, distances) if d <= 0]
        for i, geom in enumerate(negs, 1):
            poly = geom.difference(GeometryCollection(negs[i:]),
                                   grid_size=self._xy_tolerance)
            negatives.append(poly)
        positives = []
        poss = [g for g, d in zip(geoms, distances) if d > 0][::-1]
        for i, geom in enumerate(poss, 1):
            poly = geom.difference(GeometryCollection(poss[i:]),
                                   grid_size=self._xy_tolerance)
            positives.append(poly)
        return [*negatives, *positives[::-1]]
    # End _build_only_outside method

    def _build_no_overlaps(self, geoms: list[MultiPolygon]) \
            -> list[MultiPolygon]:
        """
        Build No Overlaps
        """
        polygons = []
        for inner, outer in zip(geoms[:-1], geoms[1:]):
            poly = outer.difference(inner, grid_size=self._xy_tolerance)
            polygons.append(poly)
        return [geoms[0], *polygons]
    # End _build_no_overlaps method

    @property
    def select(self) -> str:
        """
        Selection Query
        """
        elm = self.source
        # noinspection unresolved-references
        name = self.source.primary_key_field.escaped_name
        fields = self._get_unique_fields()[1:]
        if self._distance_field:
            fields = fields[:-1]
        field_names = make_field_names(fields)
        # NOTE double up on the key name, first value is used for lookup in
        #  the geometry dictionary, the second is used to store in ORIG_FID
        key_names = self._concatenate(name, name)
        field_names = self._concatenate(key_names, field_names)
        index_where = self._get_where_filter(elm)
        return f"""
            SELECT {field_names} 
            FROM {elm.escaped_name} {index_where}
        """
    # End select property

    @property
    def select_geometry(self) -> str:
        """
        Select Geometry
        """
        elm = self.source
        geom_type = self._get_geom_col_and_type(elm)
        index_where = self._get_where_filter(elm)
        distance = self._build_distance_field()
        return f"""
            SELECT {geom_type}{distance} 
            FROM {elm.escaped_name} {index_where}
        """
    # End select_geometry property

    @property
    def insert(self) -> str:
        """
        Insert Query
        """
        if not self._overlapping:
            return super().insert
        elm = self.target
        fields = validate_fields(elm, fields=elm.fields)
        if self._distance_field:
            fields = fields[:-1]
        insert_field_names = make_field_names(fields)
        geom = get_geometry_column_name(elm)
        insert_field_names = self._concatenate(geom, insert_field_names)
        return self._make_insert(
            elm.escaped_name, field_names=insert_field_names,
            field_count=len(fields) + 1)
    # End insert property

    def _from_field(self, sql: str, size: int, steps: int) \
            -> Generator[dict[int, MultiPolygon], None, None]:  # pragma: no cover
        """
        Overload
        """
        pass
    # End _from_field method

    def _from_distance(self, sql: str, size: int, steps: int) \
            -> Generator[dict[int, MultiPolygon], None, None]:  # pragma: no cover
        """
        Overload
        """
        pass
    # End _from_distance method

    @staticmethod
    def _get_side_option(source: FeatureClass,
                         only_outside: bool) -> SideOption:
        """
        Get Side Option, Only Outside applies to Polygons only
        """
        if not only_outside:
            return SideOption.FULL
        if ShapeType.polygon in source.shape_type:
            return SideOption.ONLY_OUTSIDE
        return SideOption.FULL
    # End _get_side_option method

    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        distance_field = self._distance_field
        if not self._overlapping:
            if distance_field:
                return [distance_field]
            return []
        fields = add_orig_fid(self.source)
        if not distance_field:
            return fields
        distance_field = make_unique_fields(fields, [distance_field])
        return [*fields, *distance_field]
    # End _get_unique_fields method
# End QueryMultipleBuffer class


class QueryCreateThiessenPolygons(BaseQuerySelect):
    """
    Query Create Thiessen Polygons
    """
    def __init__(self, source: FeatureClass, target: FeatureClass,
                 include_attributes: bool, where_clause: str,
                 xy_tolerance: XY_TOL) -> None:
        """
        Initialize the QueryCreateThiessenPolygons class
        """
        super().__init__(source, target=target, where_clause=where_clause,
                         xy_tolerance=xy_tolerance)
        self._include_attributes: bool = include_attributes
    # End init built-in

    def _get_target_shape_type(self) -> ShapeType:
        """
        Get Target Shape Type reducing from multi to single
        """
        return ShapeType.polygon
    # End _get_target_shape_type method

    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields and add ORIG_FID
        """
        if self._include_attributes:
            return add_orig_fid(self.source)
        return [ORIG_FID]
    # End _get_unique_fields method

    @cached_property
    def extent(self) -> 'Polygon':
        """
        Extent for Edge of Polygons, if the extent is set then use it as-is,
        if it is not set then use the extent of the source feature class
        and expand by 10% total.
        """
        if not (extent := ANALYSIS_SETTINGS.extent):
            min_x, min_y, max_x, max_y = self.source_extent
            dx = (max_x - min_x) / 20.
            dy = (max_y - min_y) / 20.
            extent = Extent.from_bounds(
                x_min=min_x - dx, y_min=min_y - dy,
                x_max=max_x + dx, y_max=max_y + dy, crs=self.source_crs)
        # noinspection bad-argument-type
        crs = crs_from_srs(self.spatial_reference_system)
        # noinspection bad-return
        return self._get_extent_polygon(extent, crs=crs).envelope
    # End extent property

    @property
    def select(self) -> str:
        """
        Select from Source including FID with or without attributes
        """
        if self._include_attributes:
            return self.select_with_fid
        return self.select_only_fid
    # End select property

    @cached_property
    def zm_config(self) -> 'ZMConfig':
        """
        ZM Configuration

        Only generating a 2D polygon regardless of the input feature class
        dimensions, which means that the presence of Z or M on the source
        (or from the settings) handled as is_different=True to ensure that
        geometry casting occurs.
        """
        zm = zm_config(self.source)
        is_different = zm.z_enabled or zm.m_enabled
        return ZMConfig(
            is_different=is_different, z_enabled=zm.z_enabled,
            m_enabled=zm.m_enabled)
    # End zm_config property
# End QueryCreateThiessenPolygons class


class QueryNear(NearMixin, AbstractSourceUpdateQuery):
    """
    Query Near
    """
    def __init__(self, source: FeatureClass, operator: FEATURE_CLASSES,
                 search_radius: UNIT | None, search_option: SearchRadiusOption,
                 length_unit: LengthUnit, where_clause: str) -> None:
        """
        Initialize the QueryNear class
        """
        super().__init__(source, where_clause=where_clause)
        self._operator: FEATURE_CLASSES = operator
        self._radius: UNIT | None = search_radius
        self._option: SearchRadiusOption = search_option
        self._unit: LengthUnit = length_unit
    # End init built-in

    def _get_field_names(self) -> NAMES:
        """
        Get Field Names
        """
        _, *field_names = [f.escaped_name for f in self._intermediate_fields]
        return field_names
    # End _get_field_names method

    @property
    def _short_name(self) -> str:
        """
        Short Name
        """
        return 'near'
    # End _short_name property

    def _prepare_source(self) -> None:
        """
        Prepare Source by removing any of the controlled fields and then
        re-add just the controlled fields needed.
        """
        _, *fields = self._intermediate_fields
        self.source.drop_fields(fields)
        self.source.add_fields(fields)
    # End _prepare_source method

    def find_nearest(self) -> Generator[list[tuple], None, None]:
        """
        Find Nearest, data record is:

        Orig FID, Near FID, Near Distance, Near Feature Class Name, Near Rank,
        From X, From Y, Near X, Near Y, and Near Angle
        """
        src_geoms, src_fids, _ = self._get_source_data()
        if not len(src_geoms):
            return
        with MemoryGeoPackage.create() as scratch:
            with Swap(Setting.OUTPUT_COORDINATE_SYSTEM, self._distance_crs):
                for i, operator in enumerate(self._operator):
                    exclusive, op_geoms, op_fids, _ = self._get_operator_data(
                        scratch, operator=operator, id_=i, src_geoms=src_geoms,
                        src_fids=src_fids, src_grps=[], fields=[ORIG_FID])
                    if not len(op_geoms):
                        continue
                    yield self._find_nearest(
                        operator.name, exclusive=exclusive, src_geoms=src_geoms,
                        src_fids=src_fids, op_geoms=op_geoms, op_fids=op_fids)
    # End find_nearest method

    def _prefix_name(self, from_name: str) -> str:
        """
        Prefix Name
        """
        _, short_from_name = from_name.split(DOT)
        return short_from_name
    # End _prefix_name method

    def _build_from(self, from_name: str, from_key_name: str) -> tuple[str, str]:
        """
        Build FROM expression
        """
        orig_fid, near_fid, near_dist, *fields = self._intermediate_fields
        fields = orig_fid, near_fid, *fields
        field_names = COMMA_SPACE.join(f.name for f in fields)
        name = near_dist.name
        prefix_name = self._prefix_name(from_name)
        from_name = f"""(
            SELECT MIN({name}) AS {name}{COMMA_SPACE}{field_names}
            FROM {from_name}
            GROUP BY {orig_fid.name}) AS {prefix_name}
        """
        return from_name, f'{prefix_name}{DOT}{from_key_name}'
    # End _build_from method

    def _make_query(self, operator: FeatureClass, scratch: MemoryGeoPackage,
                    id_: int) -> QueryFeatureIntermediate:
        """
        Make Query, this is here vs in mixin module to avoid circular imports
        """
        return QueryFeatureIntermediate(
            operator, target=FeatureClass(scratch, name=f'fc_{id_}'))
    # End _make_query method
# End QueryNear class


class AbstractQueryGenerate(NearMixin, BaseQuerySelect):
    """
    Abstract Base Class for Query Generate Near Table and
    Query Generate Origin Destination Links
    """
    def __init__(self, source: FeatureClass, operator: FEATURE_CLASSES,
                 target: 'Table', closest_count: int | None,
                 search_radius: UNIT | None, search_option: SearchRadiusOption,
                 length_unit: LengthUnit, where_clause: str) -> None:
        """
        Initialize the AbstractQueryGenerate class
        """
        super().__init__(source, target=target, where_clause=where_clause)
        self._operator: FEATURE_CLASSES = operator
        self._count: int | None = closest_count
        self._radius: UNIT | None = search_radius
        self._option: SearchRadiusOption = search_option
        self._unit: LengthUnit = length_unit
    # End init built-in

    def _get_finder(self) -> Callable:
        """
        Get Finder
        """
        if not self._count:
            return self._find_all
        elif self._count == 1:
            return self._find_nearest
        return self._find_n_nearest
    # End _get_finder method

    def _find_n_nearest(self, name: str, src_geoms: 'ndarray',
                        src_fids: 'ndarray', op_geoms: 'ndarray',
                        op_fids: 'ndarray', **kwargs) -> list[tuple]:
        """
        Find Closest N Features
        """
        indexes = self._get_query_indexes(src_geoms, op_geoms)
        if not len(indexes):
            return []
        else:
            # noinspection bad-argument-type
            (src_indexes, op_indexes,
             lines, distances) = self._get_indexes_and_lines(
                indexes, src_geoms, op_geoms)
            if not len(src_indexes):
                return []
            # noinspection bad-argument-type
            src_indexes, ordered_indexes = get_smallest_indexes(
                src_indexes, values=distances, n=self._count)
            distances = distances[ordered_indexes]
            op_indexes = op_indexes[ordered_indexes]
            lines = lines[ordered_indexes]
            return self._build_records(
                src_fids=src_fids[src_indexes], op_fids=op_fids[op_indexes],
                distances=distances, lines=lines, name=name, **kwargs)
    # End _find_n_nearest method

    def _find_all(self, name: str, src_geoms: 'ndarray', src_fids: 'ndarray',
                  op_geoms: 'ndarray', op_fids: 'ndarray',
                  **kwargs) -> list[tuple]:
        """
        Find All Features
        """
        indexes = self._get_query_indexes(src_geoms, op_geoms)
        if not len(indexes):
            return []
        else:
            # noinspection bad-argument-type
            (src_indexes, op_indexes,
             lines, distances) = self._get_indexes_and_lines(
                indexes, src_geoms, op_geoms)
            if not len(src_indexes):
                return []
            return self._build_records(
                src_fids=src_fids[src_indexes], op_fids=op_fids[op_indexes],
                distances=distances, lines=lines, name=name, **kwargs)
    # End _find_all method

    def _get_query_indexes(self, src_geoms: 'ndarray', op_geoms: 'ndarray') \
            -> tuple['ndarray', 'ndarray']:
        """
        Get query indexes
        """
        tree = STRtree(op_geoms)
        # noinspection bad-return
        return tree.query(
            src_geoms, predicate='dwithin',
            distance=self._distance_radius or sys.maxsize)
    # End _get_query_indexes method

    def _get_indexes_and_lines(self, indexes: tuple['ndarray', 'ndarray'],
                               src_geoms: 'ndarray', op_geoms: 'ndarray') \
            -> tuple['ndarray', 'ndarray', 'ndarray', 'ndarray']:
        """
        Get Source and Operator Indexes, get lines and distances
        """
        src_indexes, op_indexes = indexes
        lines = shortest_line(src_geoms[src_indexes], op_geoms[op_indexes])
        distances = length(lines)
        mask = self._make_keepers_mask(distances)
        return src_indexes[mask], op_indexes[mask], lines[mask], distances[mask]
    # End _get_indexes_and_lines method

    @abstractmethod
    def _make_keepers_mask(self, distances: 'ndarray') -> 'ndarray':
        """
        Make Mask that indicates which values to keep
        """
        pass
    # End _make_keepers_mask method

    def find_nearest(self) -> Generator[list[tuple], None, None]:
        """
        Find Nearest, data record is:

        Orig FID, Near FID, Near Distance, Near Feature Class Name, Near Rank,
        From X, From Y, Near X, Near Y, and Near Angle
        """
        src_geoms, src_fids, src_grps = self._get_source_data()
        if not len(src_geoms):
            return
        src_keys = set(src_grps)
        src_grps = asarray(src_grps)
        finder = self._get_finder()
        kwargs = self._get_record_kwargs()
        fields = self._get_operator_fields()
        with MemoryGeoPackage.create() as scratch:
            intermediate, sql_insert = self._configure_intermediate(scratch)
            # noinspection bad-context-manager
            with (Swap(Setting.OUTPUT_COORDINATE_SYSTEM, self._distance_crs),
                  intermediate.geopackage.connection as cin):
                for i, operator in enumerate(self._operator):
                    (exclusive, op_geoms, op_fids,
                     op_grps) = self._get_operator_data(
                        scratch, operator=operator, id_=i, src_geoms=src_geoms,
                        src_fids=src_fids, src_grps=src_grps, fields=fields)
                    if not len(op_geoms):
                        continue
                    op_grps = asarray(op_grps)
                    for key in src_keys:
                        ops_mask = op_grps == key
                        if not ops_mask.any():
                            continue
                        src_mask = src_grps == key
                        if self._group_field:
                            kwargs[GROUP_VALUE] = key
                        records = finder(
                            operator.name, src_geoms=src_geoms[src_mask],
                            src_fids=src_fids[src_mask],
                            op_geoms=op_geoms[ops_mask],
                            op_fids=op_fids[ops_mask],
                            exclusive=exclusive, **kwargs)
                        if not records:
                            continue
                        cin.executemany(sql_insert, records)
                cursor = cin.execute(self._make_rank_query(intermediate))
                while records := cursor.fetchmany(FETCH_SIZE):
                    yield records
    # End find_nearest method

    def _get_operator_fields(self) -> FIELDS:
        """
        Get Operator Fields
        """
        return [ORIG_FID]
    # End _get_operator_fields method

    def _make_rank_query(self, element: ELEMENT) -> str:
        """
        Make Rank Query
        """
        if not self._count:
            condition = ' > 0'
        else:
            condition = f'<= {self._count}'
        if isinstance(element, FeatureClass):
            geom = element.geometry_column_name
        else:
            geom = None
        if self._group_field is not None:
            group_name = self._group_field.escaped_name
        else:
            group_name = None
        # noinspection bad-argument-type
        if names := COMMA_SPACE.join([n for n in (geom, group_name) if n]):
            names = f'{names}{COMMA_SPACE}'
        return f"""
               WITH RNK AS (
                   SELECT {names}ORIG_FID, NEAR_FID, NEAR_DIST, NEAR_FC, 
                          ROW_NUMBER() OVER (
                            PARTITION BY ORIG_FID 
                            ORDER BY NEAR_DIST ASC) AS NEAR_RANK, 
                          FROM_X, FROM_Y, NEAR_X, NEAR_Y, NEAR_ANGLE                  
                    FROM {element.escaped_name})
               SELECT *
               FROM RNK
               WHERE NEAR_RANK {condition}
               """
    # End _make_rank_query method

    def _make_intermediate_name(self) -> str:
        """
        Make Intermediate Name
        """
        now = datetime.now().strftime(TIMESTAMP)
        return escape_name(f'tmp_{self._short_name}_{now}')
    # End _make_intermediate_name method

    @cached_property
    def _group_field(self) -> OPT_FIELD:
        """
        Group Field
        """
        return None
    # End _group_field property

    @abstractmethod
    def _get_record_kwargs(self) -> dict:
        """
        Get Record Builder Keyword Arguments
        """
        pass
    # End _get_record_kwargs method

    @abstractmethod
    def _make_query(self, operator: FeatureClass, scratch: MemoryGeoPackage,
                    id_: int) -> QueryFeatureIntermediate:
        """
        Make Query, this is here vs in mixin module to avoid circular imports
        """
        pass
    # End _make_query method

    @abstractmethod
    def _configure_intermediate(self, scratch: MemoryGeoPackage) \
            -> tuple[ELEMENT, str]:
        """
        Intermediate Table and Insert Statement
        """
        pass
    # End _configure_intermediate method

    @property
    @abstractmethod
    def _short_name(self) -> str:
        """
        Short Name
        """
        pass
    # End _short_name property
# End AbstractQueryGenerate class


class QueryGenerateNearTable(AbstractQueryGenerate):
    """
    Query Generate Near Table
    """
    def _make_keepers_mask(self, distances: 'ndarray') -> 'ndarray':
        """
        Make Mask that indicates which values to keep -- here we want to retain
        all regardless of distance so we make an array of True
        """
        return ones_like(distances, dtype=bool)
    # End _make_keepers_mask method

    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        return self._intermediate_fields
    # End _get_unique_fields method

    def _get_record_kwargs(self) -> dict:
        """
        Get Record Builder Keyword Arguments
        """
        return {}
    # End _get_record_kwargs method

    @property
    def _short_name(self) -> str:
        """
        Short Name
        """
        return 'gen_near_tab'
    # End _short_name property

    def _make_query(self, operator: FeatureClass, scratch: MemoryGeoPackage,
                    id_: int) -> QueryFeatureIntermediate:
        """
        Make Query, this is here vs in mixin module to avoid circular imports
        """
        return QueryFeatureIntermediate(
            operator, target=FeatureClass(scratch, name=f'fc_{id_}'))
    # End _make_query method

    def _configure_intermediate(self, scratch: MemoryGeoPackage) \
            -> tuple['Table', str]:
        """
        Intermediate Table and Insert Statement
        """
        name = self._make_intermediate_name()
        table = scratch.create_table(
            name, fields=self._get_unique_fields(), overwrite=True)
        field_count, insert_field_names, _ = self._field_names_and_count(table)
        return table, self._make_insert(
            table.escaped_name, field_names=insert_field_names,
            field_count=field_count)
    # End _configure_intermediate method

    # noinspection method-overriding
    @property
    def target(self) -> 'Table':
        """
        Target
        """
        return self.target_empty
    # End target property

    # noinspection method-overriding
    @cached_property
    def target_empty(self) -> 'Table':
        """
        Target Empty
        """
        return self._target.geopackage.create_table(
            self._target.name, fields=self._intermediate_fields,
            description='Results from Generate Near Table',
            overwrite=ANALYSIS_SETTINGS.overwrite)
    # End target_empty property
# End QueryGenerateNearTable class


class QueryGenerateOriginDestinationLinks(AbstractQueryGenerate):
    """
    Query Generate Origin Destination Links
    """
    def __init__(self, source: FeatureClass, operator: FeatureClass,
                 target: FeatureClass, source_field: OPT_FIELD,
                 operator_field: OPT_FIELD, closest_count: int | None,
                 search_radius: UNIT | None, search_option: SearchRadiusOption,
                 length_unit: LengthUnit, where_clause: str) -> None:
        """
        Initialize the QueryGenerateOriginDestinationLinks class
        """
        super().__init__(
            source, operator=[operator], target=target,
            closest_count=closest_count, search_radius=search_radius,
            search_option=search_option, length_unit=length_unit,
            where_clause=where_clause)
        self._source_field: OPT_FIELD = source_field
        self._operator_field: OPT_FIELD = operator_field
    # End init built-in

    def _make_keepers_mask(self, distances: 'ndarray') -> 'ndarray':
        """
        Make Mask that indicates which values to keep -- here we want to exclude
        anything that intersects, that is, has a distance of 0.
        """
        return distances > 0
    # End _make_keepers_mask method

    def _get_operator_fields(self) -> FIELDS:
        """
        Get Operator Fields
        """
        fields = ORIG_FID, self._operator_field
        return [f for f in fields if f is not None]
    # End _get_operator_fields method

    def _get_record_kwargs(self) -> dict:
        """
        Get Record Builder Keyword Arguments
        """
        return {INCLUDE_LINE: True}
    # End _get_record_kwargs method

    @property
    def _short_name(self) -> str:
        """
        Short Name
        """
        return 'gen_ori_dest_link'
    # End _short_name property

    def _get_target_shape_type(self) -> ShapeType:
        """
        Get Target Shape Type
        """
        return ShapeType.linestring
    # End _get_target_shape_type method

    @cached_property
    def _group_field(self) -> OPT_FIELD:
        """
        Group Field
        """
        if self._source_field is None or self._operator_field is None:
            return None
        field = clone_field(self._source_field, name=GROUP_VALUE.upper())
        field.alias = 'Group Value'
        field.comment = EMPTY
        return field
    # End _group_field property

    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        if field := self._group_field:
            return field, *self._intermediate_fields
        return self._intermediate_fields
    # End _get_unique_fields method

    @property
    def select_only_fid(self) -> str:
        """
        Selection Query
        """
        if not self._group_field:
            return super().select_only_fid
        # noinspection bad-argument-type
        return self._build_select([
            self.source.primary_key_field, self._source_field])
    # End select_only_fid property

    def _make_query(self, operator: FeatureClass, scratch: MemoryGeoPackage,
                    id_: int) -> QueryFeatureIntermediate:
        """
        Make Query, this is here vs in mixin module to avoid circular imports
        """
        if self._group_field:
            op_fld = self._operator_field
        else:
            op_fld = None
        return QueryFeatureIntermediate(
            operator, target=FeatureClass(scratch, name=f'fc_{id_}'),
            group=op_fld)
    # End _make_query method

    @property
    def _has_zm(self) -> HasZM:
        """
        Has ZM, only output 2D lines
        """
        return HasZM(has_z=False, has_m=False)
    # End _has_zm property

    def _configure_intermediate(self, scratch: MemoryGeoPackage) \
            -> tuple[FeatureClass, str]:
        """
        Intermediate Feature Class and Insert Statement
        """
        name = self._make_intermediate_name()
        fc = scratch.create_feature_class(
            name, fields=self._get_unique_fields(),
            shape_type=self._get_target_shape_type(),
            srs=self.source.spatial_reference_system, overwrite=True)
        field_count, insert_field_names, _ = self._field_names_and_count(fc)
        return fc, self._make_insert(
            fc.escaped_name, field_names=insert_field_names,
            field_count=field_count)
    # End _configure_intermediate method
# End QueryGenerateOriginDestinationLinks class


if __name__ == '__main__':  # pragma: no cover
    pass
