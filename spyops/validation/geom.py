# -*- coding: utf-8 -*-
"""
Validation for Geometry
"""


from functools import wraps
from typing import Any, Callable, ClassVar

from fudgeo.enumeration import ShapeType
from fudgeo.geometry import Point, PointZ, PointM, PointZM
from numpy import isfinite
from shapely import Point as ShapelyPoint
from shapely.errors import DimensionError

from spyops.geometry.lookup import FUDGEO_GEOMETRY_LOOKUP
from spyops.shared.constant import SRS_ID_WKB
from spyops.validation.base import AbstractValidateType


class ValidatePoint(AbstractValidateType):
    """
    Validate the value for a Point is the correct object type.
    """
    _types: ClassVar[tuple[type, ...]] = (
        ShapelyPoint, Point, PointZ, PointM, PointZM)

    def __init__(self, name: str, *, is_optional: bool = False,
                 has_z: bool = False, has_m: bool = False,
                 is_finite: bool = True) -> None:
        """
        Initialize the ValidatePoint class

        :param name: Name of the argument to validate
        :param is_optional: Allow the value to be None
        :param has_z: Require the point to have Z values
        :param has_m: Require the point to have M values
        :param is_finite: Require the point to be non-empty with finite coordinates
        """
        super().__init__(name=name)
        self._is_optional: bool = is_optional
        self._has_z: bool = has_z
        self._has_m: bool = has_m
        self._is_finite: bool = is_finite
    # End init built-in

    def __call__(self, func: Callable) -> Callable:
        """
        Make the class callable
        """
        @wraps(func)
        def wrapper(*args, **kwargs):
            """
            Handler for the arguments and keyword arguments.
            """
            kwargs = self._get_arguments(func=func, args=args, kwargs=kwargs)
            obj = self._get_object(kwargs)
            obj = self._get_point(obj)
            self._set_object(obj, kwargs=kwargs)
            if obj is None and self._is_optional:
                return func(**kwargs)
            self._validate_type(obj)
            self._validate_zm(obj)
            self._validate_finite(obj)
            return func(**kwargs)
        # End wrapper function
        return wrapper
    # End call built-in

    def _get_point(self, obj: Any) -> Any:
        """
        Get Point from coordinate tuple or list
        """
        if not isinstance(obj, (tuple, list)):
            return obj
        if not obj:
            return None
        has_z = self._has_z
        has_m = self._has_m
        coordinate_count = 2 + has_z + has_m
        if len(obj) < coordinate_count:
            raise ValueError(
                f'{self._name} must have at least {coordinate_count} values')
        if not all(isinstance(value, (int, float)) and
                   not isinstance(value, bool) for value in obj):
            raise TypeError(f'{self._name} coordinates must be int or float')
        cls = FUDGEO_GEOMETRY_LOOKUP[ShapeType.point][has_z, has_m]
        return cls.from_tuple(obj[:coordinate_count], srs_id=SRS_ID_WKB)
    # End _get_point method

    @staticmethod
    def _get_has_extended(obj: Any, attribute: str) -> bool:
        """
        Get Has Extended Z attribute or M attribute
        """
        try:
            return hasattr(obj, attribute)
        except DimensionError:
            return False
    # End _get_has_extended method

    def _get_has_m(self, obj: Any) -> bool:
        """
        Get Has M
        """
        return self._get_has_extended(obj, attribute='m')
    # End _get_has_m method

    def _get_has_z(self, obj: Any) -> bool:
        """
        Get Has Z
        """
        return self._get_has_extended(obj, attribute='z')
    # End _get_has_z method

    def _validate_finite(self, obj: Any) -> None:
        """
        Validate that the point is non-empty and has finite coordinates
        """
        if not self._is_finite:
            return
        if obj.is_empty:
            raise ValueError(f'{self._name} is an empty Point')
        coords = obj.x, obj.y
        if self._get_has_z(obj):
            coords = *coords, obj.z
        if self._get_has_m(obj):
            coords = *coords, obj.m
        if not isfinite(coords).all():
            raise ValueError(f'{self._name} has non-finite coordinate values')
    # End _validate_finite method

    def _validate_zm(self, obj: Any) -> None:
        """
        Validate ZM
        """
        if not self._has_z and not self._has_m:
            return
        if self._has_z and not self._get_has_z(obj):
            raise ValueError(f'{self._name} does not have Z value')
        if self._has_m and not self._get_has_m(obj):
            raise ValueError(f'{self._name} does not have M value')
    # End _validate_zm method
# End ValidatePoint class


if __name__ == '__main__':  # pragma: no cover
    pass
