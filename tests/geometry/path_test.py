# -*- coding: utf-8 -*-
"""
Tests for Geodetic Path Calculations
"""

from warnings import catch_warnings, simplefilter

from numpy import (
    arccos, array, clip, cross, zeros, sqrt, cos, sin, isfinite, radians,
    unwrap, diff, arctan2)
from numpy.linalg import norm
from pytest import mark, approx
from pyproj import Geod, Transformer

from spyops.crs.constant import WGS84
from spyops.geometry.path import (
    GEODETIC_PATH, estimate_count, geodesic, loxodrome, great_elliptic,
    normal_section)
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


class TestLoxodrome:
    """
    Test Loxodrome (Rhumb Line)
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
        points = loxodrome(WGS84.get_geod(), lon1=lon1, lat1=lat1,
                           lon2=lon2, lat2=lat2, count=count)
        assert points[0].tolist() == [lon1, lat1]
        assert points[-1].tolist() == [lon2, lat2]
        eccentricity = sqrt(WGS84.get_geod().es)
        slopes = [(lon - lon1) / (isometric_latitude(lat, eccentricity) -
                                  isometric_latitude(lat1, eccentricity))
                  for lon, lat in points[1:]]
        assert slopes == approx([slopes[0]] * (count - 1))
        geod = Geod(ellps='WGS84')
        distances = [geod.inv(0, lat1, 0, lat)[2] for _, lat in points]
        assert distances == approx(
            [distances[-1] * i / (count - 1) for i in range(count)], abs=1e-6)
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
        assert loxodrome(WGS84.get_geod(), lon1=lon1, lat1=lat1,
                         lon2=lon2, lat2=lat2, count=3)[1] == approx(expected)
    # End test_special_routes method

    def test_two_endpoints(self):
        """
        Test two endpoints
        """
        expected = [[180, 10], [-180, 20]]
        assert loxodrome(WGS84.get_geod(), lon1=180, lat1=10,
                         lon2=-180, lat2=20, count=0).tolist() == expected
        assert loxodrome(WGS84.get_geod(), lon1=180, lat1=10,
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
        points = loxodrome(WGS84.get_geod(), lon1=0, lat1=lat1,
                           lon2=0, lat2=lat2, count=count)
        geod = Geod(ellps='WGS84')
        distances = [geod.inv(0, lat1, 0, lat)[2] for _, lat in points]
        assert distances == approx([distances[-1] * i / (count - 1)
                                    for i in range(count)], abs=1e-6)
    # End test_meridian_spacing method
# End TestLoxodrome class


class TestGeodesic:
    """
    Test Geodesic
    """
    def test_oblique(self):
        """
        Test oblique
        """
        count = 7
        lon1, lat1 = 10, 10
        lon2, lat2 = 80, 60
        geod = WGS84.get_geod()
        points = geodesic(geod, lon1=lon1, lat1=lat1,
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
        assert azimuths == approx([azimuths[0]] * (count - 1))
    # End test_oblique method

    def test_two_endpoints(self):
        """
        Test two endpoints
        """
        expected = [[180, 10], [-180, 20]]
        assert geodesic(WGS84.get_geod(), lon1=180, lat1=10,
                        lon2=-180, lat2=20, count=0).tolist() == expected
        assert geodesic(WGS84.get_geod(), lon1=180, lat1=10,
                        lon2=-180, lat2=20, count=2).tolist() == expected
    # End test_two_endpoints method
# End TestGeodesic class


class TestGreatElliptic:
    """
    Test Great Elliptic Path
    """
    def test_oblique(self):
        """
        Test Oblique
        """
        count = 7
        lon1, lat1 = 10, 20
        lon2, lat2 = 120, 60
        geod = WGS84.get_geod()
        points = great_elliptic(geod, lon1=lon1, lat1=lat1,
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
        assert angles == approx([angles[0]] * (count - 1), abs=1e-14)
    # End test_oblique method

    def test_count(self):
        """
        Test default count
        """
        points = great_elliptic(WGS84.get_geod(), lon1=10, lat1=20,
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
        points = great_elliptic(WGS84.get_geod(), lon1=lon1, lat1=lat1,
                                lon2=lon2, lat2=lat2, count=3)
        assert points[1] == approx(expected)
    # End test_special_routes method

    def test_antipodal_endpoints(self):
        """
        Test antipodal endpoints
        """
        with catch_warnings(record=True) as ws:
            simplefilter('always')
            great_elliptic(WGS84.get_geod(), lon1=0, lat1=0,
                           lon2=180, lat2=0, count=3)
            assert len(ws) == 1
            w, = ws
            assert issubclass(w.category, GeodeticPathWarning)
    # End test_antipodal_endpoints method
# End TestGreatElliptic class


class TestNormalSection:
    """
    Test Normal Section
    """
    def test_oblique(self):
        """
        Test oblique
        """
        (lon1, lat1), (lon2, lat2) = (10, 20), (120, 60)
        geod = WGS84.get_geod()
        points = normal_section(geod, lon1=lon1, lat1=lat1, lon2=lon2,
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
        assert (xyz - xyz[0]) @ plane_normal == approx(zeros(7), abs=1e-7)
    # End test oblique method

    def test_meridian(self):
        """
        Test meridian
        """
        geod = WGS84.get_geod()
        points = normal_section(
            geod=geod, lon1=0, lat1=20, lon2=0, lat2=80, count=7)
        transformer = Transformer.from_crs(4979, 4978, always_xy=True)
        xyz = array(
            [transformer.transform(lon, lat, 0) for lon, lat in points])
        semi_major_axis = geod.a
        semi_minor_axis = semi_major_axis * (1 - 1 / 298.257223563)
        angles = unwrap(
            arctan2(xyz[:, 2] / semi_minor_axis, xyz[:, 0] / semi_major_axis))
        angle_steps = diff(angles)
        assert angle_steps == approx([angle_steps[0]] * 6, abs=1e-12)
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
        assert normal_section(geod, lon1=lon1, lat1=lat1, lon2=lon2, lat2=lat2,
                              count=3)[1] == approx(expected)
    # End test special routes method

    def test_endpoints_and_polar_routes(self):
        """
        Test endpoints and polar routes
        """
        geod = WGS84.get_geod()
        assert normal_section(geod, lon1=180, lat1=10, lon2=-180, lat2=10,
                              count=3).tolist() == [[180, 10], [-180, 10]]
        assert normal_section(geod, lon1=0, lat1=90, lon2=90, lat2=0,
                              count=2).tolist() == [[0, 90], [90, 0]]
        polar_points = normal_section(geod, lon1=0, lat1=90, lon2=90, lat2=0,
                                      count=5)
        assert all(isfinite(point).all() for point in polar_points)
        assert normal_section(geod, lon1=0, lat1=0, lon2=1, lat2=1,
                              count=2).tolist() == [[0, 0], [1, 1]]
    # End test_endpoints_and_polar_routes method
# End TestNormalSection class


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
        points = GEODETIC_PATH[path_option](
            WGS84.get_geod(), lon1=-95.3414423, lat1=29.9844333,
            lon2=-52.7519, lat2=47.6186, count=4)
        assert points == approx(array(expected), abs=1e-6)
    # End test_iah_to_yyt method
# End TestGeodeticPath class


if __name__ == '__main__':  # pragma: no cover
    pass
