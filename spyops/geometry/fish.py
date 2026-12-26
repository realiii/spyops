# -*- coding: utf-8 -*-
"""
Fishnet Geometry Functions
"""


from typing import TYPE_CHECKING

from numpy import (
    arange, column_stack, concatenate, full_like, repeat, stack, tile,
    zeros_like)
from shapely import Point, linestrings, polygons

from spyops.shared.hint import POINT

if TYPE_CHECKING:  # pragma: no cover
    from numpy import ndarray


def fishnet_polygons(*, origin: Point | POINT,
                     x_vector: tuple[float, float],
                     y_vector: tuple[float, float],
                     cell_width: float, cell_height: float,
                     number_rows: int, number_columns: int) -> 'ndarray':
    """
    Create Fishnet Polygon Cells
    """
    columns = tile(arange(number_columns), number_rows) * cell_width
    rows = repeat(arange(number_rows), number_columns) * cell_height
    local_x = column_stack((columns, columns + cell_width,
                            columns + cell_width, columns))
    local_y = column_stack((rows, rows, rows + cell_height,
                            rows + cell_height))
    x_coordinates = (origin.x + local_x * x_vector[0] + local_y * y_vector[0])
    y_coordinates = (origin.y + local_x * x_vector[1] + local_y * y_vector[1])
    # noinspection bad-return
    return polygons(stack((x_coordinates, y_coordinates), axis=-1))
# End fishnet_polygons function


def fishnet_lines(*, origin: Point | POINT,
                  x_vector: tuple[float, float],
                  y_vector: tuple[float, float],
                  cell_width: float, cell_height: float,
                  number_rows: int, number_columns: int) -> 'ndarray':
    """
    Create Fishnet Lines along the Fishnet Axes
    """
    rows = arange(number_rows + 1) * cell_height
    columns = arange(number_columns + 1) * cell_width
    horizontal_x = column_stack((
        zeros_like(rows),
        full_like(rows, fill_value=number_columns * cell_width)))
    horizontal_y = column_stack((rows, rows))
    vertical_x = column_stack((columns, columns))
    vertical_y = column_stack((
        zeros_like(columns),
        full_like(columns, fill_value=number_rows * cell_height)))
    local_x = concatenate((horizontal_x, vertical_x))
    local_y = concatenate((horizontal_y, vertical_y))
    x_coordinates = (origin.x + local_x * x_vector[0] + local_y * y_vector[0])
    y_coordinates = (origin.y + local_x * x_vector[1] + local_y * y_vector[1])
    # noinspection bad-return
    return linestrings(stack((x_coordinates, y_coordinates), axis=-1))
if __name__ == '__main__':  # pragma: no cover
    pass
