# -*- coding: utf-8 -*-
"""
Validation for Coordinate Reference Systems
"""


from functools import wraps
from typing import Any, Callable, ClassVar, Union
from warnings import warn

from fudgeo import FeatureClass, SpatialReferenceSystem
from pyproj import CRS
from pyproj.transformer import Transformer

from spyops.crs.util import check_same_crs, get_crs_from_source
from spyops.shared.constant import SKIP_FILE_PREFIXES
from spyops.shared.exception import (
    CoordinateSystemNotSupportedError, CoordinateSystemNotSupportedWarning)
from spyops.shared.hint import NAMES
from spyops.validation.base import AbstractValidate, AbstractValidateType


class ValidateSupportedCRS(AbstractValidate):
    """
    Validate that feature classes have a Spatial Reference System that can
    be understood as a Coordinate Reference System.  Optionally, check that
    the CRSs are the same.
    """
    def __init__(self, *names: str, same: bool = False) -> None:
        """
        Initialize the ValidateSupportedCRS class

        :param names: Names of the argument to validate
        :param same: Coordinate Reference Systems must be the same
        """
        super().__init__()
        self._names: NAMES = names
        self._same: bool = same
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
            # NOTE CRS list is empty when input elements are all tables
            if crses := self._check_spatial_reference(kwargs):
                first, *others = crses
                self._check_same_crs(first, others)
            return func(**kwargs)
        # End wrapper function
        return wrapper
    # End call built-in

    def _check_same_crs(self, first: CRS, others: list[CRS]) -> None:
        """
        Check Same CRS
        """
        if not self._same:
            return
        for other in others:
            check_same_crs(first, other)
    # End _check_same_crs method

    def _check_spatial_reference(self, kwargs: dict[str, Any]) -> list[CRS]:
        """
        Check Spatial Reference System for each feature class ensuring that
        it can be understood as a Coordinate Reference System.
        """
        crses = []
        valid = True
        for name in self._names:
            feature_classes = self._make_iterable(kwargs[name])
            for feature_class in feature_classes:
                if not isinstance(feature_class, FeatureClass):
                    continue
                if crs := _check_supported_crs(feature_class, name=name):
                    crses.append(crs)
                else:
                    valid = False
        if not valid:
            raise CoordinateSystemNotSupportedError(
                'One or more feature classes have an unsupported '
                'Spatial Reference System, check warnings for details')
        return crses
    # End _check_spatial_reference method
# End ValidateSupportedCRS class


class ValidateCoordinateSystem(AbstractValidateType):
    """
    Validate the value for a Coordinate System is the correct object type.
    """
    _types: ClassVar[tuple[type, ...]] = CRS, SpatialReferenceSystem

    def __init__(self, name: str, *, is_angular: bool = True,
                 is_planar: bool = True) -> None:
        """
        Initialize the ValidateCoordinateSystem class

        :param name: Name of the argument to validate
        :param is_angular: True if the coordinate system can be geographic
        :param is_planar: True if the coordinate system can be projected,
            geocentric, engineering, compound, etc.
        """
        super().__init__(name)
        self._is_angular: bool = is_angular
        self._is_planar: bool = is_planar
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
            self._validate_type(obj)
            crs = self._validate_supported(obj)
            self._validate_allowable(crs)
            self._set_object(crs, kwargs)
            return func(**kwargs)
        # End wrapper function
        return wrapper
    # End call built-in

    def _validate_supported(self, obj: Any) -> CRS:
        """
        Validate the coordinate system is supported
        """
        crs = _check_supported_crs(obj, name=self._name)
        if crs is not None:
            return crs
        raise CoordinateSystemNotSupportedError(
            'Specified coordinate system is an unsupported, '
            'check warnings for details')
    # End _validate_supported method

    def _validate_allowable(self, crs: CRS) -> None:
        """
        Validate Allowable Coordinate System types
        """
        if crs.is_vertical and not crs.is_compound:
            raise CoordinateSystemNotSupportedError(
                'Vertical Coordinate System is unsupported')
        if (self._is_angular and self._is_planar) or (
                not self._is_angular and not self._is_planar):
            return
        if self._is_angular and not crs.is_geographic:
            raise CoordinateSystemNotSupportedError(
                'Geographic Coordinate System is unsupported')
        prj_types = crs.is_projected, crs.is_engineering, crs.is_geocentric
        if self._is_planar and not any(prj_types):
            raise CoordinateSystemNotSupportedError(
                'Projected Coordinate System is unsupported')
    # End _validate_allowable method
# End ValidateCoordinateSystem class


class ValidateTransform(AbstractValidateType):
    """
    Validate the value for a Transform is the correct object type.
    """
    _types: ClassVar[tuple[type, ...]] = Transformer, type(None)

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
            crs = self._get_object(kwargs)
            if not isinstance(crs, self._types):
                raise TypeError(
                    f'{self._name} must be a Transformer or None')
            return func(**kwargs)
        # End wrapper function
        return wrapper
    # End call built-in
# End ValidateTransform class


def _check_supported_crs(source: Union[CRS, 'FeatureClass', SpatialReferenceSystem],
                         name: str) -> CRS | None:
    """
    Check Supported CRS
    """
    try:
        return get_crs_from_source(source)
    except CoordinateSystemNotSupportedError as err:
        warn(f'{name} has an unsupported CRS: {err}',
             category=CoordinateSystemNotSupportedWarning,
             skip_file_prefixes=SKIP_FILE_PREFIXES)
        return None
# End _check_supported_crs function


if __name__ == '__main__':  # pragma: no cover
    pass
