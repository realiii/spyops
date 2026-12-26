# -*- coding: utf-8 -*-
"""
Type Hints
"""


from typing import TYPE_CHECKING


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass, Field, GeoPackage, MemoryGeoPackage, Table
    from fudgeo.geometry.base import AbstractGeometry
    from fudgeo.geometry import (
        LineString, LineStringM, LineStringZ, LineStringZM,
        MultiLineString, MultiLineStringM, MultiLineStringZ, MultiLineStringZM,
        MultiPolygon, MultiPolygonM, MultiPolygonZ, MultiPolygonZM,
        Point, PointM, PointZM, PointZ,
        Polygon, PolygonM, PolygonZ, PolygonZM)
    from numpy import ndarray
    from shapely.geometry import (
        LineString as ShapelyLineString, MultiLineString, MultiPoint,
        MultiPolygon, Point as ShapelyPoint, Polygon)
    from shapely.geometry.base import BaseGeometry, BaseMultipartGeometry
    from spyops.shared.sort import AbstractSortField
    from spyops.shared.stats import AbstractStatisticField
    from spyops.unit.area import ArealUnit
    from spyops.unit.linear import DecimalDegrees, LinearUnit


type NUMBER = float | int
type ANY_UNIT = LinearUnit | DecimalDegrees | ArealUnit
type LINEAR_UNIT_INPUT = LinearUnit | str | NUMBER
type UNIT = LinearUnit | DecimalDegrees
type PLACEMENT = UNIT | Field | NUMBER
type DISTANCE = PLACEMENT | str
type UNIT_INPUT = UNIT | str | NUMBER
type AREAL_UNIT_INPUT = ArealUnit | str | NUMBER
type RADIUS = UNIT_INPUT
type UNIT_TOLERANCE = UNIT_INPUT
type TRANSECT_LENGTH = UNIT_INPUT
type RECT_LENGTH = UNIT_INPUT
type RECT_WIDTH = UNIT_INPUT
type VALUES = list[NUMBER] | tuple[NUMBER, ...] | ndarray

type UPDATES_SHAPELY = list[tuple[int, BaseGeometry | BaseMultipartGeometry | None]]
type UPDATES_FUDGEO = list[tuple[int, AbstractGeometry]]

type NAMES = list[str] | tuple[str, ...]
type RECLASS_TABLE = (list[tuple[NUMBER, NUMBER]] | tuple[tuple[NUMBER, NUMBER], ...])
type OPT_NUMBER = NUMBER | None

type XY_TOL = OPT_NUMBER
type Z_TOL = OPT_NUMBER
type M_TOL = OPT_NUMBER
type GRID_SIZE = OPT_NUMBER

type ELEMENT = Table | FeatureClass
type ELEMENTS = list[ELEMENT] | tuple[ELEMENT, ...]
type FEATURE_CLASSES = list[FeatureClass] | tuple[FeatureClass, ...]
type EXTENT = tuple[NUMBER, NUMBER, NUMBER, NUMBER]
type OPT_FIELD = Field | None
type OPT_FIELD_STR = OPT_FIELD | str
type FIELD_NAMES = NAMES
type FIELDS = list[Field] | tuple[Field, ...]
type FLEX_FIELDS = FIELDS | FIELD_NAMES | Field | str
type STATS_FIELDS = list[AbstractStatisticField] | tuple[AbstractStatisticField, ...]
type SORT_FIELDS = list[AbstractSortField] | tuple[AbstractSortField, ...]
type GPKG = GeoPackage | MemoryGeoPackage


type POLYGONS = list[Polygon] | list[MultiPolygon]
type LINES = list[ShapelyLineString] | list[MultiLineString]
type POINTS = list[ShapelyPoint] | list[MultiPoint]


type FEATURES = list[tuple[AbstractGeometry, int]]
type LINE = LineString | LineStringZ | LineStringM | LineStringZM
type LINE_TYPE = type[LineString] | type[LineStringZ] | type[LineStringM] | type[LineStringZM]
type MULTILINE = MultiLineString | MultiLineStringZ | MultiLineStringM | MultiLineStringZM
type MULTILINE_TYPE = type[MultiLineString] | type[MultiLineStringZ] | type[MultiLineStringM] | type[MultiLineStringZM]
type POINT = Point | PointZ | PointM | PointZM
type POINT_TYPE = type[Point] | type[PointZ] | type[PointM] | type[PointZM]
type POLY = Polygon | PolygonZ | PolygonM | PolygonZM
type POLY_TYPE = type[Polygon] | type[PolygonZ] | type[PolygonM] | type[PolygonZM]
type MULTIPOLY = MultiPolygon | MultiPolygonZ | MultiPolygonM | MultiPolygonZM
type MULTIPOLY_TYPE = type[MultiPolygon] | type[MultiPolygonZ] | type[MultiPolygonM] | type[MultiPolygonZM]


if __name__ == '__main__':  # pragma: no cover
    pass
