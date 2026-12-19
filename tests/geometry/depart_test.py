# -*- coding: utf-8 -*-
"""
Tests for Geometry De-part Module
"""


from numpy import array
from pyproj import CRS
from pytest import approx, mark
from shapely import Polygon

from spyops.geometry.depart import (
    _by_area_and_percent_ext, _by_area_and_percent_int, _by_area_ext,
    _by_area_int, _by_area_or_percent_ext, _by_area_or_percent_int,
    _by_percent_ext, _by_percent_int, _get_area, _get_exterior_areas,
    _get_interior_areas)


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


class TestGetInteriorAreas:
    """
    Test get interior areas
    """
    def test_get_interior_areas_projected(self):
        """
        Test interior polygons and their areas in projected coordinate units
        """
        geom = Polygon([(0, 0), (0, 10), (10, 10), (10, 0)], holes=[
            [(1, 1), (1, 3), (3, 3), (3, 1)],
            [(5, 5), (5, 8), (8, 8), (8, 5)]])
        interiors, areas = _get_interior_areas(geom, crs=CRS.from_epsg(3857))
        assert interiors == [
            Polygon([(1, 1), (1, 3), (3, 3), (3, 1)]),
            Polygon([(5, 5), (5, 8), (8, 8), (8, 5)])]
        assert approx(areas.tolist(), abs=0.001) == [4., 9.]
    # End test_get_interior_areas_projected method

    def test_get_interior_areas_geographic(self):
        """
        Test interior area in square metres for a geographic CRS
        """
        geom = Polygon([(0, 0), (0, 1), (1, 1), (1, 0)],
                       holes=[[(0.2, 0.2), (0.2, 0.8), (0.8, 0.8), (0.8, 0.2)]])
        interiors, areas = _get_interior_areas(geom, crs=CRS.from_epsg(4326))
        assert interiors == [
            Polygon([(0.2, 0.2), (0.2, 0.8), (0.8, 0.8), (0.8, 0.2)])]
        assert approx(areas.tolist(), abs=1.) == [4_431_122_789.055]
    # End test_get_interior_areas_geographic method

    def test_get_interior_areas_without_interiors(self):
        """
        Test a polygon without interior rings
        """
        geom = Polygon([(0, 0), (0, 10), (10, 10), (10, 0)])
        interiors, areas = _get_interior_areas(geom, crs=CRS.from_epsg(3857))
        assert interiors == []
        assert areas.tolist() == []
    # End test_get_interior_areas_without_interiors method
# End TestGetInteriorAreas class


class TestGetArea:
    """
    Test get area
    """
    def test_get_area_projected(self):
        """
        Test areas in projected coordinate units
        """
        geometries = [
            Polygon([(0, 0), (0, 10), (10, 10), (10, 0)]),
            Polygon([(0, 0), (0, 20), (20, 20), (20, 0)])]
        result = _get_area(geometries, crs=CRS.from_epsg(3857))
        assert approx(result.tolist(), abs=0.001) == [100., 400.]
    # End test_get_area_projected method

    def test_get_area_geographic(self):
        """
        Test geodesic areas in square metres
        """
        geometries = [Polygon([(0, 0), (0, 1), (1, 1), (1, 0)])]
        result = _get_area(geometries, crs=CRS.from_epsg(4326))
        assert approx(result.tolist(), abs=1.) == [12_308_778_361.469]
    # End test_get_area_geographic method
# End TestGetArea class


class TestInteriorFilters:
    """
    Test filters for interior areas
    """
    @staticmethod
    def _geometry():
        return Polygon([(0, 0), (0, 10), (10, 10), (10, 0)], holes=[
            [(1, 1), (1, 3), (3, 3), (3, 1)],
            [(5, 5), (5, 8), (8, 8), (8, 5)]])
    # End _geometry method

    def test_by_area_int(self):
        """
        Test filtering interior areas by area threshold
        """
        geom = self._geometry()
        interiors, keeps = _by_area_int(
            geom, crs=CRS.from_epsg(3857), area_threshold=6.)
        assert interiors == [
            Polygon([(1, 1), (1, 3), (3, 3), (3, 1)]),
            Polygon([(5, 5), (5, 8), (8, 8), (8, 5)])]
        assert keeps.tolist() == [False, True]
    # End test_by_area_int method

    def test_by_percent_int(self):
        """
        Test filtering interior areas by percentage threshold
        """
        geom = self._geometry()
        interiors, keeps = _by_percent_int(
            geom, crs=CRS.from_epsg(3857), exterior_area=100.,
            percent_threshold=.05)
        assert interiors == [
            Polygon([(1, 1), (1, 3), (3, 3), (3, 1)]),
            Polygon([(5, 5), (5, 8), (8, 8), (8, 5)])]
        assert keeps.tolist() == [False, True]
    # End test_by_percent_int method

    def test_by_area_and_percent_int(self):
        """
        Test filtering interior areas by both thresholds
        """
        geom = self._geometry()
        interiors, keeps = _by_area_and_percent_int(
            geom, crs=CRS.from_epsg(3857), exterior_area=100.,
            area_threshold=6., percent_threshold=.03)
        assert interiors == [
            Polygon([(1, 1), (1, 3), (3, 3), (3, 1)]),
            Polygon([(5, 5), (5, 8), (8, 8), (8, 5)])]
        assert keeps.tolist() == [False, True]
    # End test_by_area_and_percent_int method

    def test_by_area_or_percent_int(self):
        """
        Test filtering interior areas by either threshold
        """
        geom = self._geometry()
        interiors, keeps = _by_area_or_percent_int(
            geom, crs=CRS.from_epsg(3857), exterior_area=100.,
            area_threshold=3., percent_threshold=.08)
        assert interiors == [
            Polygon([(1, 1), (1, 3), (3, 3), (3, 1)]),
            Polygon([(5, 5), (5, 8), (8, 8), (8, 5)])]
        assert keeps.tolist() == [True, True]
    # End test_by_area_or_percent_int method
# End TestInteriorFilters class


class TestExteriorFilters:
    """
    Test filters for exterior areas
    """
    @staticmethod
    def _geometries():
        return array([
            Polygon([(0, 0), (0, 2), (2, 2), (2, 0)]),
            Polygon([(0, 0), (0, 3), (3, 3), (3, 0)]),
            Polygon([(0, 0), (0, 4), (4, 4), (4, 0)])], dtype=object)
    # End _geometries method

    @mark.parametrize('area_threshold, expected', [
        (8., [False, True, True]),
        (20., [False, False, True])])
    def test_by_area_ext(self, area_threshold, expected):
        """
        Test filtering exterior areas by area threshold
        """
        geoms = self._geometries()
        crs = CRS.from_epsg(3857)
        keeps = _by_area_ext(geoms, crs=crs, area_threshold=area_threshold)
        assert keeps.tolist() == expected
    # End test_by_area_ext method

    @mark.parametrize('percent_threshold, expected', [
        (.3, [False, True, True]),
        (.6, [False, False, True])])
    def test_by_percent_ext(self, percent_threshold, expected):
        """
        Test filtering exterior areas by percentage threshold
        """
        geoms = self._geometries()
        crs = CRS.from_epsg(3857)
        keeps = _by_percent_ext(
            geoms, crs=crs, percent_threshold=percent_threshold)
        assert keeps.tolist() == expected
    # End test_by_percent_ext method

    @mark.parametrize('area_threshold, percent_threshold, expected', [
        (8., .5, [False, False, True]),
        (20., .6, [False, False, True])])
    def test_by_area_and_percent_ext(
            self, area_threshold, percent_threshold, expected):
        """
        Test filtering exterior areas by both thresholds
        """
        geoms = self._geometries()
        crs = CRS.from_epsg(3857)
        keeps = _by_area_and_percent_ext(
            geoms, crs=crs, area_threshold=area_threshold,
            percent_threshold=percent_threshold)
        assert keeps.tolist() == expected
    # End test_by_area_and_percent_ext method

    @mark.parametrize('area_threshold, percent_threshold, expected', [
        (8., .5, [False, True, True]),
        (20., .6, [False, False, True])])
    def test_by_area_or_percent_ext(
            self, area_threshold, percent_threshold, expected):
        """
        Test filtering exterior areas by either threshold
        """
        geoms = self._geometries()
        crs = CRS.from_epsg(3857)
        keeps = _by_area_or_percent_ext(
            geoms, crs=crs, area_threshold=area_threshold,
            percent_threshold=percent_threshold)
        assert keeps.tolist() == expected
    # End test_by_area_or_percent_ext method
# End TestExteriorFilters class


if __name__ == '__main__':  # pragma: no cover
    pass
