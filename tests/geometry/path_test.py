# -*- coding: utf-8 -*-
"""
Tests for Geodetic Path Calculations
"""

from math import sqrt
from warnings import catch_warnings, simplefilter

from numpy import arccos, array, clip, cross, zeros
from numpy.linalg import norm
from pytest import mark, approx
from pyproj import Geod, Transformer

from spyops.crs.constant import WGS84
from spyops.geometry.path import loxodrome, _iso_latitude, great_elliptic
from spyops.shared.exception import GeodeticPathWarning

pytestmark = [mark.geometry]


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
        slopes = [(lon - lon1) / (_iso_latitude(lat, eccentricity) -
                                  _iso_latitude(lat1, eccentricity))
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


if __name__ == '__main__':  # pragma: no cover
    pass
