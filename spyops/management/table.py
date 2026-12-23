# -*- coding: utf-8 -*-
"""
Data Management for Tables
"""


from typing import TYPE_CHECKING

from spyops.environment import ANALYSIS_SETTINGS
from spyops.shared.constant import EMPTY
from spyops.shared.element import copy_element
from spyops.shared.hint import ELEMENT, FIELDS, GPKG
from spyops.shared.util import make_valid_table_name
from spyops.validation import (
    validate_geopackage, validate_overwrite_source, validate_result,
    validate_source_element, validate_source_table, validate_target_table)


if TYPE_CHECKING:  # pragma: no cover
    from fudgeo import Table


__all__ = [
    'copy_rows',
    'create_table',
    'delete_rows',
    'get_count',
    'truncate_table',
]


@validate_result()
@validate_source_table()
@validate_target_table()
@validate_overwrite_source()
def copy_rows(source: 'Table', target: 'Table', *,
              where_clause: str = '') -> 'Table':
    """
    Copy Rows

    Copy rows from a table using a where clause (optional) and write results
    to a target table.
    """
    # noinspection bad-return
    return copy_element(source=source, target=target, where_clause=where_clause)
# End copy_rows function


@validate_geopackage()
def create_table(geopackage: GPKG, name: str, *, fields: FIELDS = (),
                 description: str = '') -> 'Table':
    """
    Create Table

    Create a new table in a geopackage with specified fields and
    optional description.
    """
    overwrite = ANALYSIS_SETTINGS.overwrite
    name = make_valid_table_name(name, prefix='tbl')
    return geopackage.create_table(
        name, fields=fields, description=description, overwrite=overwrite)
# End create_table function


@validate_result()
@validate_source_element(has_content=False)
def delete_rows(source: ELEMENT, *, where_clause: str = '') -> ELEMENT:
    """
    Delete rows from a Table or Feature Class

    Deletes rows from a table or feature class using a where clause (optional).
    """
    source.delete(where_clause=where_clause)
    return source
# End delete_rows function


@validate_result()
@validate_source_element(has_content=False)
def get_count(source: ELEMENT, *, where_clause: str = '') -> int:
    """
    Get Count

    Number of rows in a table or feature class
    """
    if not where_clause:
        return len(source)
    # noinspection bad-context-manager
    with source.geopackage.connection as cin:
        cursor = cin.execute(f"""
            SELECT COUNT(1) as CNT
            FROM {source.escaped_name} 
            WHERE {where_clause}
        """)
    count, = cursor.fetchone()
    return count
# End get_count function


@validate_source_element(has_content=False)
def truncate_table(source: ELEMENT) -> ELEMENT:
    """
    Truncate a Table or Feature Class

    Deletes all rows from a table or feature class.
    """
    source.delete(where_clause=EMPTY)
    return source
# End truncate_table function


if __name__ == '__main__':  # pragma: no cover
    pass
