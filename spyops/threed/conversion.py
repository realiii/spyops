# -*- coding: utf-8 -*-
"""
3D Conversion
"""


from typing import TYPE_CHECKING

from fudgeo import Field
from fudgeo.constant import FETCH_SIZE
from fudgeo.context import ExecuteMany
from numpy import array

from spyops.geometry.format import to_shapely
from spyops.query.threed.conversion import QueryFeatureTo3DByAttribute
from spyops.shared.field import NUMBERS
from spyops.shared.keywords import HEIGHT_FIELD, SOURCE
from spyops.shared.records import extend_records
from spyops.validation import (
    validate_field, validate_overwrite_source, validate_result,
    validate_source_feature_class, validate_target_feature_class)


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import FeatureClass


__all__ = [
    'feature_to_3d_by_attribute',
]


@validate_result()
@validate_source_feature_class()
@validate_target_feature_class()
@validate_field(HEIGHT_FIELD, element_name=SOURCE, single=True,
                data_types=NUMBERS)
@validate_overwrite_source()
def feature_to_3d_by_attribute(source: 'FeatureClass', target: 'FeatureClass',
                               height_field: Field | str, *,
                               where_clause: str = '') -> 'FeatureClass':
    """
    Feature to 3D by Attribute

    Create a new Z enabled feature class from an existing feature class using
    the specified height field to assign Z values.  If measures are enabled on
    the source then the target will also have measures enabled and will retain
    the original values.
    """
    records = []
    height_field: Field
    query = QueryFeatureTo3DByAttribute(
        source, target=target, height_field=height_field,
        where_clause=where_clause)
    insert_sql = query.insert
    assigner = query.assigner
    config = query.geometry_config
    height_getter = query.height_getter
    transformer = query.source_transformer
    # noinspection bad-context-manager
    with (query.source.geopackage.connection as cin,
          query.target.geopackage.connection as cout,
          ExecuteMany(connection=cout, table=query.target) as executor):
        cursor = cin.execute(query.select)
        while features := cursor.fetchmany(FETCH_SIZE):
            features, geometries = to_shapely(
                features, transformer=transformer, filter_empty=True)
            if not features:
                continue
            zs = array([height_getter(f) for f in features], dtype=float)
            geoms = assigner(geometries, zs=zs)
            results = [(g, attrs) for g, (_, *attrs) in zip(geoms, features)]
            extend_records(results, records=records, config=config)
            executor(sql=insert_sql, data=records)
            records.clear()
    return query.target
# End feature_to_3d_by_attribute function


if __name__ == '__main__':  # pragma: no cover
    pass
