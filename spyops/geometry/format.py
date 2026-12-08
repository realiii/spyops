# -*- coding: utf-8 -*-
"""
Geometry Format Conversion
"""

from typing import Callable, Optional, TYPE_CHECKING

from fudgeo.enumeration import OnInvalid
from shapely import force_2d, force_3d, from_wkb

from spyops.environment import ANALYSIS_SETTINGS
from spyops.geometry.enumeration import DimensionOption
from spyops.geometry.util import validated_transform
from spyops.shared.util import is_empty_or_none


if TYPE_CHECKING:  # pragma: no cover
    from numpy import ndarray
    from shapely import Polygon


def to_shapely(features: list[tuple], *, transformer: Callable | None,
               option: DimensionOption = DimensionOption.SAME,
               on_invalid: OnInvalid = OnInvalid.raise_,
               extent: Optional['Polygon'] = None,
               geoms: Optional['ndarray'] = None,
               filter_empty: bool = False) -> tuple[list[tuple], 'ndarray']:
    """
    Convert to Shapely Geometry from Fudgeo Geometry, optionally changing
    geometry dimension by forcing to 2D or 3D and/or transforming.

    When a transformer is provided, the geometries are transformed, validity
    checked, and valid geometries (and corresponding features) are returned.

    When an extent is provided, it is used to retain the geometries (and
    features) with which it intersects.  The extent must be in the same
    coordinate reference system as the geometries e.g., the coordinate system
    prior to transformation.
    """
    if geoms is None:
        if value := ANALYSIS_SETTINGS.on_invalid:
            on_invalid = value
        geoms: 'ndarray' = from_wkb(
            [wkb for wkb, *_ in features], on_invalid=on_invalid.value)
    if filter_empty:
        mask = ~is_empty_or_none(geoms)
        geoms = geoms[mask]
        features = [feature for feature, v in zip(features, mask) if v]
    if extent:
        mask = extent.intersects(geoms)
        geoms = geoms[mask]
        features = [feature for feature, v in zip(features, mask) if v]
    features, geoms = validated_transform(
        transformer, features=features, geoms=geoms)
    if option == DimensionOption.TWO_D:
        geoms = force_2d(geoms)
    elif option == DimensionOption.THREE_D:
        geoms = force_3d(geoms)
    return features, geoms
# End to_shapely function


if __name__ == '__main__':  # pragma: no cover
    pass
