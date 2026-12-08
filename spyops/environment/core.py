# -*- coding: utf-8 -*-
"""
Environment / Analysis Settings
"""


from pathlib import Path
from typing import NamedTuple

from fudgeo import FeatureClass, SpatialReferenceSystem
from fudgeo.enumeration import OnInvalid
from pyproj import CRS
from pyproj.transformer import Transformer

from spyops.environment.base import Extent
from spyops.environment.coordinates import _Coordinates
from spyops.environment.enumeration import OutputMOption, OutputZOption
from spyops.environment.geometry import _GeometryDimensions
from spyops.environment.workspace import _Workspace
from spyops.shared.hint import GPKG, XY_TOL
from spyops.shared.util import check_str_enum


class _AnalysisSettings:
    """
    Analysis Settings
    """
    __slots__ = ['_overwrite', '_on_invalid',
                 '_dimensions', '_workspace', '_coordinates']

    def __init__(self) -> None:
        """
        Initialize the _AnalysisSettings class
        """
        super().__init__()
        self._overwrite: bool = False
        self._on_invalid: OnInvalid | None = None
        self._dimensions: _GeometryDimensions = _GeometryDimensions()
        self._workspace: _Workspace = _Workspace()
        self._coordinates: _Coordinates = _Coordinates()
    # End init built-in

    @property
    def overwrite(self) -> bool:
        """
        Overwrite
        """
        return self._overwrite

    @overwrite.setter
    def overwrite(self, value: bool) -> None:
        self._overwrite = bool(value)
    # End overwrite property

    @property
    def xy_tolerance(self) -> XY_TOL:
        """
        XY Tolerance
        """
        return self._dimensions.xy_tolerance

    @xy_tolerance.setter
    def xy_tolerance(self, value: XY_TOL) -> None:
        self._dimensions.xy_tolerance = value
    # End xy_tolerance property

    @property
    def output_z_option(self) -> OutputZOption:
        """
        Output Z Option
        """
        return self._dimensions.output_z_option

    @output_z_option.setter
    def output_z_option(self, value: OutputZOption) -> None:
        self._dimensions.output_z_option = value
    # End output_z_option property

    @property
    def z_value(self) -> float:
        """
        Z Value
        """
        return self._dimensions.z_value

    @z_value.setter
    def z_value(self, value: float) -> None:
        self._dimensions.z_value = value
    # End z_value property

    @property
    def output_m_option(self) -> OutputMOption:
        """
        Output M Option
        """
        return self._dimensions.output_m_option

    @output_m_option.setter
    def output_m_option(self, value: OutputMOption) -> None:
        self._dimensions.output_m_option = value
    # End output_m_option property

    @property
    def current_workspace(self) -> GPKG | None:
        """
        Current Workspace
        """
        return self._workspace.current

    @current_workspace.setter
    def current_workspace(self, value: GPKG | None) -> None:
        self._workspace.current = value
    # End current_workspace property

    @property
    def scratch_folder(self) -> Path | None:
        """
        Scratch Folder
        """
        return self._workspace.folder

    @scratch_folder.setter
    def scratch_folder(self, value: Path | None) -> None:
        self._workspace.folder = value
    # End scratch_folder property

    @property
    def scratch_workspace(self) -> GPKG | None:
        """
        Scratch Workspace
        """
        return self._workspace.scratch

    @scratch_workspace.setter
    def scratch_workspace(self, value: GPKG | None) -> None:
        self._workspace.scratch = value
    # End scratch_workspace property

    @property
    def extent(self) -> Extent | None:
        """
        Processing Extent
        """
        return self._coordinates.extent

    @extent.setter
    def extent(self, value: Extent | None) -> None:
        self._coordinates.extent = value
    # End extent property

    @property
    def geographic_transformations(self) -> list[Transformer]:
        """
        Geographic Transformations
        """
        return self._coordinates.transformations

    @geographic_transformations.setter
    def geographic_transformations(self, value: Transformer | list[Transformer]) -> None:
        self._coordinates.transformations = value
    # End geographic_transformations property

    @property
    def output_coordinate_system(self) -> CRS | None:
        """
        Output Coordinate System
        """
        return self._coordinates.output

    @output_coordinate_system.setter
    def output_coordinate_system(self, value: CRS | SpatialReferenceSystem | FeatureClass | None) -> None:
        self._coordinates.output = value
    # End output_coordinate_system property

    @property
    def on_invalid(self) -> OnInvalid | None:
        """
        On Invalid, handling for Geometry format Conversion
        """
        return self._on_invalid

    @on_invalid.setter
    def on_invalid(self, value: OnInvalid | None) -> None:
        if value is not None:
            try:
                value = check_str_enum(value, OnInvalid)
            except ValueError:
                value = None
        self._on_invalid = value
    # End on_invalid property
# End _AnalysisSettings class


ANALYSIS_SETTINGS: _AnalysisSettings = _AnalysisSettings()


class HasZM(NamedTuple):
    """
    Has ZM
    """
    has_z: bool
    has_m: bool
# End HasZM class


class ZMConfig(NamedTuple):
    """
    ZM Configuration
    """
    is_different: bool
    z_enabled: bool
    m_enabled: bool
# End ZMConfig class


def zm_config(*items: FeatureClass | HasZM | None) -> ZMConfig:
    """
    Get ZM Configuration
    """
    has_z = any(fc.has_z for fc in items if fc is not None)
    has_m = any(fc.has_m for fc in items if fc is not None)
    z_enabled = _z_enabled(has_z)
    m_enabled = _m_enabled(has_m)
    diff_z = any(fc.has_z != z_enabled for fc in items if fc is not None)
    diff_m = any(fc.has_m != m_enabled for fc in items if fc is not None)
    return ZMConfig(
        is_different=diff_z or diff_m, z_enabled=z_enabled, m_enabled=m_enabled)
# End zm_config function


def _z_enabled(has_z: bool) -> bool:
    """
    Z Enabled
    """
    if ANALYSIS_SETTINGS.output_z_option == OutputZOption.SAME:
        return has_z
    return ANALYSIS_SETTINGS.output_z_option == OutputZOption.ENABLED
# End _z_enabled function


def _m_enabled(has_m: bool) -> bool:
    """
    M Enabled
    """
    if ANALYSIS_SETTINGS.output_m_option == OutputMOption.SAME:
        return has_m
    return ANALYSIS_SETTINGS.output_m_option == OutputMOption.ENABLED
# End _m_enabled function


if __name__ == '__main__':  # pragma: no cover
    pass
