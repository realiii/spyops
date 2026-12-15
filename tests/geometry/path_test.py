# -*- coding: utf-8 -*-
"""
Tests for Geodetic Path Calculations
"""

from math import pi
from warnings import catch_warnings, simplefilter

from numpy import (
    arccos, array, clip, cross, zeros, sqrt, cos, sin, isfinite, radians,
    unwrap, diff, arctan2)
from numpy.linalg import norm
from pytest import mark, approx
from pyproj import CRS, Geod, Transformer
from shapely import LineString, MultiLineString, MultiPolygon, Polygon

from spyops.crs.constant import WGS84
from spyops.geometry.path import (
    GEOMETRY_PATH_INVERSE, _angle_at_distance, _angles_at_distances,
    _get_arc_length, _get_arc_lengths, densify_linestrings,
    densify_multi_linestrings, densify_polygons, densify_multi_polygons,
    estimate_count, geodesic_fwd, geodesic_inv, loxodrome_inv, loxodrome_fwd,
    great_elliptic_inv, great_elliptic_fwd, normal_section_inv,
    normal_section_fwd, planar_fwd)
from spyops.crs.util import isometric_latitude
from spyops.shared.enumeration import GeodeticPathOption
from spyops.shared.exception import GeodeticPathWarning


pytestmark = [mark.geometry]


class TestEstimateCount:
    """
    Test count estimation
    """

    @mark.parametrize(('distance', 'expected'), [
        (120_000, 2),
        (111_319.49079327357, 2),
        (60_000, 3),
        (50_000, 4),
    ])
    def test_estimate_count(self, distance, expected):
        """
        Test estimated count for exact and partial distance intervals
        """
        count = estimate_count(WGS84.get_geod(), distance, lon1=0, lat1=0,
                               lon2=1, lat2=0)
        assert count == expected
    # End test_estimate_count method
# End TestEstimateCount class


class TestPlanarForward:
    """
    Test planar forward coordinate calculation
    """
    @mark.parametrize(('azimuth', 'expected'), [
        (0, ((10, 10), (10, 15))),
        (90, ((10, 10), (15, 10))),
        (180, ((10, 10), (10, 5))),
        (270, ((10, 10), (5, 10))),
        (45, ((10, 10),
              (10 + 5 / sqrt(2), 10 + 5 / sqrt(2)))),
    ])
    def test_endpoint(self, azimuth, expected):
        """
        Test endpoint calculation at cardinal and oblique azimuths
        """
        crs = CRS(3395)
        points = planar_fwd(crs, x=10, y=10, azimuth=azimuth, distance=5)
        assert points.shape == (2, 2)
        assert approx(points) == expected
    # End test_endpoint method

    @mark.parametrize('count', [0, 1, 2])
    def test_count_at_or_below_two_returns_endpoints(self, count):
        """
        Test counts at or below two return only the endpoints
        """
        crs = CRS(3395)
        points = planar_fwd(crs, x=200, y=10, azimuth=0, distance=8, count=count)
        assert points.shape == (2, 2)
        assert approx(points) == ((200, 10), (200, 18))
    # End test_count_at_or_below_two_returns_endpoints method

    def test_intermediate_points(self):
        """
        Test count includes equally spaced planar intermediate points
        """
        crs = CRS(3395)
        points = planar_fwd(crs, x=200, y=10, azimuth=0, distance=8, count=5)
        assert points.shape == (5, 2)
        assert approx(points) == (
            (200, 10), (200, 12), (200, 14), (200, 16), (200, 18))
    # End test_intermediate_points method
# End TestPlanarForward class


class TestLoxodromeInverse:
    """
    Test Loxodrome (Rhumb Line) Inverse
    """
    def test_oblique(self):
        """
        Test oblique

        Point	Fraction	Latitude	Longitude	Cumulative Distance
        Start   0.00	    10.0000° N	10.0000° E	0.00 nm
        WP1     0.17 (1/6)	18.3333° N	19.2077° E	732.37 nm
        WP2     0.33 (2/6)	26.6667° N	28.8728° E	1,464.73 nm
        WP3     0.50 (3/6)	35.0000° N	39.2754° E	2,197.10 nm
        WP4     0.67 (4/6)	43.3333° N	50.8025° E	2,929.47 nm
        WP5     0.83 (5/6)	51.6667° N	64.0436° E	3,661.84 nm
        End     1.00	    60.0000° N	80.0000° E	4,394.20 nm
        """
        count = 7
        lon1 = 10
        lat1 = 10
        lon2 = 80
        lat2 = 60
        points = loxodrome_inv(WGS84.get_geod(), lon1=lon1, lat1=lat1,
                               lon2=lon2, lat2=lat2, count=count)
        assert points[0].tolist() == [lon1, lat1]
        assert points[-1].tolist() == [lon2, lat2]
        eccentricity = sqrt(WGS84.get_geod().es)
        slopes = [(lon - lon1) / (isometric_latitude(lat, eccentricity) -
                                  isometric_latitude(lat1, eccentricity))
                  for lon, lat in points[1:]]
        assert approx([slopes[0]] * (count - 1)) == slopes
        geod = Geod(ellps='WGS84')
        distances = [geod.inv(0, lat1, 0, lat)[2] for _, lat in points]
        assert approx(distances, abs=1e-6) == [
            distances[-1] * i / (count - 1) for i in range(count)]
    # End test_oblique method

    @mark.parametrize(('start', 'end', 'expected'), [
        ((170, 20), (-170, 20), (-180, 20)),
        ((-170, 20), (170, 20), (-180, 20)),
        ((0, 0), (180, 0), (-90, 0)),
        ((25, -40), (25, 40), (25, 0)),
        ((25, 10), (25, 10), (25, 10)),
    ])
    def test_special_routes(self, start, end, expected):
        """
        Test special routes
        """
        lon1, lat1 = start
        lon2, lat2 = end
        value = loxodrome_inv(WGS84.get_geod(), lon1=lon1, lat1=lat1,
                              lon2=lon2, lat2=lat2, count=3)[1]
        assert approx(value) == expected
    # End test_special_routes method

    def test_two_endpoints(self):
        """
        Test two endpoints
        """
        expected = [[-180, 10], [-180, 20]]
        assert loxodrome_inv(WGS84.get_geod(), lon1=180, lat1=10,
                             lon2=-180, lat2=20, count=0).tolist() == expected
        assert loxodrome_inv(WGS84.get_geod(), lon1=180, lat1=10,
                             lon2=-180, lat2=20, count=2).tolist() == expected
    # End test_two_endpoints method

    @mark.parametrize(('lat1', 'lat2'), [
        (70, -50), (-85, 85), (89, 89.9), (45, 45.000000001),
    ])
    def test_meridian_spacing(self, lat1, lat2):
        """
        Test meridian spacing
        """
        count = 5
        points = loxodrome_inv(WGS84.get_geod(), lon1=0, lat1=lat1,
                               lon2=0, lat2=lat2, count=count)
        geod = Geod(ellps='WGS84')
        distances = [geod.inv(0, lat1, 0, lat)[2] for _, lat in points]
        assert approx(distances, abs=1e-6) == [
            distances[-1] * i / (count - 1) for i in range(count)]
    # End test_meridian_spacing method
# End TestLoxodromeInverse class


class TestLoxodromeForward:
    """
    Test Loxodrome (Rhumb Line) Forward
    """
    def test_oblique(self):
        """
        Test equally spaced points along an oblique loxodrome
        """
        count = 5
        lon1, lat1 = 10, 10
        azi1, distance = 45, 1_000_000
        geod = WGS84.get_geod()
        points = loxodrome_fwd(
            geod, lon1=lon1, lat1=lat1, azi1=azi1,
            distance=distance, count=count)
        assert points[0].tolist() == [lon1, lat1]
        meridian_distances = [
            geod.inv(0, lat1, 0, lat)[2] for _, lat in points]
        assert meridian_distances == approx([
            distance * cos(radians(azi1)) * i / (count - 1)
            for i in range(count)], abs=1e-6)
        eccentricity = sqrt(geod.es)
        slopes = [
            radians(lon - lon1) /
            (isometric_latitude(lat, eccentricity) -
             isometric_latitude(lat1, eccentricity))
            for lon, lat in points[1:]]
        assert slopes == approx([1] * (count - 1))
    # End test_oblique method

    def test_east_west(self):
        """
        Test due-east travel along a parallel
        """
        lat1 = 30
        distance = 400_000
        points = loxodrome_fwd(
            WGS84.get_geod(), lon1=0, lat1=lat1, azi1=90,
            distance=distance, count=5)
        prime_vertical = WGS84.get_geod().a / sqrt(
            1 - WGS84.get_geod().es * sin(radians(lat1)) ** 2)
        parallel_distance = radians(points[-1, 0]) * prime_vertical * cos(
            radians(lat1))
        assert points[:, 1].tolist() == [lat1] * 5
        assert parallel_distance == approx(distance)
    # End test_east_west method

    def test_two_endpoints(self):
        """
        Test that counts of two or less return only the endpoints
        """
        points = loxodrome_fwd(
            WGS84.get_geod(), lon1=10, lat1=20, azi1=45,
            distance=100_000, count=0)
        assert points.shape == (2, 2)
        assert points[0].tolist() == [10, 20]
    # End test_two_endpoints method
# End TestLoxodromeForward class


class TestGeodesicInverse:
    """
    Test Geodesic Inverse
    """
    def test_oblique(self):
        """
        Test oblique
        """
        count = 7
        lon1, lat1 = 10, 10
        lon2, lat2 = 80, 60
        geod = WGS84.get_geod()
        points = geodesic_inv(geod, lon1=lon1, lat1=lat1,
                              lon2=lon2, lat2=lat2, count=count)
        assert points[0].tolist() == [lon1, lat1]
        assert points[-1].tolist() == [lon2, lat2]
        distances = [geod.inv(lon1, lat1, lon, lat)[2]
                     for lon, lat in points]
        assert distances == approx(
            [distances[-1] * i / (count - 1) for i in range(count)],
            abs=1e-6)
        azimuths = [geod.inv(lon1, lat1, lon, lat)[0]
                    for lon, lat in points[1:]]
        assert approx(azimuths) == [azimuths[0]] * (count - 1)
    # End test_oblique method

    def test_two_endpoints(self):
        """
        Test two endpoints
        """
        expected = [[-180, 10], [-180, 20]]
        assert geodesic_inv(WGS84.get_geod(), lon1=180, lat1=10,
                            lon2=-180, lat2=20, count=0).tolist() == expected
        assert geodesic_inv(WGS84.get_geod(), lon1=180, lat1=10,
                            lon2=-180, lat2=20, count=2).tolist() == expected
    # End test_two_endpoints method
# End TestGeodesicInverse class


class TestGreatEllipticInverse:
    """
    Test Great Elliptic Path Inverse
    """
    def test_oblique(self):
        """
        Test Oblique
        """
        count = 7
        lon1, lat1 = 10, 20
        lon2, lat2 = 120, 60
        geod = WGS84.get_geod()
        points = great_elliptic_inv(geod, lon1=lon1, lat1=lat1,
                                    lon2=lon2, lat2=lat2, count=count)
        assert points[0].tolist() == [lon1, lat1]
        assert points[-1].tolist() == [lon2, lat2]

        transformer = Transformer.from_crs(4979, 4978, always_xy=True)
        xyz = array([transformer.transform(lon, lat, 0) for lon, lat in points])
        plane_normal = cross(xyz[0], xyz[-1])
        plane_normal /= norm(plane_normal)
        assert xyz @ plane_normal == approx(zeros(count), abs=1e-7)

        directions = xyz / norm(xyz, axis=1)[:, None]
        cosines = (directions[:-1] * directions[1:]).sum(axis=1)
        angles = arccos(clip(cosines, -1, 1))
        assert approx(angles, abs=1e-14) == [angles[0]] * (count - 1)
    # End test_oblique method

    def test_count(self):
        """
        Test default count
        """
        points = great_elliptic_inv(WGS84.get_geod(), lon1=10, lat1=20,
                                    lon2=120, lat2=60, count=5)
        assert points.shape == (5, 2)
    # End test_count method

    @mark.parametrize(('start', 'end', 'expected'), [
        ((170, 0), (-170, 0), (-180, 0)),
        ((25, -40), (25, 40), (25, 0)),
        ((25, 10), (25, 10), (25, 10)),
    ])
    def test_special_routes(self, start, end, expected):
        """
        Test special routes
        """
        lon1, lat1 = start
        lon2, lat2 = end
        points = great_elliptic_inv(WGS84.get_geod(), lon1=lon1, lat1=lat1,
                                    lon2=lon2, lat2=lat2, count=3)
        assert approx(points[1]) == expected
    # End test_special_routes method

    def test_antipodal_endpoints(self):
        """
        Test antipodal endpoints
        """
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            great_elliptic_inv(WGS84.get_geod(), lon1=0, lat1=0,
                               lon2=180, lat2=0, count=3)
            assert len(ws) == 1
            w, = ws
            assert issubclass(w.category, GeodeticPathWarning)
    # End test_antipodal_endpoints method
# End TestGreatEllipticInverse class


class TestGeodesicForward:
    """
    Test Geodesic Forward
    """
    def test_oblique(self):
        """
        Test that points are equally spaced along the geodesic.
        """
        count = 101
        lon1, lat1 = 10, 20
        azi1, distance = 45, 1_000_000
        geod = WGS84.get_geod()
        points = geodesic_fwd(
            geod, lon1=lon1, lat1=lat1, azi1=azi1,
            distance=distance, count=count)

        assert points[0] == approx([lon1, lat1])
        initial_azimuth, _, _ = geod.inv(
            lon1, lat1, points[1, 0], points[1, 1])
        assert initial_azimuth == approx(azi1, abs=0.01)
        _, _, segment_distances = geod.inv(
            points[:-1, 0], points[:-1, 1], points[1:, 0], points[1:, 1])
        assert approx([distance / (count - 1)] *
                      (count - 1), abs=1e-3) == segment_distances
    # End test_oblique method

    def test_two_endpoints(self):
        """
        Test that counts of two or less return the path endpoints.
        """
        geod = WGS84.get_geod()
        points = geodesic_fwd(
            geod, lon1=10, lat1=20, azi1=45, distance=100_000, count=0)
        assert points.shape == (2, 2)
        assert points[0].tolist() == [10, 20]
        assert approx(geodesic_fwd(geod, lon1=10, lat1=20, azi1=45,
                                   distance=100_000, count=3)[-1]) == points[-1]
    # End test_two_endpoints method
# End TestGeodesicForward class


class TestArcLength:
    """
    Test ellipse arc length calculation
    """
    @mark.parametrize(('axis_a', 'axis_b', 'start', 'end', 'expected'), [
        (5., 5., .2, 2.4, 11.),
        (5., 5., 2.4, .2, -11.),
        (0., 0., 1., 1., 0.),
        (0., 1., 0., radians(90), 1.),
    ])
    def test_arc_length(self, axis_a, axis_b, start, end, expected):
        """
        Test circle and elliptical intervals, including signed and empty arcs
        """
        assert _get_arc_length(axis_a, axis_b, start, end) == approx(expected)
    # End test_arc_length method

    def test_arc_lengths(self):
        """
        Test array arc lengths match the scalar calculations.
        """
        starts = array([.2, 2.4, 1., -.5])
        ends = array([2.4, .2, 1., 4.8])
        expected = array([
            _get_arc_length(5., 3., start, end)
            for start, end in zip(starts, ends)])
        assert _get_arc_lengths(5., 3., starts, ends) == approx(expected)
        assert _get_arc_lengths(
            5., 5., array([.2, 2.4, 1.]), array([2.4, .2, 1.])) == approx(
                [11., -11., 0.])
        assert _get_arc_lengths(5., 3., array([]), array([])).shape == (0,)
    # End test_arc_lengths method
# End TestArcLength class


class TestAnglesAtDistances:
    """
    Test ellipse angles at travelled distances
    """
    @mark.parametrize('direction', [1., -1.])
    def test_array_matches_scalar(self, direction):
        """
        Test array calculations match scalar calculations for wrapped values
        """
        axis_a, axis_b, start_angle = 5., 3., .4
        circumference = abs(_get_arc_length(
            axis_a, axis_b, start_angle, start_angle + 2 * pi))
        travelled = array([
            0., 1e-12, .7, circumference, circumference + .7,
            -circumference - .4, 30.])
        expected = array([_angle_at_distance(
            axis_a, axis_b, start_angle, direction, distance)
            for distance in travelled])

        angles = _angles_at_distances(
            axis_a, axis_b, start_angle, direction, travelled)

        assert angles.shape == travelled.shape
        assert angles == approx(expected)
    # End test_array_matches_scalar method

    def test_empty(self):
        """
        Test empty travelled arrays return empty angle arrays
        """
        angles = _angles_at_distances(
            5., 3., .4, 1., array([], dtype=float))
        assert angles.shape == (0,)
    # End test_empty method

    def test_only_active_distances_are_integrated(self, monkeypatch):
        """
        Test that distances with no remainder are excluded from integration
        """
        integrated_sizes = []

        def track_arc_lengths(axis_a, axis_b, start, end):
            integrated_sizes.append(array(end).size)
            return _get_arc_lengths(axis_a, axis_b, start, end)

        monkeypatch.setattr(
            'spyops.geometry.path._get_arc_lengths', track_arc_lengths)
        axis_a, axis_b, start_angle = 5., 3., .4
        circumference = abs(_get_arc_length(
            axis_a, axis_b, start_angle, start_angle + 2 * pi))
        travelled = array([0., .7, circumference])

        angles = _angles_at_distances(
            axis_a, axis_b, start_angle, 1., travelled)

        assert angles == approx([
            start_angle,
            _angle_at_distance(axis_a, axis_b, start_angle, 1., .7),
            start_angle])
        assert integrated_sizes
        assert set(integrated_sizes) == {1}
    # End test_only_active_distances_are_integrated method
# End TestAnglesAtDistances class


class TestGreatEllipticForward:
    """
    Test Great Elliptic Path Forward
    """
    def test_oblique(self):
        """
        Test that points follow the great ellipse and are equally spaced.
        """
        count = 101
        lon1, lat1 = 10, 20
        azi1, distance = 45, 1_000_000
        geod = WGS84.get_geod()
        points = great_elliptic_fwd(
            geod, lon1=lon1, lat1=lat1, azi1=azi1,
            distance=distance, count=count)

        assert points[0].tolist() == [lon1, lat1]
        transformer = Transformer.from_crs(4979, 4978, always_xy=True)
        xyz = array([transformer.transform(lon, lat, 0) for lon, lat in points])
        initial = xyz[0]
        lon_rad, lat_rad = radians((lon1, lat1))
        azi_rad = radians(azi1)
        tangent = array([
            -cos(azi_rad) * sin(lat_rad) * cos(lon_rad) -
            sin(azi_rad) * sin(lon_rad),
            -cos(azi_rad) * sin(lat_rad) * sin(lon_rad) +
            sin(azi_rad) * cos(lon_rad),
            cos(azi_rad) * cos(lat_rad)])
        plane_normal = cross(initial, tangent)
        plane_normal /= norm(plane_normal)
        assert xyz @ plane_normal == approx(zeros(count), abs=1e-3)

        initial_azimuth, _, _ = geod.inv(
            lon1, lat1, points[1, 0], points[1, 1])
        assert initial_azimuth == approx(azi1, abs=0.01)
        _, _, segment_distances = geod.inv(
            points[:-1, 0], points[:-1, 1], points[1:, 0], points[1:, 1])
        assert approx([distance / (count - 1)] *
                      (count - 1), abs=1e-3) == segment_distances
    # End test_oblique method

    def test_two_endpoints(self):
        """
        Test that counts of two or less return the path endpoints.
        """
        geod = WGS84.get_geod()
        points = great_elliptic_fwd(
            geod, lon1=10, lat1=20, azi1=45, distance=100_000, count=0)
        assert points.shape == (2, 2)
        assert points[0].tolist() == [10, 20]
        assert approx(great_elliptic_fwd(
            geod, lon1=10, lat1=20, azi1=45,
            distance=100_000, count=3)[-1]) == points[-1]
    # End test_two_endpoints method
# End TestGreatEllipticForward class


class TestNormalSectionInverse:
    """
    Test Normal Section Inverse
    """
    def test_oblique(self):
        """
        Test oblique
        """
        (lon1, lat1), (lon2, lat2) = (10, 20), (120, 60)
        geod = WGS84.get_geod()
        points = normal_section_inv(geod, lon1=lon1, lat1=lat1, lon2=lon2,
                                    lat2=lat2, count=7)
        assert points[0].tolist() == [lon1, lat1]
        assert points[-1].tolist() == [lon2, lat2]
        transformer = Transformer.from_crs(4979, 4978, always_xy=True)
        xyz = array(
            [transformer.transform(lon, lat, 0) for lon, lat in points])
        lon, lat = radians((lon1, lat1))
        normal = array([cos(lat) * cos(lon), cos(lat) * sin(lon), sin(lat)])
        plane_normal = cross(normal, xyz[-1] - xyz[0])
        plane_normal /= norm(plane_normal)
        assert approx(zeros(7), abs=1e-7) == (xyz - xyz[0]) @ plane_normal
    # End test oblique method

    def test_meridian(self):
        """
        Test meridian
        """
        geod = WGS84.get_geod()
        points = normal_section_inv(
            geod=geod, lon1=0, lat1=20, lon2=0, lat2=80, count=7)
        transformer = Transformer.from_crs(4979, 4978, always_xy=True)
        xyz = array(
            [transformer.transform(lon, lat, 0) for lon, lat in points])
        semi_major_axis = geod.a
        semi_minor_axis = semi_major_axis * (1 - 1 / 298.257223563)
        angles = unwrap(
            arctan2(xyz[:, 2] / semi_minor_axis, xyz[:, 0] / semi_major_axis))
        angle_steps = diff(angles)
        assert approx([angle_steps[0]] * 6, abs=1e-12) == angle_steps
    # End test meridian method

    @mark.parametrize(('start', 'end', 'expected'), [
        ((170, 0), (-170, 0), (-180, 0)),
        ((0, 0), (90, 0), (45, 0)),
        ((25, -40), (25, 40), (25, 0)),
        ((25, 10), (25, 10), (25, 10)),
    ])
    def test_special_routes(self, start, end, expected):
        """
        Test special routes
        """
        lon1, lat1 = start
        lon2, lat2 = end
        geod = WGS84.get_geod()
        assert normal_section_inv(geod, lon1=lon1, lat1=lat1, lon2=lon2, lat2=lat2,
                                  count=3)[1] == approx(expected)
    # End test special routes method

    def test_endpoints_and_polar_routes(self):
        """
        Test endpoints and polar routes
        """
        geod = WGS84.get_geod()
        assert normal_section_inv(geod, lon1=180, lat1=10, lon2=-180, lat2=10,
                                  count=3).tolist() == [[-180, 10], [-180, 10]]
        assert normal_section_inv(geod, lon1=0, lat1=90, lon2=90, lat2=0,
                                  count=2).tolist() == [[0, 90], [90, 0]]
        polar_points = normal_section_inv(geod, lon1=0, lat1=90, lon2=90, lat2=0,
                                          count=5)
        assert all(isfinite(point).all() for point in polar_points)
        assert normal_section_inv(geod, lon1=0, lat1=0, lon2=1, lat2=1,
                                  count=2).tolist() == [[0, 0], [1, 1]]
    # End test_endpoints_and_polar_routes method
# End TestNormalSectionInverse class


class TestNormalSectionForward:
    """
    Test Normal Section Path Forward
    """
    def test_oblique(self):
        """
        Test that points follow the normal section and are equally spaced.
        """
        count = 101
        lon1, lat1 = 10, 20
        azi1, distance = 45, 1_000_000
        geod = WGS84.get_geod()
        points = normal_section_fwd(
            geod, lon1=lon1, lat1=lat1, azi1=azi1,
            distance=distance, count=count)

        assert points[0].tolist() == [lon1, lat1]
        transformer = Transformer.from_crs(4979, 4978, always_xy=True)
        xyz = array([transformer.transform(lon, lat, 0) for lon, lat in points])
        lon_rad, lat_rad = radians((lon1, lat1))
        azi_rad = radians(azi1)
        normal = array([
            cos(lat_rad) * cos(lon_rad),
            cos(lat_rad) * sin(lon_rad),
            sin(lat_rad)])
        tangent = array([
            -cos(azi_rad) * sin(lat_rad) * cos(lon_rad) -
            sin(azi_rad) * sin(lon_rad),
            -cos(azi_rad) * sin(lat_rad) * sin(lon_rad) +
            sin(azi_rad) * cos(lon_rad),
            cos(azi_rad) * cos(lat_rad)])
        plane_normal = cross(normal, tangent)
        plane_normal /= norm(plane_normal)
        assert (xyz - xyz[0]) @ plane_normal == approx(zeros(count), abs=1e-7)

        initial_azimuth, _, _ = geod.inv(
            lon1, lat1, points[1, 0], points[1, 1])
        assert initial_azimuth == approx(azi1, abs=0.01)
        _, _, segment_distances = geod.inv(
            points[:-1, 0], points[:-1, 1], points[1:, 0], points[1:, 1])
        assert approx([distance / (count - 1)] *
                      (count - 1), abs=1e-3) == segment_distances
    # End test_oblique method

    def test_two_endpoints(self):
        """
        Test that counts of two or less return the path endpoints.
        """
        geod = WGS84.get_geod()
        points = normal_section_fwd(
            geod, lon1=10, lat1=20, azi1=45, distance=100_000, count=0)
        assert points.shape == (2, 2)
        assert points[0].tolist() == [10, 20]
        assert approx(normal_section_fwd(
            geod, lon1=10, lat1=20, azi1=45,
            distance=100_000, count=3)[-1]) == points[-1]
    # End test_two_endpoints method
# End TestNormalSectionForward class


class TestGeodeticPath:
    """
    Test Geodetic Path Options
    """
    @mark.parametrize(('path_option', 'expected'), [
        (GeodeticPathOption.GEODESIC, [
            [-95.3414423, 29.9844333],
            [-83.56006581426982, 37.50831855773324],
            [-69.43367980334332, 43.608010654852556],
            [-52.7519, 47.6186],
        ]),
        (GeodeticPathOption.GREAT_ELLIPTIC, [
            [-95.3414423, 29.9844333],
            [-83.55003176434636, 37.5043353908275],
            [-69.42396972883417, 43.602371550055295],
            [-52.7519, 47.6186],
        ]),
        (GeodeticPathOption.GREAT_CIRCLE, [
            [-95.3414423, 29.9844333],
            [-83.55003176434636, 37.5043353908275],
            [-69.42396972883417, 43.602371550055295],
            [-52.7519, 47.6186],
        ]),
        (GeodeticPathOption.LOXODROME, [
            [-95.3414423, 29.9844333],
            [-82.26642048174926, 35.86832408236427],
            [-68.18455800064555, 41.7464656646759],
            [-52.7519, 47.6186],
        ]),
        (GeodeticPathOption.RHUMB_LINE, [
            [-95.3414423, 29.9844333],
            [-82.26642048174926, 35.86832408236427],
            [-68.18455800064555, 41.7464656646759],
            [-52.7519, 47.6186],
        ]),
        (GeodeticPathOption.NORMAL_SECTION, [
            [-95.3414423, 29.9844333],
            [-83.56349232911467, 37.50449788146275],
            [-69.43759711628968, 43.60454056764621],
            [-52.7519, 47.6186],
        ]),
    ])
    def test_iah_to_yyt(self, path_option, expected):
        """
        Test each geodetic path option from IAH to YYT
        """
        points = GEOMETRY_PATH_INVERSE[path_option](
            WGS84.get_geod(), lon1=-95.3414423, lat1=29.9844333,
            lon2=-52.7519, lat2=47.6186, count=4)
        assert approx(array(expected), abs=1e-6) == points
    # End test_iah_to_yyt method
# End TestGeodeticPath class


class TestDensify:
    """
    Test densification of geometry arrays
    """
    @mark.parametrize(('path_option', 'midpoint'), [
        (GeodeticPathOption.GEODESIC, [-76.8193434, 40.7751002]),
        (GeodeticPathOption.GREAT_ELLIPTIC, [-76.8080698, 40.7697099]),
        (GeodeticPathOption.GREAT_CIRCLE, [-76.8080698, 40.7697099]),
        (GeodeticPathOption.LOXODROME, [-75.3702710, 38.8081355]),
        (GeodeticPathOption.RHUMB_LINE, [-75.3702710, 38.8081355]),
        (GeodeticPathOption.NORMAL_SECTION, [-76.8234579, 40.7709697]),
    ])
    def test_linestring(self, path_option, midpoint):
        """
        Test densification of LineStrings
        """
        iah = -95.3414423, 29.9844333
        yyt = -52.7519, 47.6186
        geoms = array([LineString([iah, yyt])], dtype=object)
        densified = densify_linestrings(
            geoms, geod=WGS84.get_geod(), distance=3_000_000,
            path_option=path_option)
        assert len(densified) == 1
        coords = array(densified[0].coords)
        assert len(coords) == 3
        assert approx(array(midpoint), abs=1e-6) == coords[1]
    # End test_linestring method

    @mark.parametrize(('path_option', 'midpoint'), [
        (GeodeticPathOption.GEODESIC, [-76.8193434, 40.7751002]),
        (GeodeticPathOption.GREAT_ELLIPTIC, [-76.8080698, 40.7697099]),
        (GeodeticPathOption.GREAT_CIRCLE, [-76.8080698, 40.7697099]),
        (GeodeticPathOption.LOXODROME, [-75.3702710, 38.8081355]),
        (GeodeticPathOption.RHUMB_LINE, [-75.3702710, 38.8081355]),
        (GeodeticPathOption.NORMAL_SECTION, [-76.8234579, 40.7709697]),
    ])
    def test_multi_linestring(self, path_option, midpoint):
        """
        Test densification of MultiLineStrings
        """
        iah = -95.3414423, 29.9844333
        yyt = -52.7519, 47.6186
        geom = MultiLineString([[iah, yyt]])
        densified = densify_multi_linestrings(
            array([geom], dtype=object), geod=WGS84.get_geod(),
            distance=3_000_000, path_option=path_option)
        assert len(densified) == 1
        assert len(densified[0].geoms) == 1
        coords = array(densified[0].geoms[0].coords)
        assert len(coords) == 3
        assert approx(coords[1], abs=1e-6) == array(midpoint)
    # End test_multi_linestring method

    @mark.parametrize('path_option', list(GeodeticPathOption))
    def test_polygon(self, path_option):
        """
        Test densification preserves polygon shells and holes
        """
        shell = [(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)]
        hole = [(0.2, 0.2), (0.8, 0.2), (0.8, 0.8), (0.2, 0.8),
                (0.2, 0.2)]
        densified = densify_polygons(
            array([Polygon(shell, [hole])], dtype=object),
            geod=WGS84.get_geod(), distance=60_000,
            path_option=path_option)
        polygon = densified[0]
        assert len(densified) == 1
        assert len(polygon.exterior.coords) > len(shell)
        assert len(polygon.interiors) == 1
        assert len(polygon.interiors[0].coords) > len(hole)
        assert polygon.exterior.coords[0] == polygon.exterior.coords[-1]
    # End test_polygon method

    @mark.parametrize('path_option', list(GeodeticPathOption))
    def test_multi_polygon(self, path_option):
        """
        Test densification preserves all MultiPolygon components
        """
        first = Polygon([(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)])
        second = Polygon([(2, 0), (3, 0), (3, 1), (2, 1), (2, 0)])
        densified = densify_multi_polygons(
            array([MultiPolygon([first, second])], dtype=object),
            geod=WGS84.get_geod(), distance=60_000, path_option=path_option)
        multi_polygon = densified[0]
        assert len(densified) == 1
        assert len(multi_polygon.geoms) == 2
        assert all(len(polygon.exterior.coords) > 5
                   for polygon in multi_polygon.geoms)
    # End test_multi_polygon method

    @mark.parametrize('densify', [
        densify_linestrings,
        densify_multi_linestrings,
        densify_polygons,
        densify_multi_polygons])
    def test_empty(self, densify):
        """
        Test empty geometry arrays are returned unchanged
        """
        geoms = array([], dtype=object)
        assert densify(
            geoms, geod=WGS84.get_geod(), distance=60_000,
            path_option=GeodeticPathOption.GEODESIC) is geoms
    # End test_empty method
# End TestDensify class


if __name__ == '__main__':  # pragma: no cover
    pass
