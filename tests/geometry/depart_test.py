# -*- coding: utf-8 -*-
"""
Tests for Geometry De-part Module
"""


from numpy import array
from pyproj import CRS
from pytest import approx, mark
from shapely import MultiPolygon, Polygon

from spyops.geometry.depart import (
    _by_area_and_percent_ext, _by_area_and_percent_int, _by_area_ext,
    _by_area_int, _by_area_or_percent_ext, _by_area_or_percent_int,
    _by_percent_ext, _by_percent_int, _filter_on_exterior, _get_area,
    _get_exterior_areas, _get_interior_areas, depart_multipolygons,
    depart_polygons)
from spyops.shared.enumeration import EliminateConditionOption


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


class TestFilterOnExterior:
    """
    Test filtering MultiPolygon parts by exterior area
    """
    @staticmethod
    def _geometries():
        parts = [
            Polygon([(0, 0), (0, 2), (2, 2), (2, 0)]),
            Polygon([(10, 0), (10, 3), (13, 3), (13, 0)]),
            Polygon([(20, 0), (20, 4), (24, 4), (24, 0)])]
        return parts, array([
            MultiPolygon(parts),
            MultiPolygon([Polygon([(30, 0), (30, 2), (32, 2), (32, 0)])])],
            dtype=object)
    # End _geometries method

    @mark.parametrize(
        'condition, area_threshold, percent_threshold, expected', [
            (EliminateConditionOption.AREA, 8., 0., [1, 2]),
            (EliminateConditionOption.PERCENT, 0., 50., [2]),
            (EliminateConditionOption.AREA_AND_PERCENT, 8., 40., [2]),
            (EliminateConditionOption.AREA_OR_PERCENT, 15., 30., [1, 2])])
    def test_filter_conditions(self, condition, area_threshold, percent_threshold, expected):
        """
        Test filtering exterior parts for each eliminate condition
        """
        parts, geoms = self._geometries()
        unchanged = geoms[1]
        result = _filter_on_exterior(
            geoms, condition=condition, crs=CRS.from_epsg(3857),
            area_threshold=area_threshold,
            percent_threshold=percent_threshold)
        assert result is geoms
        assert result[0] == MultiPolygon([parts[index] for index in expected])
        assert result[1] == unchanged
    # End test_filter_conditions method

    def test_filter_falls_back_to_largest_part(self):
        """
        Test retaining the largest exterior part when none meets the threshold
        """
        parts, geoms = self._geometries()
        result = _filter_on_exterior(
            geoms, condition=EliminateConditionOption.AREA,
            crs=CRS.from_epsg(3857), area_threshold=20.,
            percent_threshold=0.)
        assert result[0] == MultiPolygon([parts[2]])
    # End test_filter_falls_back_to_largest_part method

    def test_filter_without_multipart_geometry(self):
        """
        Test returning the input unchanged when it has multipart polygons
        with only one part.
        """
        geoms = array([MultiPolygon([
            Polygon([(0, 0), (0, 2), (2, 2), (2, 0)])])], dtype=object)
        result = _filter_on_exterior(
            geoms, condition=EliminateConditionOption.AREA,
            crs=CRS.from_epsg(3857), area_threshold=1.,
            percent_threshold=0.)
        assert result is geoms
    # End test_filter_without_multipart_geometry method
# End TestFilterOnExterior class


class TestDepartPolygons:
    """
    Test removing polygon interior parts
    """
    @staticmethod
    def _geometry():
        return Polygon([(0, 0), (0, 10), (10, 10), (10, 0)], holes=[
            [(1, 1), (1, 3), (3, 3), (3, 1)],
            [(5, 5), (5, 8), (8, 8), (8, 5)]])
    # End _geometry method

    @staticmethod
    def _expected_geometry(holes):
        return Polygon([(0, 0), (0, 10), (10, 10), (10, 0)], holes=holes)
    # End _expected_geometry method

    @mark.parametrize(
        'condition, area_threshold, percent_threshold', [
            (EliminateConditionOption.AREA, 6., 0.),
            (EliminateConditionOption.PERCENT, 0., 5.),
            (EliminateConditionOption.AREA_AND_PERCENT, 6., 8.),
            (EliminateConditionOption.AREA_OR_PERCENT, 10., 5.)])
    def test_depart_polygons_filters_interiors(
            self, condition, area_threshold, percent_threshold):
        """
        Test filtering interior parts using each eliminate condition
        """
        geometries = array([self._geometry()], dtype=object)
        result = depart_polygons(
            geometries, condition=condition, crs=CRS.from_epsg(3857),
            area_threshold=area_threshold,
            percent_threshold=percent_threshold)
        expected = self._expected_geometry([
            [(5, 5), (5, 8), (8, 8), (8, 5)]])
        assert result is geometries
        assert result[0] == expected
    # End test_depart_polygons_filters_interiors method

    def test_depart_polygons_removes_all_interiors(self):
        """
        Test removing every interior part
        """
        geometries = array([self._geometry()], dtype=object)
        result = depart_polygons(
            geometries, condition=EliminateConditionOption.AREA,
            crs=CRS.from_epsg(3857), area_threshold=10.,
            percent_threshold=0.)
        assert result[0] == self._expected_geometry([])
    # End test_depart_polygons_removes_all_interiors method

    def test_depart_polygons_keeps_all_interiors(self):
        """
        Test retaining every interior part
        """
        geom = self._geometry()
        geometries = array([geom], dtype=object)
        result = depart_polygons(
            geometries, condition=EliminateConditionOption.AREA,
            crs=CRS.from_epsg(3857), area_threshold=0.,
            percent_threshold=0.)
        assert result[0] is geom
    # End test_depart_polygons_keeps_all_interiors method

    def test_depart_polygons_without_interiors(self):
        """
        Test leaving polygons without interiors unchanged
        """
        geom = self._expected_geometry([])
        geometries = array([geom], dtype=object)
        result = depart_polygons(
            geometries, condition=EliminateConditionOption.AREA,
            crs=CRS.from_epsg(3857), area_threshold=10.,
            percent_threshold=0.)
        assert result is geometries
        assert result[0] is geom
    # End test_depart_polygons_without_interiors method

    def test_depart_polygons_preserves_polygons_without_interiors(self):
        """
        Test modifying polygons with interiors without changing other items
        """
        unchanged = self._expected_geometry([])
        geometries = array([unchanged, self._geometry()], dtype=object)
        result = depart_polygons(
            geometries, condition=EliminateConditionOption.AREA,
            crs=CRS.from_epsg(3857), area_threshold=6.,
            percent_threshold=0.)
        expected = self._expected_geometry([
            [(5, 5), (5, 8), (8, 8), (8, 5)]])
        assert result is geometries
        assert result[0] is unchanged
        assert result[1] == expected
    # End test_depart_polygons_preserves_polygons_without_interiors method
# End TestDepartPolygons class


class TestDepartMultipolygons:
    """
    Test removing parts from multipolygons
    """
    @staticmethod
    def _contained_geometry():
        return MultiPolygon([
            Polygon([(0, 0), (0, 2), (2, 2), (2, 0)]),
            Polygon([(10, 0), (10, 10), (20, 10), (20, 0)], holes=[
                [(12, 2), (12, 4), (14, 4), (14, 2)],
                [(15, 5), (15, 8), (18, 8), (18, 5)]])])
    # End _contained_geometry method

    def test_depart_multipolygons_filters_interiors_when_contained_only(self):
        """
        Test filtering contained parts without removing exterior parts
        """
        geom = self._contained_geometry()
        geometries = array([geom], dtype=object)
        result = depart_multipolygons(
            geometries, condition=EliminateConditionOption.AREA,
            crs=CRS.from_epsg(3857), area_threshold=5.,
            percent_threshold=0., contained_only=True)
        expected = MultiPolygon([
            Polygon([(0, 0), (0, 2), (2, 2), (2, 0)]),
            Polygon([(10, 0), (10, 10), (20, 10), (20, 0)], holes=[
                [(15, 5), (15, 8), (18, 8), (18, 5)]])])
        assert result is not geometries
        assert result[0] == expected
        assert geometries[0] is geom
    # End test_depart_multipolygons_filters_interiors_when_contained_only method

    def test_depart_multipolygons_filters_exteriors_and_interiors(self):
        """
        Test filtering exterior and contained parts
        """
        small = Polygon([(0, 0), (0, 2), (2, 2), (2, 0)])
        medium = Polygon([(10, 0), (10, 3), (13, 3), (13, 0)], holes=[
            [(11, 1), (11, 2), (12, 2), (12, 1)]])
        large = Polygon([(20, 0), (20, 4), (24, 4), (24, 0)], holes=[
            [(20.5, 0.5), (20.5, 3.5), (23.5, 3.5), (23.5, 0.5)]])
        geometries = array([MultiPolygon([small, medium, large])], dtype=object)
        result = depart_multipolygons(
            geometries, condition=EliminateConditionOption.AREA,
            crs=CRS.from_epsg(3857), area_threshold=8.,
            percent_threshold=0., contained_only=False)
        expected = MultiPolygon([
            Polygon([(10, 0), (10, 3), (13, 3), (13, 0)]),
            large])
        assert result[0] == expected
    # End test_depart_multipolygons_filters_exteriors_and_interiors method
# End TestDepartMultipolygons class


if __name__ == '__main__':  # pragma: no cover
    pass
