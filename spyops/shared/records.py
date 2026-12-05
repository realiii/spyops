# -*- coding: utf-8 -*-
"""
Records / Features Helper Functions
"""


from math import nan
from typing import Callable, Generator, Optional, TYPE_CHECKING, Type, Union

from fudgeo.constant import FETCH_SIZE
from fudgeo.context import ExecuteMany
from fudgeo.geometry import PointM, PointZM
from fudgeo.geometry.point import MultiPointM, MultiPointZM
from shapely import GeometryCollection
from shapely.coordinates import get_coordinates
from shapely.io import from_wkb

from spyops.geometry.util import get_geoms, get_geoms_iter, to_shapely
from spyops.geometry.wa.uwa import USE_WORKAROUNDS
from spyops.geometry.wa.sp import set_precision
from spyops.shared.constant import SRS_ID_WKB
from spyops.shared.keywords import GEOMS_ATTR, INCLUDE_M, INCLUDE_Z
from spyops.shared.hint import GRID_SIZE


if TYPE_CHECKING:  # pragma: no cover
    from sqlite3 import Cursor
    from fudgeo import FeatureClass, Table
    from fudgeo.geometry.base import AbstractGeometry
    from shapely import Polygon
    from shapely.geometry.base import BaseGeometry
    from spyops.geometry.config import GeometryConfig
    from spyops.query.base import AbstractSpatialQuery, BaseQuerySelect
    from spyops.shared.base import QueryConfig


def bulk_records(query: 'BaseQuerySelect') -> 'Table':
    """
    Bulk Load Records
    """
    insert_sql = query.insert
    # noinspection bad-context-manager
    with (query.source.geopackage.connection as cin,
          query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.select)
        while rows := cursor.fetchmany(FETCH_SIZE):
            executor(sql=insert_sql, data=rows)
    # noinspection bad-return
    return query.target
# End bulk_records function


def bulk_features(cursor: 'Cursor', config: 'GeometryConfig',
                  executor: 'ExecuteMany', transformer: Callable | None,
                  insert_sql: str) -> None:
    """
    Bulk Load Features
    """
    records = []
    while features := cursor.fetchmany(FETCH_SIZE):
        insert_many_features(
            config, executor=executor, transformer=transformer,
            insert_sql=insert_sql, features=features, records=records,
            filter_empty=True)
# End bulk_features function


def insert_many_features(config: 'GeometryConfig', executor: 'ExecuteMany',
                         transformer: Callable | None, insert_sql: str,
                         features: list[tuple], records: list[tuple],
                         extent: Optional['Polygon'] = None,
                         filter_empty: bool = False) -> None:
    """
    Insert Many Features
    """
    features, geometries = to_shapely(
        features, transformer=transformer, extent=extent,
        filter_empty=filter_empty)
    if not features:
        return
    results = [(g, attrs) for g, (_, *attrs) in zip(geometries, features)]
    extend_records(results, records=records, config=config)
    executor(sql=insert_sql, data=records)
    records.clear()
# End insert_many_features function


def extend_records(results: list[tuple], records: list[tuple],
                   config: 'GeometryConfig') -> None:
    """
    Extend Records
    """
    if not (refined := _refine_results(results, config)):
        return
    if not (caster := config.caster):
        srs_id = config.srs_id
        cls = config.geometry_cls
        refined = _extend_measures(refined, cls)
        records.extend([(cls.from_wkb(geom.wkb, srs_id=srs_id), *attrs)
                        for geom, attrs in refined])
    else:
        geoms, attributes = zip(*refined)
        geoms = caster(geoms)
        records.extend([(geom, *attrs)
                        for geom, attrs in zip(geoms, attributes)])
# End extend_records function


def extend_features(results: list[tuple], records: list[tuple],
                    config: 'GeometryConfig') -> None:
    """
    Extend features (fills records with shapely geometries)
    """
    if not (refined := _refine_results(results, config)):
        return
    if not (caster := config.caster):
        refined = _extend_measures(refined, config.geometry_cls)
        geoms, attributes = zip(*refined)
    else:
        geoms, attributes = zip(*refined)
        geoms = caster(geoms)
    geoms = set_srid(geoms, config.srs_id)
    records.extend([(geom, *attrs) for geom, attrs in zip(geoms, attributes)])
# End extend_features function


def _refine_results(results: list[tuple], config: GeometryConfig) \
        -> list[tuple['BaseGeomety', tuple]]:
    """
    Refine Results
    """
    combiner = config.combiner
    is_multi = config.is_multi
    types = _, multi_cls = config.filter_types
    refined = []
    for geom, attrs in results:
        if geom is None or geom.is_empty:
            continue
        if isinstance(geom, GeometryCollection):
            geom = multi_cls([g for g in get_geoms(geom)
                              if isinstance(g, types)])
        elif not isinstance(geom, types):
            continue
        geom = combiner(geom)
        if is_multi:
            if not hasattr(geom, GEOMS_ATTR):
                geom = multi_cls([geom])
            refined.append((geom, attrs))
        else:
            refined.extend([(g, attrs) for g in get_geoms_iter(geom)])
    return refined
# End _refine_results function


def _extend_measures(refined: list, cls: Type['AbstractGeometry']) -> list:
    """
    Extend shapely PointZ / MultiPointZ with Measures (when needed)
    """
    if cls not in (PointM, PointZM, MultiPointM, MultiPointZM):
        return refined
    if not USE_WORKAROUNDS.dropped_nan_measures:
        return refined
    corrected = []
    if cls in (PointM, PointZM):
        kwargs = {INCLUDE_Z: cls is PointZM}
        for geom, attrs in refined:
            if not geom.has_m:
                values, = get_coordinates(geom, **kwargs)
                # noinspection unresolved-references
                geom = from_wkb(cls.from_tuple(
                    (*values, nan), srs_id=SRS_ID_WKB).wkb)
            corrected.append((geom, attrs))
    else:
        kwargs = {INCLUDE_Z: cls is MultiPointZM, INCLUDE_M: True}
        for geom, attrs in refined:
            if not geom.has_m:
                coords = get_coordinates(geom, **kwargs)
                # noinspection argument-list
                geom = from_wkb(cls(coords, srs_id=SRS_ID_WKB).wkb)
            corrected.append((geom, attrs))
    return corrected
# End _extend_measures function


def process_disjoint(query: 'QueryConfig', grid_size: GRID_SIZE) -> None:
    """
    Process Disjoint Features
    """
    if not query.disjoint:
        return
    records = []
    insert_sql = query.insert
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          query.source.geopackage.connection as cin,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.disjoint)
        while features := cursor.fetchmany(FETCH_SIZE):
            features, geometries = to_shapely(
                features, transformer=query.transformer)
            if grid_size is not None:
                geometries = set_precision(geometries, grid_size=grid_size)
            results = [(geom, attrs) for geom, (_, *attrs) in
                       zip(geometries, features)]
            extend_records(results, records=records, config=query.config)
            executor(sql=insert_sql, data=records)
            records.clear()
# End process_disjoint function


def etl_source(query: 'BaseQuerySelect') -> 'FeatureClass':
    """
    Extract, Transform and Load Features from Source to Target
    """
    return _etl(
        query, element=query.source, sql_select=query.select,
        transformer=query.source_transformer)
# End etl_source function


def etl_operator(query: 'AbstractSpatialQuery') -> 'FeatureClass':
    """
    Extract, Transform and Load Features from Operator to Target
    """
    return _etl(
        query, element=query.operator, sql_select=query.select_operator,
        transformer=query.operator_transformer)
# End etl_operator function


def _etl(query: Union['AbstractSpatialQuery', 'BaseQuerySelect'],
         element: 'FeatureClass', sql_select: str,
         transformer: Callable | None) -> 'FeatureClass':
    """
    Extract, Transform and Load Features
    """
    records = []
    query_insert = query.insert
    config = query.geometry_config
    # noinspection bad-context-manager
    with (query.target.geopackage.connection as cout,
          element.geopackage.connection as cin,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(sql_select)
        while features := cursor.fetchmany(FETCH_SIZE):
            insert_many_features(
                config, executor=executor, transformer=transformer,
                insert_sql=query_insert, features=features, records=records)
    return query.target
# End _etl function


def select_transform(query: 'BaseQuerySelect') \
        -> Generator[list[tuple], None, None]:
    """
    Select and Transform Features
    """
    records = []
    query_select = query.select
    config = query.geometry_config
    transformer = query.source_transformer
    # noinspection bad-context-manager
    with query.source.geopackage.connection as cin:
        cursor = cin.execute(query_select)
        while features := cursor.fetchmany(FETCH_SIZE):
            features, geometries = to_shapely(features, transformer=transformer)
            if not features:
                continue
            results = [(g, attrs) for g, (_, *attrs) in
                       zip(geometries, features)]
            extend_records(results, records=records, config=config)
            yield records
            records.clear()
# End select_transform function


if __name__ == '__main__':  # pragma: no cover
    pass
