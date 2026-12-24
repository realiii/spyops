# -*- coding: utf-8 -*-
"""
Queries for Sampling
"""


from abc import ABCMeta, abstractmethod
from functools import cache, cached_property
from typing import Any, Callable, Generator, NamedTuple, TYPE_CHECKING, Union
from warnings import warn

from fudgeo.enumeration import ShapeType
from numpy import arange, array, cumsum, isfinite, isnan
from shapely.measurement import length as length_

from spyops.crs.util import crs_from_srs
from spyops.geometry.convert import GEOMETRY_AS_MULTILINE
from spyops.geometry.distance import (
    get_equidistant_details, interpolate_locations, interpolate_rectangles,
    interpolate_transects, make_lines, make_points, make_rectangles)
from spyops.geometry.format import to_shapely
from spyops.geometry.util import get_coords_and_slices, get_geoms
from spyops.query.base import AbstractFeatureClassQuery, AbstractSourceQuery
from spyops.query.mixin import IntermediateTableContextMixin, UnitTypeMixin
from spyops.shared.constant import EMPTY, SEMI, SKIP_FILE_PREFIXES
from spyops.shared.enumeration import DistanceTypeOption, SubsetSizeOption
from spyops.shared.exception import DistanceCalculationWarning, UnitParseWarning
from spyops.shared.field import (
    ALONG, BEGIN_ALONG, END_ALONG, NEXT_NUM, ORIENTATION, ORIG_FID, PREV_NUM,
    SEQ_NUM, get_geometry_column_name, make_field_names)
from spyops.shared.hint import FIELDS, PLACEMENT, UNIT
from spyops.shared.sql import IN, NOT_IN
from spyops.shared.util import nada, safe_float
from spyops.unit.shared import LINEAR_UNIT_CLASS_MAP
from spyops.unit.util import get_unit_name, unit_factory


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass
    from numpy import ndarray
    from pyproj import CRS
    from shapely import LineString, Point, Polygon
    from shapely.geometry.base import BaseGeometry, GeometrySequence


class PlacementConfig(NamedTuple):
    """
    Placement Config
    """
    distance: PLACEMENT
    distance_type: DistanceTypeOption
    include_ends: bool
# End PlacementConfig class


class PlacementDetails(NamedTuple):
    """
    Placement Details
    """
    fid: int
    lines: list
    lengths: 'ndarray'
    distances: 'ndarray'
    coordinates: 'ndarray'
    ids: tuple[int, ...]
# End PlacementDetails class


class AbstractQueryGenerateAlongLines(AbstractSourceQuery, UnitTypeMixin):
    """
    Abstract Query Generate Along Lines
    """
    def __init__(self, source: 'FeatureClass', target: 'FeatureClass',
                 placement: PLACEMENT, include_ends: bool,
                 where_clause: str, distance_type: DistanceTypeOption) -> None:
        """
        Initialize the AbstractQueryGenerateAlongLines class
        """
        super().__init__(source, target=target, where_clause=where_clause)
        self._config: PlacementConfig = PlacementConfig(
            distance=placement, distance_type=distance_type,
            include_ends=include_ends)
        self._counter: int = 0
    # End init built-in

    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        return ORIG_FID, SEQ_NUM, ALONG
    # End _get_unique_fields method

    def _get_select_fields(self, element: 'FeatureClass') -> FIELDS:
        """
        Get Select Fields
        """
        primary = element.primary_key_field
        # noinspection bad-return
        return [primary, primary]
    # End _get_select_fields method

    @cache
    def _field_names_and_count(self, element: 'FeatureClass') -> tuple[int, str, str]:
        """
        Field Names for Select and Insert + Derive Field Count
        """
        select_names = make_field_names(self._get_select_fields(element))
        select_names = self._concatenate(
            self._get_geom_col_and_type(element), select_names)
        fields = self._get_unique_fields()
        insert_names = self._concatenate(
            get_geometry_column_name(element), make_field_names(fields))
        return len(fields) + 1, insert_names, select_names
    # End _field_names_and_count method

    @property
    def insert(self) -> str:
        """
        Insert Query
        """
        elm = self.target
        # noinspection argument-list
        field_count, insert_field_names, _ = self._field_names_and_count(elm)
        return self._make_insert(
            elm.escaped_name, field_names=insert_field_names,
            field_count=field_count)
    # End insert property

    @cached_property
    def distance_type(self) -> DistanceTypeOption:
        """
        Distance Type
        """
        dist_type = self._crs_distance_type_check()
        if dist_type == DistanceTypeOption.GEODESIC:
            return dist_type
        return self._unit_distance_type_check(dist_type)
    # End distance_type property

    def _crs_distance_type_check(self) -> DistanceTypeOption:
        """
        Distance Type Check based on CRS
        """
        if not self.target_crs.is_projected:
            return DistanceTypeOption.GEODESIC
        return self._config.distance_type
    # End _crs_distance_type_check method

    def _unit_distance_type_check(self, dist_type: DistanceTypeOption) \
            -> DistanceTypeOption:
        """
        Distance Type Check based on Unit Types
        """
        _, has_angular = self._unit_types
        if has_angular:
            return DistanceTypeOption.GEODESIC
        return dist_type
    # End _unit_distance_type_check method

    def _get_target_shape_type(self) -> ShapeType:
        """
        Get Target Shape Type
        """
        return ShapeType.point
    # End _get_target_shape_type method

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

    def generate_features(self, features: list[tuple]) -> list[tuple]:
        """
        Generate Points
        """
        features, geometries = to_shapely(
            features, transformer=self.source_transformer, filter_empty=True)
        if not features:
            return []
        getter = GEOMETRY_AS_MULTILINE[self.source.shape_type]
        kwargs = dict(features=features, geoms=geometries,
                      crs=self.target_crs, getter=getter)
        if self.distance_type == DistanceTypeOption.PLANAR:
            return self._along_planar(**kwargs)
        return self._along_geodesic(**kwargs)
    # End generate_features method

    @property
    def target_crs(self) -> 'CRS':
        """
        Target CRS
        """
        # noinspection bad-argument-type
        return crs_from_srs(self.spatial_reference_system)
    # End target_crs property

    @abstractmethod
    def _get_values(self, geoms: Union[list, 'GeometrySequence'],
                    total_length: float, crs: 'CRS',
                    distance: Any) -> 'ndarray':  # pragma: no cover
        """
        Get Values
        """
        pass
    # End _get_values method

    @abstractmethod
    def _along_planar(self, features: list[tuple], geoms: 'ndarray', crs: 'CRS',
                      getter: Callable) -> list[tuple['BaseGeometry', tuple]]:
        """
        Place Geometries Planar
        """
        pass
    # End _along_planar method

    def _along_geodesic(self, features: list[tuple], geoms: 'ndarray',
                        crs: 'CRS', getter: Callable) \
            -> list[tuple['BaseGeometry', tuple]]:
        """
        Place Geometries Geodesic
        """
        records = []
        details = get_equidistant_details(
            geoms, crs=crs, target_shape_type=self._get_target_shape_type(),
            has_z=self.source.has_z, has_m=self.source.has_m)
        for indexes, prj, to_eqd, from_eqd in details:
            feats = [features[i] for i in indexes]
            geometries = geoms[indexes]
            if None in (to_eqd, from_eqd):
                records.extend(self._along_planar(
                    feats, geoms=geometries, crs=crs, getter=getter))
                continue
            else:
                geometries = [getter(geom) for geom in geometries]
                results = self._along_planar(
                    feats, geoms=to_eqd(geometries), crs=prj, getter=nada)
                if not results:  # pragma: no cover
                    continue
                geometries, attributes = zip(*results)
                records.extend([(g, attrs) for g, attrs in
                                zip(from_eqd(geometries), attributes)])
        return records
    # End _along_geodesic method

    def _build_range(self, geoms: Union[list, 'GeometrySequence'],
                     total_length: float, crs: 'CRS',
                     unit: UNIT | None) -> 'ndarray':
        """
        Build Range of Distances from unit
        """
        if unit is None:
            self._counter += 1
            return array([], dtype=float)
        distance = self._to_distance(geoms, crs=crs, unit=unit)
        if (distance is None or isnan(distance) or
                distance <= 0 or distance >= total_length):
            self._counter += 1
            return array([], dtype=float)
        return arange(distance, total_length, distance)
    # End _build_range method

    def _to_distance(self, geoms: Union[list, 'GeometrySequence'],
                     crs: 'CRS', unit: UNIT) -> float:
        """
        Convert unit to distance
        """
        # noinspection bad-return,bad-argument-type
        return self._convert_unit(
            self.distance_type == DistanceTypeOption.GEODESIC, crs=crs,
            geoms=geoms, unit=unit, broadcast=False)
    # End _to_distance method

    @cached_property
    def _source_unit_cls(self) -> type[UNIT]:
        """
        Source Unit Class
        """
        # noinspection bad-index
        return LINEAR_UNIT_CLASS_MAP[get_unit_name(self.source_crs)]
    # End _source_unit_cls method

    def _build_multi_values(self, geoms: Union[list, 'GeometrySequence'],
                            total_length: float, crs: 'CRS',
                            distance: str) -> 'ndarray':
        """
        Build Multi Values
        """
        units = self._get_units_from_distances(distance)
        count = len(units)
        if not (units := [unit for unit in units if unit is not None]):
            self._counter += count
            return array([], dtype=float)
        distances = [self._to_distance(geoms, crs=crs, unit=unit)
                     for unit in units]
        bads = [isnan(d) or d <= 0 or d >= total_length for d in distances]
        if all(bads):
            self._counter += sum(bads)
            return array([], dtype=float)
        if any(bads):
            self._counter += sum(bads)
        distances = [d for d, bad in zip(distances, bads) if not bad]
        return array(distances, dtype=float)
    # End _build_multi_values method

    def _get_units_from_distances(self, distance: str) -> list[UNIT | None]:
        """
        Get Units from Distances
        """
        units = []
        for dist in distance.split(SEMI):
            if unit := unit_factory(dist):
                units.append(unit)
                continue
            if dist := safe_float(dist):
                unit = self._source_unit_cls(dist)
            else:
                unit = None
            units.append(unit)
        return units
    # End _get_units_from_distances method
    
    def _accumulate_lengths(self, lines: list['LineString'], crs: 'CRS') \
            -> tuple[list['LineString'], 'ndarray'] | None:
        """
        Accumulate Lengths
        """
        lengths = self._get_line_lengths(lines, crs=crs)
        mask = isfinite(lengths) & (lengths > 0)
        if not mask.any():  # pragma: no cover
            return None
        lengths = cumsum(lengths[mask])
        lines = [line for line, truth in zip(lines, mask) if truth]
        return lines, lengths
    # End _accumulate_lengths method

    def _get_line_lengths(self, lines: list['LineString'],
                          crs: 'CRS') -> 'ndarray':
        """
        Get Line Lengths
        """
        return length_(lines)
    # End _get_line_lengths method

    def _get_placement_details(self, features: list[tuple], geoms: 'ndarray',
                               crs: 'CRS', getter: Callable) \
            -> Generator[PlacementDetails, None, None]:
        """
        Get Placement Details
        """
        for (_, fid, distance), geom in zip(features, geoms):
            lines = get_geoms(getter(geom))
            # noinspection bad-argument-type
            if not (result := self._accumulate_lengths(lines, crs=crs)):
                continue
            lines, lengths = result
            distances = self._get_values(
                lines, total_length=lengths[-1], crs=crs, distance=distance)
            coordinates, ids = get_coords_and_slices(
                lines, include_z=True, include_m=True)
            yield PlacementDetails(
                fid=fid, lines=lines, lengths=lengths, distances=distances,
                coordinates=coordinates, ids=ids)
    # End _get_placement_details method
# End AbstractQueryGenerateAlongLines class


class AbstractQueryGeneratePointsAlongLines(AbstractQueryGenerateAlongLines,
                                            metaclass=ABCMeta):
    """
    Abstract Query Generate Points Along Lines
    """
    @property
    def _is_2d(self) -> bool:
        """
        Is 2D
        """
        return True
    # End _is_2d property

    def _along_planar(self, features: list[tuple], geoms: 'ndarray', crs: 'CRS',
                      getter: Callable) -> list[tuple['Point', tuple]]:
        """
        Place Points Planar
        """
        records = []
        for details in self._get_placement_details(
                features, geoms=geoms, crs=crs, getter=getter):
            results = interpolate_locations(
                details.distances, lengths=details.lengths,
                coordinates=details.coordinates, ids=details.ids,
                fid=details.fid, include_ends=self._config.include_ends,
                is_2d=self._is_2d)
            records.extend(results)
        geoms = make_points(
            records, has_z=self.source.has_z, has_m=self.source.has_m)
        return [(pt, attrs) for pt, (_, *attrs) in zip(geoms, records)]
    # End _along_planar method
# End AbstractQueryGeneratePointsAlongLines class


class AbstractQueryGenerateTransectsAlongLines(AbstractQueryGenerateAlongLines,
                                               metaclass=ABCMeta):
    """
    Abstract Query Generate Transects Along Lines
    """

    def __init__(self, source: 'FeatureClass', target: 'FeatureClass',
                 placement: PLACEMENT, length: UNIT, include_ends: bool,
                 where_clause: str, distance_type: DistanceTypeOption) -> None:
        """
        Initialize the AbstractQueryGenerateTransectsAlongLines class
        """
        super().__init__(
            source, target=target, placement=placement,
            include_ends=include_ends, distance_type=distance_type,
            where_clause=where_clause)
        self._length: UNIT = length
    # End init built-in

    def _get_target_shape_type(self) -> ShapeType:
        """
        Get Target Shape Type
        """
        return ShapeType.linestring
    # End _get_target_shape_type method

    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        return *super()._get_unique_fields(), ORIENTATION
    # End _get_unique_fields method

    def _along_planar(self, features: list[tuple], geoms: 'ndarray', crs: 'CRS',
                      getter: Callable) -> list[tuple['LineString', tuple]]:
        """
        Place Points Planar
        """
        records = []
        for details in self._get_placement_details(
                features, geoms=geoms, crs=crs, getter=getter):
            length = self._to_distance(
                details.lines, crs=crs, unit=self._length)
            results = interpolate_transects(
                details.distances, lengths=details.lengths, length=length,
                coordinates=details.coordinates, ids=details.ids,
                fid=details.fid, include_ends=self._config.include_ends)
            records.extend(results)
        geoms = make_lines(
            records, has_z=self.source.has_z, has_m=self.source.has_m)
        return [(line, attrs) for line, (_, _, *attrs) in zip(geoms, records)]
    # End _along_planar method
# End AbstractQueryGenerateTransectsAlongLines class


class AbstractQueryGenerateRectanglesAlongLines(
        AbstractQueryGenerateTransectsAlongLines, metaclass=ABCMeta):
    """
    Abstract Query Generate Rectangles Along Lines
    """
    def __init__(self, source: 'FeatureClass', target: 'FeatureClass',
                 placement: PLACEMENT, length: UNIT, width: UNIT,
                 include_ends: bool, where_clause: str,
                 distance_type: DistanceTypeOption) -> None:
        """
        Initialize the AbstractQueryGenerateTransectsAlongLines class
        """
        super().__init__(
            source, target=target, placement=placement,
            include_ends=include_ends, distance_type=distance_type,
            where_clause=where_clause, length=length)
        self._width: UNIT = width
    # End init built-in

    def _get_target_shape_type(self) -> ShapeType:
        """
        Get Target Shape Type
        """
        return ShapeType.polygon
    # End _get_target_shape_type method

    def _get_unique_fields(self) -> FIELDS:
        """
        Get Unique Fields
        """
        return (ORIG_FID, SEQ_NUM, BEGIN_ALONG, END_ALONG, ORIENTATION,
                PREV_NUM, NEXT_NUM)
    # End _get_unique_fields method

    # noinspection method-overriding
    def _along_planar(self, features: list[tuple], geoms: 'ndarray', crs: 'CRS',
                      getter: Callable) -> list[tuple['Polygon', tuple]]:
        """
        Place Points Planar
        """
        records = []
        for details in self._get_placement_details(
                features, geoms=geoms, crs=crs, getter=getter):
            length = self._to_distance(
                details.lines, crs=crs, unit=self._length)
            width = self._to_distance(
                details.lines, crs=crs, unit=self._width)
            results = interpolate_rectangles(
                details.distances, lengths=details.lengths,
                length=length, width=width,
                coordinates=details.coordinates, ids=details.ids,
                fid=details.fid, include_ends=self._config.include_ends)
            records.extend(results)
        geoms = make_rectangles(
            records, has_z=self.source.has_z, has_m=self.source.has_m)
        return [(poly, attrs)
                for poly, (_, _, _, _, *attrs) in zip(geoms, records)]
    # End _along_planar method
# End AbstractQueryGenerateRectanglesAlongLines class


class AlongLinesPercentageMixin:
    """
    Along Lines Percentage Mixin
    """
    @cached_property
    def distance_type(self) -> DistanceTypeOption:
        """
        Distance Type
        """
        # noinspection unresolved-references
        return self._crs_distance_type_check()
    # End distance_type property

    def _get_values(self, geoms: Union[list, 'GeometrySequence'],
                    total_length: float, crs: 'CRS',
                    distance: Any) -> 'ndarray':
        """
        Get Values
        """
        # noinspection bad-assignment,unresolved-references
        percent: float = self._config.distance
        if percent is None or isnan(percent) or percent <= 0 or percent >= 100:
            # noinspection unresolved-references
            self._counter += 1
            return array([], dtype=float)
        return arange(percent, 100, percent) * total_length / 100
    # End _get_values method
# End AlongLinesPercentageMixin class


class AlongLinesDistanceMixin:
    """
    Along Lines Distance Mixin
    """
    def _get_values(self, geoms: Union[list, 'GeometrySequence'],
                    total_length: float, crs: 'CRS',
                    distance: Any) -> 'ndarray':
        """
        Get Values
        """
        # noinspection bad-argument-type,unresolved-references
        return self._build_range(
            geoms, total_length=total_length, crs=crs,
            unit=self._config.distance)
    # End _get_values method
# End AlongLinesDistanceMixin class


class AlongLinesFieldMixin:
    """
    Along Lines Field Mixin
    """
    def _get_select_fields(self, element: 'FeatureClass') -> FIELDS:
        """
        Get Select Fields
        """
        primary = element.primary_key_field
        # noinspection bad-return,unresolved-references
        return [primary, self._config.distance]
    # End _get_select_fields method

    def _get_values(self, geoms: Union[list, 'GeometrySequence'],
                    total_length: float, crs: 'CRS',
                    distance: Any) -> 'ndarray':
        """
        Get Values
        """
        if distance is None:
            # noinspection unresolved-references
            self._counter += 1
            return array([], dtype=float)
        # noinspection unresolved-references
        if self._is_numeric_field:
            # noinspection unresolved-references
            unit = self._source_unit_cls(distance)
            # noinspection unresolved-references
            return self._build_range(
                geoms, total_length=total_length, crs=crs, unit=unit)
        if SEMI not in distance:
            unit = unit_factory(distance)
            # noinspection unresolved-references
            return self._build_range(
                geoms, total_length=total_length, crs=crs, unit=unit)
        # noinspection unresolved-references
        return self._build_multi_values(geoms, total_length, crs, distance)
    # End _get_values method
# End AlongLinesFieldMixin class


class QueryGeneratePointsAlongLinesPercentage(
        AlongLinesPercentageMixin, AbstractQueryGeneratePointsAlongLines):
    """
    Query for Generate Points Along Lines using Percentage Placement
    """
# End QueryGeneratePointsAlongLinesPercentage class


class QueryGeneratePointsAlongLinesDistance(
        AlongLinesDistanceMixin, AbstractQueryGeneratePointsAlongLines):
    """
    Query for Generate Points Along Lines using Distance Placement
    """
# End QueryGeneratePointsAlongLinesDistance class


class QueryGeneratePointsAlongLinesField(
        AlongLinesFieldMixin, AbstractQueryGeneratePointsAlongLines):
    """
    Query for Generate Points Along Lines using Field Placement
    """
# End QueryGeneratePointsAlongLinesField class


class QueryGenerateTransectsAlongLinesPercentage(
        AlongLinesPercentageMixin, AbstractQueryGenerateTransectsAlongLines):
    """
    Query for Generate Transects Along Lines using Percentage Placement
    """
# End QueryGenerateTransectsAlongLinesPercentage class


class QueryGenerateTransectsAlongLinesDistance(
        AlongLinesDistanceMixin, AbstractQueryGenerateTransectsAlongLines):
    """
    Query for Generate Transects Along Lines using Distance Placement
    """
# End QueryGenerateTransectsAlongLinesDistance class


class QueryGenerateTransectsAlongLinesField(
        AlongLinesFieldMixin, AbstractQueryGenerateTransectsAlongLines):
    """
    Query for Generate Transects Along Lines using Field Placement
    """
# End QueryGenerateTransectsAlongLinesField class


class QueryGenerateRectanglesAlongLinesPercentage(
        AlongLinesPercentageMixin, AbstractQueryGenerateRectanglesAlongLines):
    """
    Query for Generate Rectangles Along Lines using Percentage Placement
    """
# End QueryGenerateRectanglesAlongLinesPercentage class


class QueryGenerateRectanglesAlongLinesDistance(
        AlongLinesDistanceMixin, AbstractQueryGenerateRectanglesAlongLines):
    """
    Query for Generate Rectangles Along Lines using Distance Placement
    """
# End QueryGenerateRectanglesAlongLinesDistance class


class QueryGenerateRectanglesAlongLinesField(
        AlongLinesFieldMixin, AbstractQueryGenerateRectanglesAlongLines):
    """
    Query for Generate Rectangles Along Lines using Field Placement
    """
# End QueryGenerateRectanglesAlongLinesField class


class QuerySubsetFeatures(IntermediateTableContextMixin,
                          AbstractFeatureClassQuery):
    """
    Query Subset Features
    """
    def __init__(self, source: 'FeatureClass', size: float,
                 size_option: SubsetSizeOption,
                 where_clause: str = '') -> None:
        """
        Initialize the QuerySubsetFeatures class
        """
        super().__init__(source, where_clause=where_clause)
        self._size: float = size
        self._size_option: SubsetSizeOption = size_option
    # End init built-in

    @property
    def _short_name(self) -> str:
        """
        Short Name
        """
        return 'subset_features'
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
        # noinspection bad-return
        return [self.source.primary_key_field]
    # End _intermediate_fields property

    @property
    def subset_count(self) -> int:
        """
        Subset Count
        """
        # noinspection bad-context-manager
        with self.source.geopackage.connection as cin:
            cursor = cin.execute(f"""
                SELECT COUNT(1) as CNT
                FROM {self.source.escaped_name}
                WHERE {self._get_where_clause()}
            """)
            count, = cursor.fetchone()
        size = abs(self._size)
        if self._size_option == SubsetSizeOption.ABSOLUTE:
            return min(int(size), count)
        return max(1, min(int(count * size / 100), count))
    # End subset_count property

    @property
    def select(self) -> str:
        """
        Select Random Primary Keys
        """
        # noinspection unresolved-references
        return f"""
            SELECT {self.source.primary_key_field.escaped_name}
            FROM {self.source.escaped_name}
            WHERE {self._get_where_clause()}
            ORDER BY RANDOM()
            LIMIT {self.subset_count}
        """
    # End select property

    @property
    def insert(self) -> str:
        """
        Populate the Intermediate Table with Random Primary Keys
        """
        # noinspection unresolved-references
        name = self.source.primary_key_field.escaped_name
        return f"""
            INSERT INTO {self._intermediate_table} ({name})
            {self.select}
        """
    # End insert property

    @property
    def training_where_clause(self) -> str:
        """
        Training Where Clause
        """
        return self._make_subset_where_clause(IN)
    # End training_where_clause property

    @property
    def testing_where_clause(self) -> str:
        """
        Testing Where Clause
        """
        return self._make_subset_where_clause(NOT_IN)
    # End testing_where_clause property

    def _make_subset_where_clause(self, operator: str) -> str:
        """
        Make Subset Where Clause
        """
        # noinspection unresolved-references
        name = self.source.primary_key_field.escaped_name
        table_name = self._intermediate_table
        subset_clause = f'{name} {operator} (SELECT {name} FROM {table_name})'
        if where_clause := (self._where_clause or EMPTY).strip():
            return f'({where_clause}) AND ({subset_clause})'
        return subset_clause
    # End _make_subset_where_clause method
# End QuerySubsetFeatures class


if __name__ == '__main__':  # pragma: no cover
    pass
