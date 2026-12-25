# -*- coding: utf-8 -*-
"""
Fishnet Geometry Tests
"""


from pytest import mark
from shapely import Point

from spyops.geometry.fish import fishnet_lines, fishnet_polygons

pytestmark = [mark.geometry]


def test_fishnet_cells_coordinates():
    """
    Test row-major fishnet cells and their corner coordinates.
    """
    geometries = fishnet_polygons(
       origin=Point(10, 20), x_vector=(1, 0.5), y_vector=(-0.25, 1),
       cell_width=2, cell_height=3, number_rows=2, number_columns=2)

    assert [list(geometry.exterior.coords) for geometry in geometries] == [
        [(10, 20), (12, 21), (11.25, 24), (9.25, 23), (10, 20)],
        [(12, 21), (14, 22), (13.25, 25), (11.25, 24), (12, 21)],
        [(9.25, 23), (11.25, 24), (10.5, 27), (8.5, 26), (9.25, 23)],
        [(11.25, 24), (13.25, 25), (12.5, 28), (10.5, 27), (11.25, 24)],
    ]
# End test_fishnet_cells_coordinates function


def test_fishnet_lines_coordinates():
    """
    Test horizontal-first fishnet lines and their endpoint coordinates.
    """
    geometries = fishnet_lines(
        origin=Point(10, 20), x_vector=(1, 0.5), y_vector=(-0.25, 1),
        cell_width=2, cell_height=3, number_rows=2, number_columns=2)

    assert [list(geometry.coords) for geometry in geometries] == [
        [(10, 20), (14, 22)],
        [(9.25, 23), (13.25, 25)],
        [(8.5, 26), (12.5, 28)],
        [(10, 20), (8.5, 26)],
        [(12, 21), (10.5, 27)],
        [(14, 22), (12.5, 28)],
    ]
# End test_fishnet_lines_coordinates function


if __name__ == '__main__':  # pragma: no cover
    pass
