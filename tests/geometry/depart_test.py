# -*- coding: utf-8 -*-
"""
Tests for Geometry De-part Module
"""


from numpy import array
from pyproj import CRS
from pytest import approx, mark
from shapely import Polygon

from spyops.geometry.depart import _get_exterior_areas


pytestmark = [mark.geometry]


class TestGetExteriorAreas:
    """
    Test get exterior areas
    """
    def test_get_exterior_areas_projected(self):
        """
        Test exterior areas in projected coordinate units, excluding holes
        """
        geometries = array([
            Polygon([(0, 0), (0, 10), (10, 10), (10, 0)],
                    holes=[[(2, 2), (2, 8), (8, 8), (8, 2)]]),
            Polygon([(0, 0), (0, 10), (10, 10), (10, 0)]),
            Polygon([(0, 0), (0, 20), (20, 20), (20, 0)],
                    holes=[[(2, 2), (2, 18), (18, 18), (18, 2)]])],
            dtype=object)
        result = _get_exterior_areas(geometries, crs=CRS.from_epsg(3857))
        assert approx(result.tolist(), abs=0.001) == [100., 100., 400.]
    # End test_get_exterior_areas_projected method

    def test_get_exterior_areas_geographic(self):
        """
        Test exterior areas in square metres, excluding holes
        """
        geometries = array([
            Polygon([(0, 0), (0, 1), (1, 1), (1, 0)],
                    holes=[[(0.2, 0.2), (0.2, 0.8), (0.8, 0.8), (0.8, 0.2)]]),
            Polygon([(0, 0), (0, 1), (1, 1), (1, 0)])], dtype=object)
        result = _get_exterior_areas(geometries, crs=CRS.from_epsg(4326))
        assert (approx(result.tolist(), abs=1.) ==
                [12_308_778_361.469, 12_308_778_361.469])
    # End test_get_exterior_areas_geographic method
# End TestGetExteriorAreas class


if __name__ == '__main__':  # pragma: no cover
    pass
