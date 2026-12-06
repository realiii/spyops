# -*- coding: utf-8 -*-
"""
Package Initialization
"""


from typing import TYPE_CHECKING

from fudgeo.constant import FETCH_SIZE
from fudgeo.context import ExecuteMany
from fudgeo.util import get_extent
from shapely.constructive import reverse

from spyops.crs.unit import (
    DecimalDegrees, Degrees, Feet, FeetInternational, FeetUS, Kilometers,
    Kilometres, Meters, Metres, Miles, MilesInternational, MilesUS,
    NauticalMiles, NauticalMilesInternational, NauticalMilesUS, StatuteMiles,
    USNauticalMiles, USSurveyFeet, USSurveyMiles, USSurveyYards, Yards,
    YardsInternational, YardsUS)
from spyops.geometry.util import filter_features, to_shapely
from spyops.geometry.wa.seg import segmentize
from spyops.geometry.wa.simp import simplify
from spyops.query.editing import (
    QueryDensify, QueryErasePoint, QueryFlip, QueryGeneralize)
from spyops.shared.field import (
    GEOM_TYPE_LINES, GEOM_TYPE_POINTS, GEOM_TYPE_POLYGONS)
from spyops.shared.hint import UNIT_INPUT, UNIT_TOLERANCE
from spyops.shared.keywords import DISTANCE_ARG, OPERATOR, SOURCE, TOLERANCE
from spyops.shared.records import extend_records
from spyops.validation import (
    validate_linear_unit, validate_operator_feature_class, validate_result,
    validate_source_feature_class, validate_supported_crs)


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass


__all__ = [
    'densify',
    'erase_point',
    'flip',
    'generalize',

    'DecimalDegrees',
    'Degrees',
    'Feet',
    'FeetInternational',
    'FeetUS',
    'Kilometers',
    'Kilometres',
    'Meters',
    'Metres',
    'Miles',
    'MilesInternational',
    'MilesUS',
    'NauticalMiles',
    'NauticalMilesInternational',
    'NauticalMilesUS',
    'StatuteMiles',
    'USNauticalMiles',
    'USSurveyFeet',
    'USSurveyMiles',
    'USSurveyYards',
    'Yards',
    'YardsInternational',
    'YardsUS',
]


@validate_result()
@validate_source_feature_class(geometry_types=(
        *GEOM_TYPE_LINES, *GEOM_TYPE_POLYGONS))
@validate_linear_unit(DISTANCE_ARG, feature_class_name=SOURCE, as_number=True)
def densify(source: 'FeatureClass', distance: UNIT_INPUT, *,
            where_clause: str = '') -> 'FeatureClass':
    """
    Densify

    Add points along line and polygon features.  This is an in place operation
    with no undo.
    """
    records = []
    distance: float
    with QueryDensify(source, where_clause=where_clause) as query:
        config = query.geometry_config
        # noinspection bad-context-manager
        with (query.source.geopackage.connection as cin,
              ExecuteMany(connection=cin, table=query.target) as executor):
            cursor = cin.execute(query.select)
            while features := cursor.fetchmany(FETCH_SIZE):
                features, geometries = to_shapely(
                    features, transformer=None, filter_empty=True)
                if not features:
                    continue
                geometries = segmentize(
                    geometries, max_segment_length=distance)
                results = [(geom, (id_,)) for (_, id_), geom in
                           zip(features, geometries)]
                extend_records(results, records=records, config=config)
            updates = [(geom, id_) for id_, geom in records]
            executor(sql=query.insert, data=updates)
            cin.execute(query.update)
    return query.source
# End densify function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_POINTS)
@validate_operator_feature_class(geometry_types=GEOM_TYPE_POLYGONS)
@validate_supported_crs(SOURCE, OPERATOR)
def erase_point(source: 'FeatureClass', operator: 'FeatureClass',
                remove_inside: bool, *,
                where_clause: str = '') -> 'FeatureClass':
    """
    Erase Point

    Delete points from the source feature class that intersect the polygons
    of the operator feature class (remove_inside=True e.g. erase) or that are
    completely outside the operator feature class (remove_inside=False
    e.g. clip).
    """
    updates = []
    identifiers = []
    with QueryErasePoint(source, operator=operator, remove_inside=remove_inside,
                         where_clause=where_clause) as query:
        eraser = query.eraser
        config = query.geometry_config
        # noinspection bad-context-manager
        with (query.source.geopackage.connection as cin,
              ExecuteMany(connection=cin, table=query.target) as executor):
            cursor = cin.execute(query.select)
            while features := cursor.fetchmany(FETCH_SIZE):
                features, geometries = to_shapely(
                    features, transformer=None, filter_empty=True)
                if not features:
                    continue
                ids = [id_ for _, id_ in features]
                results, ids = eraser(geometries, ids)
                identifiers.extend(ids)
                extend_records(results, records=updates, config=config)
            cin.executemany(query.insert_identifiers, [(i,) for i in identifiers])
            cin.execute(query.drop_empty)
            cin.execute(query.truncate)
            executor(sql=query.insert, data=updates)
            cin.execute(query.update)
            query.source.extent = get_extent(query.source)
    return query.source
# End erase_point function


@validate_result()
@validate_source_feature_class(geometry_types=GEOM_TYPE_LINES)
def flip(source: 'FeatureClass', *, where_clause: str = '') -> 'FeatureClass':
    """
    Flip

    Reverse the point order for line features.  This is an in place operation
    with no undo.
    """
    records = []
    with QueryFlip(source, where_clause=where_clause) as query:
        config = query.geometry_config
        # noinspection bad-context-manager
        with (query.source.geopackage.connection as cin,
              ExecuteMany(connection=cin, table=query.target) as executor):
            cursor = cin.execute(query.select)
            while features := cursor.fetchmany(FETCH_SIZE):
                features, geometries = to_shapely(
                    features, transformer=None, filter_empty=True)
                if not features:
                    continue
                geometries = reverse(geometries)
                results = [(geom, (id_,)) for (_, id_), geom in
                           zip(features, geometries)]
                extend_records(results, records=records, config=config)
            updates = [(geom, id_) for id_, geom in records]
            executor(sql=query.insert, data=updates)
            cin.execute(query.update)
    return query.source
# End flip function


@validate_result()
@validate_source_feature_class(geometry_types=(
        *GEOM_TYPE_LINES, *GEOM_TYPE_POLYGONS))
@validate_linear_unit(TOLERANCE, feature_class_name=SOURCE, as_number=True)
def generalize(source: 'FeatureClass', tolerance: UNIT_TOLERANCE, *,
               preserve_topology: bool = True,
               where_clause: str = '') -> 'FeatureClass':
    """
    Generalize

    Performs a Douglas-Peucker simplification of line or polygon features using
    the specified tolerance.  This is an in place operation with no undo.
    """
    records = []
    tolerance: float
    with QueryGeneralize(source, where_clause=where_clause) as query:
        config = query.geometry_config
        # noinspection bad-context-manager
        with (query.source.geopackage.connection as cin,
              ExecuteMany(connection=cin, table=query.target) as executor):
            cursor = cin.execute(query.select)
            while features := cursor.fetchmany(FETCH_SIZE):
                features, geometries = to_shapely(
                    features, transformer=None, filter_empty=True)
                if not features:
                    continue
                geometries = simplify(
                    geometries, tolerance=tolerance,
                    preserve_topology=preserve_topology)
                results = [(geom, (id_,)) for (_, id_), geom in
                           zip(features, geometries)]
                extend_records(results, records=records, config=config)
            updates = [(geom, id_) for id_, geom in records]
            executor(sql=query.insert, data=updates)
            cin.execute(query.update)
            query.source.extent = get_extent(query.source)
    return query.source
# End generalize function


if __name__ == '__main__':  # pragma: no cover
    pass
