# -*- coding: utf-8 -*-
"""
Field
"""


from fudgeo import FeatureClass, Field
from fudgeo.constant import COMMA_SPACE, SHAPELY
from fudgeo.enumeration import FieldType, OnInvalid, ShapeType

from spyops.shared.enumeration import FieldCompareOption
from spyops.shared.hint import ELEMENT, FIELDS, FLEX_FIELDS, NAMES
from spyops.shared.util import make_unique_name, safe_float, safe_int


GEOM_TYPE_POINTS: NAMES = ShapeType.point, ShapeType.multi_point
GEOM_TYPE_LINES: NAMES = ShapeType.linestring, ShapeType.multi_linestring
GEOM_TYPE_POLYGONS: NAMES = ShapeType.polygon, ShapeType.multi_polygon
GEOM_TYPE_MULTI: NAMES = (ShapeType.multi_point,
                          ShapeType.multi_linestring,
                          ShapeType.multi_polygon)


ALIAS_TYPE_LUT: dict[tuple[str, ...], str] = {
    (FieldType.boolean.casefold(),): FieldType.boolean,
    (FieldType.blob.casefold(),): FieldType.blob,
    (FieldType.tinyint.casefold(),): FieldType.tinyint,
    (FieldType.smallint.casefold(),): FieldType.smallint,
    (FieldType.mediumint.casefold(),): FieldType.mediumint,
    ('char', 'varchar', 'tinytext', FieldType.text.casefold(), 'mediumtext',
     'longtext', 'nchar', 'nvarchar', 'clob'): FieldType.text,
    ('numeric', 'decimal', FieldType.real.casefold()): FieldType.real,
    (FieldType.double.casefold(), 'double precision'): FieldType.double,
    (FieldType.float.casefold(),): FieldType.float,
    (FieldType.date.casefold(),): FieldType.date,
    (FieldType.datetime.casefold(),): FieldType.datetime,
    ('time', FieldType.timestamp.casefold()): FieldType.timestamp,
    ('int', FieldType.integer.casefold(), 'bigint', 'int2',
     'int4', 'int8'): FieldType.integer,
}
TYPE_ALIAS_LUT: dict[str, tuple[str, ...]] = {
    v: k for k, v in ALIAS_TYPE_LUT.items()}


DATES: NAMES = FieldType.date, FieldType.datetime, FieldType.timestamp
INTEGERS: NAMES = (FieldType.tinyint, FieldType.smallint,
                   FieldType.mediumint, FieldType.integer)
REALS: NAMES = FieldType.float, FieldType.double, FieldType.real
TEXTS: NAMES = FieldType.text,
NUMBERS: NAMES = (*INTEGERS, *REALS)
TEXT_AND_INTEGERS: NAMES = (*TEXTS, *INTEGERS)
TEXT_AND_NUMBERS: NAMES = (*TEXTS, *NUMBERS)
TEXT_AND_REALS: NAMES = (*TEXTS, *REALS)


COMPATIBILITY_LUT: dict[str, list[str] | tuple[str, ...]] = {
    FieldType.blob: (FieldType.blob,),
    FieldType.boolean: (FieldType.boolean, *TEXT_AND_NUMBERS),
    FieldType.date: (*TEXTS, *DATES),
    FieldType.datetime: (FieldType.datetime, FieldType.timestamp, *TEXTS),
    FieldType.double: TEXT_AND_REALS,
    FieldType.float: TEXT_AND_REALS,
    FieldType.integer: TEXT_AND_NUMBERS,
    FieldType.mediumint: TEXT_AND_NUMBERS,
    FieldType.real: TEXT_AND_REALS,
    FieldType.smallint: TEXT_AND_NUMBERS,
    FieldType.text: TEXTS,
    FieldType.timestamp: (FieldType.timestamp, FieldType.datetime, *TEXTS),
    FieldType.tinyint: TEXT_AND_NUMBERS,
}


VALUE: Field = Field('VALUE', data_type=FieldType.real)
FREQUENCY: Field = Field('FREQUENCY', data_type=FieldType.integer)
ORIG_FID: Field = Field(
    'ORIG_FID', data_type=FieldType.integer,
    alias='Original Feature Identifier')
ORIG_NAME: Field = Field(
    'ORIG_NAME', data_type=FieldType.text,
    alias='Original Feature Class Name')
REPEAT_FID: Field = Field(
    'REPEAT_FID', data_type=FieldType.integer,
    alias='Repeat Feature Identifier')
ORIG_SEQ: Field = Field(
    'ORIG_SEQ', data_type=FieldType.integer, alias='Original Sequence Number')
SEQ_NUM: Field = Field(
    'SEQ_NUM', data_type=FieldType.integer, alias='Sequence Number')
PREV_NUM: Field = Field(
    'PREV_NUM', data_type=FieldType.integer, alias='Previous Sequence Number')
NEXT_NUM: Field = Field(
    'NEXT_NUM', data_type=FieldType.integer, alias='Next Sequence Number')
ALONG: Field = Field(
    'ALONG', data_type=FieldType.real, alias='Length Along Line')
BEGIN_ALONG: Field = Field(
    'BEGIN_ALONG', data_type=FieldType.real,
    alias='Beginning Length Along Line')
END_ALONG: Field = Field(
    'END_ALONG', data_type=FieldType.real, alias='Ending Length Along Line')
ORIENTATION: Field = Field('ORIENTATION', data_type=FieldType.real)


NEAR_FID: Field = Field(
    'NEAR_FID', data_type=FieldType.integer, alias='Near Feature Identifier')
NEAR_DIST: Field = Field(
    'NEAR_DIST', data_type=FieldType.real, alias='Distance to Near Feature')
NEAR_FC: Field = Field(
    'NEAR_FC', data_type=FieldType.text, alias='Near Feature Class')
NEAR_RANK: Field = Field(
    'NEAR_RANK', data_type=FieldType.integer, alias='Rank of Near Feature')
FROM_X: Field = Field(
    'FROM_X', data_type=FieldType.real, alias='X Coordinate of Origin Feature')
FROM_Y: Field = Field(
    'FROM_Y', data_type=FieldType.real, alias='Y Coordinate of Origin Feature')
NEAR_X: Field = Field(
    'NEAR_X', data_type=FieldType.real, alias='X Coordinate of Near Feature')
NEAR_Y: Field = Field(
    'NEAR_Y', data_type=FieldType.real, alias='Y Coordinate of Near Feature')
NEAR_ANGLE: Field = Field(
    'NEAR_ANGLE', data_type=FieldType.real, alias='Angle to Near Feature')


MBG_WIDTH: Field = Field(
    'MBG_WIDTH', data_type=FieldType.real,
    alias='Width of Minimum Bounding Geometry')
MBG_LENGTH: Field = Field(
    'MBG_LENGTH', data_type=FieldType.real,
    alias='Length of Minimum Bounding Geometry')
MBG_ORIENTATION: Field = Field(
    'MBG_ORIENTATION', data_type=FieldType.real,
    alias='Orientation of Minimum Bounding Geometry')

REASON: Field = Field(
    'REASON', data_type=FieldType.text, alias='Geometry Check Reason')

POINT_X: Field = Field(
    'POINT_X', data_type=FieldType.real, alias='X Coordinate')
POINT_Y: Field = Field(
    'POINT_Y', data_type=FieldType.real, alias='Y Coordinate')
POINT_Z: Field = Field(
    'POINT_Z', data_type=FieldType.real, alias='Z Coordinate')
POINT_M: Field = Field(
    'POINT_M', data_type=FieldType.real, alias='M Coordinate')
FIELD_NAME: Field = Field(
    'FIELD_NAME', data_type=FieldType.text, alias='Field Name')
FIELD_ALIAS: Field = Field(
    'FIELD_ALIAS', data_type=FieldType.text, alias='Alias')
FIELD_TYPE: Field = Field(
    'FIELD_TYPE', data_type=FieldType.text, alias='Field Type')

MIN_X: Field = Field('minx', data_type=FieldType.real)
MIN_Y: Field = Field('miny', data_type=FieldType.real)
MAX_X: Field = Field('maxx', data_type=FieldType.real)
MAX_Y: Field = Field('maxy', data_type=FieldType.real)


NAME: Field = Field('NAME', data_type=FieldType.text)
DESCRIPTION: Field = Field('DESCRIPTION', data_type=FieldType.text)
TYPE: Field = Field('TYPE', data_type=FieldType.text)
COMMENT: Field = Field('COMMENT', data_type=FieldType.text)
SYMBOL: Field = Field('SYMBOL', data_type=FieldType.text)
ELEVATION: Field = Field('ELEVATION', data_type=FieldType.real)
DT: Field = Field('DT', data_type=FieldType.datetime)


FEAT_COUNT: Field = Field(
    'FEAT_COUNT', data_type=FieldType.integer, alias='Feature Count')
FC_COUNT: Field = Field(
    'FC_COUNT', data_type=FieldType.integer, alias='Feature Class Count')
OVERLAP_FID: Field = Field(
    'OVERLAP_FID', data_type=FieldType.integer,
    alias='Overlap Feature Identifier')


GNSS_POSITION_SOURCE_TYPE_FIELD: Field = Field(
    'GNSS_POSITIONSOURCETYPE', data_type=FieldType.text,
    alias='Position Source Type')
GNSS_FIX_TYPE_FIELD: Field = Field(
    'GNSS_FIXTYPE', data_type=FieldType.text, alias='Fix Type')
GNSS_NUM_SATS_FIELD: Field = Field(
    'GNSS_NUMSATS', data_type=FieldType.integer, alias='Number of Satellites')
GNSS_WORST_FIX_TYPE_FIELD: Field = Field(
    'GNSS_WORST_FIXTYPE', data_type=FieldType.text, alias='Worst Fix Type')


GNSS_COMMON_FIELDS: FIELDS = (
    GNSS_POSITION_SOURCE_TYPE_FIELD,
    Field('GNSS_RECEIVER', data_type=FieldType.text, alias='Receiver Name'),
    Field('GNSS_LATITUDE', data_type=FieldType.real, alias='Latitude'),
    Field('GNSS_LONGITUDE', data_type=FieldType.real, alias='Longitude'),
    Field('GNSS_ALTITUDE', data_type=FieldType.real, alias='Altitude'),
    Field('GNSS_H_RMS', data_type=FieldType.real,
          alias='Horizontal Accuracy (m)'),
    Field('GNSS_V_RMS', data_type=FieldType.real,
          alias='Vertical Accuracy (m)'),
    Field('GNSS_FIXDATETIME', data_type=FieldType.datetime, alias='Fix Time'),
    GNSS_FIX_TYPE_FIELD,
    Field('GNSS_CORRECTIONAGE', data_type=FieldType.real,
          alias='Correction Age'),
    Field('GNSS_STATIONID', data_type=FieldType.integer, alias='Station ID'),
    GNSS_NUM_SATS_FIELD,
    Field('GNSS_PDOP', data_type=FieldType.real, alias='PDOP'),
    Field('GNSS_HDOP', data_type=FieldType.real, alias='HDOP'),
    Field('GNSS_VDOP', data_type=FieldType.real, alias='VDOP'),
    Field('GNSS_DIRECTION', data_type=FieldType.real,
          alias='Direction of travel (°)'),
    Field('GNSS_SPEED', data_type=FieldType.real, alias='Speed (km/h)'),
    Field('SNSR_AZIMUTH', data_type=FieldType.real,
          alias='Compass reading (°)'),
    Field('GNSS_AVG_H_RMS', data_type=FieldType.real,
          alias='Average Horizontal Accuracy (m)'),
    Field('GNSS_AVG_V_RMS', data_type=FieldType.real,
          alias='Average Vertical Accuracy (m)'),
    Field('GNSS_AVG_POSITIONS', data_type=FieldType.integer,
          alias='Averaged Positions'),
    Field('GNSS_H_STDDEV', data_type=FieldType.real,
          alias='Standard Deviation (m)'),
)
GNSS_POLY_LINE_FIELDS: FIELDS = (
    Field('GNSS_AVG_H_RMS', data_type=FieldType.real,
          alias='Average Horizontal Accuracy (m)'),
    Field('GNSS_AVG_V_RMS', data_type=FieldType.real,
          alias='Average Vertical Accuracy (m)'),
    Field('GNSS_WORST_H_RMS', data_type=FieldType.real,
          alias='Worst Horizontal Accuracy (m)'),
    Field('GNSS_WORST_V_RMS', data_type=FieldType.real,
          alias='Worst Vertical Accuracy (m)'),
    GNSS_WORST_FIX_TYPE_FIELD,
    Field('GNSS_MANUAL_LOCATIONS', data_type=FieldType.integer,
          alias='Number of Manual Locations'),
)


def validate_fields(element: ELEMENT, fields: FLEX_FIELDS,
                    exclude_geometry: bool = True,
                    exclude_primary: bool = True) -> FIELDS:
    """
    Validate Fields
    """
    keepers = []
    visited = set()
    field_lookup = {f.name.casefold(): f for f in element.fields}
    if not isinstance(fields, (list, tuple)):
        # noinspection bad-argument-type
        fields = fields,
    for f in fields:
        if not isinstance(f, (Field, str)):
            # noinspection unreachable-code
            continue
        # noinspection unresolved-references
        name = getattr(f, 'name', f).casefold()
        if name in visited:
            continue
        visited.add(name)
        field = field_lookup.get(name)
        if field is None:
            continue
        keepers.append(field)
    return exclude_special(
        element, fields=keepers, exclude_primary=exclude_primary,
        exclude_geometry=exclude_geometry)
# End validate_fields function


def exclude_special(element: ELEMENT, fields: list[Field],
                    exclude_primary: bool = True,
                    exclude_geometry: bool = True) -> list[Field]:
    """
    Exclude Special Fields
    """
    if exclude_primary:
        if key := element.primary_key_field:
            key_name = key.name.casefold()
            fields = [f for f in fields if f.name.casefold() != key_name]
    if exclude_geometry and isinstance(element, FeatureClass):
        if geom := element.geometry_column_name:
            geom_name = geom.casefold()
            fields = [f for f in fields if f.name.casefold() != geom_name]
    return fields
# End exclude_special function


def make_field_names(fields: FIELDS) -> str:
    """
    Make Field Names
    """
    return COMMA_SPACE.join(f.escaped_name for f in fields)
# End make_field_names function


def make_fields_nullable(fields: FIELDS, in_place: bool = True) -> FIELDS:
    """
    Make Fields Nullable, change is made in place by default
    """
    if not in_place:
        return [clone_field(f, name=f.name, allow_null=True) for f in fields]
    for field in fields:
        field.is_nullable = True
    return fields
# End make_fields_nullable function


def add_orig_fid(element: ELEMENT) -> FIELDS:
    """
    Add Original FID
    """
    key = ORIG_FID.name.casefold()
    fields = list(validate_fields(element, fields=element.fields))
    names = [f.name.casefold() for f in fields]
    if key not in names:
        return ORIG_FID, *fields
    index = names.index(key)
    field, = make_unique_fields([ORIG_FID, *fields], others=[fields[index]])
    fields[index] = field
    return ORIG_FID, *fields
# End add_orig_fid function


def add_key_fields(fields: list[Field], key_fields: FIELDS) -> FIELDS:
    """
    Add Key Fields
    """
    keys = [f.name.casefold() for f in key_fields]
    names = [f.name.casefold() for f in fields]
    if not any(key in names for key in keys):
        return *key_fields, *fields
    for key, fld in zip(keys, key_fields):
        if key not in names:
            continue
        index = names.index(key)
        fld, = make_unique_fields([fld, *fields], others=[fields[index]])
        fields[index] = fld
    return *key_fields, *fields
# End add_key_fields function


def get_geometry_column_name(feature_class: FeatureClass, *,
                             include_geom_type: bool = False,
                             as_shapely: bool = False,
                             on_invalid: OnInvalid = OnInvalid.raise_) -> str:
    """
    Get Geometry Column Name
    """
    name = feature_class.geometry_column_name
    if not include_geom_type:
        return name
    geometry_type = feature_class.geometry_type
    if as_shapely:
        geometry_type = f'{SHAPELY}{geometry_type}{on_invalid.title()}'
    return f'{name} "[{geometry_type}]"'
# End get_geometry_column_name function


def common_fields(a: ELEMENT, b: ELEMENT, *, option: FieldCompareOption = (
                          FieldCompareOption.SIMPLE)) -> FIELDS:
    """
    Fields in common between elements, check done based on name and type.
    Options for STRICT (name and type must be exactly the same), SIMPLE (name
    and simplified type must be the same), or COMPATIBLE (name is the same and
    the simplified data type handled such that lossless conversion may occur).
    """
    a_fields = exclude_special(a, fields=a.fields)
    b_fields = exclude_special(b, fields=b.fields)
    # NOTE this means that we only have primary key and / or geometry fields
    if not a_fields or not b_fields:  # pragma: no cover
        return []
    if option == FieldCompareOption.STRICT:
        a_lookup = {(f.name.casefold(), f.data_type): f for f in a_fields}
        b_lookup = {(f.name.casefold(), f.data_type): f for f in b_fields}
    elif option == FieldCompareOption.SIMPLE:
        a_lookup = _field_name_type(a_fields)
        b_lookup = _field_name_type(b_fields)
    else:
        a_lookup = _field_name_type(a_fields, use_compatible=True)
        b_lookup = _field_name_type(b_fields, use_compatible=True)
    shared = [key for key in a_lookup if key in b_lookup]
    return [a_lookup[name, data_type] for name, data_type in shared]
# End common_fields function


def _field_name_type(fields: FIELDS, use_compatible: bool = False) \
        -> dict[tuple[str, str], Field] | dict[tuple[str, tuple[str, ...]], Field]:
    """
    Translate Fields to a comparable lookup, rationalize data type
    """
    lookup = {}
    for field in fields:
        data_type = simplify_type(field)
        if use_compatible:
            data_type = tuple(COMPATIBILITY_LUT.get(data_type, (data_type,)))
        lookup[field.name.casefold(), data_type] = field
    return lookup
# End _field_name_type function


def simplify_type(field: Field) -> str:
    """
    Simplify Data Type to SQLite / fudgeo expected Data Type
    """
    data_type = field.data_type.casefold()
    dt = FieldType.datetime
    if data_type.startswith(dt.casefold()):
        return dt
    return next((type_ for aliases, type_ in ALIAS_TYPE_LUT.items()
                 if data_type.startswith(aliases)), field.data_type)
# End simplify_type function


def filter_by_data_type(fields: FIELDS, data_types: NAMES) -> FIELDS:
    """
    Filter by Data Type
    """
    return [fld for fld in fields if simplify_type(fld) in data_types]
# End filter_by_data_type function


def clone_field(field: Field, name: str, allow_null: bool = False) -> Field:
    """
    Clone Field
    """
    if allow_null:
        is_nullable = True
    else:
        is_nullable = field.is_nullable
    return Field(name=name, data_type=field.data_type, size=field.size,
                 is_nullable=is_nullable, default=field.default,
                 alias=field.alias, comment=field.comment)
# End clone_field method


def make_unique_fields(base: FIELDS, others: FIELDS) -> FIELDS:
    """
    Make Unique Fields
    """
    names = {f.name.casefold() for f in base}
    return [clone_field(f, name=make_unique_name(f.name, names=names))
            for f in others]
# End make_unique_fields function


def find_field_data_type(field_names: NAMES, data: dict[str, list],
                         str_source: bool) -> NAMES:
    """
    Find Field Data Types for each column
    """
    if not field_names:
        return ()
    if not data:
        return tuple(FieldType.text for _ in field_names)
    # noinspection bad-argument-type
    return tuple(_guess_data_type(data.get(name), str_source=str_source)
                 for name in field_names)
# End find_field_data_type function


def _guess_data_type(values: list, str_source: bool) -> str:
    """
    Guess the underlying data type values or from string data that needs to be
    inspected as being numeric.
    """
    default = FieldType.text
    if not values:  # pragma: no cover
        return default
    if str_source:
        int_count = [safe_int(v, strict=True) is not None
                     for v in values].count(True)
        float_count = [safe_float(v) is not None for v in values].count(True)
    else:
        types = [type(v) for v in values if isinstance(v, (int, float))]
        int_count = types.count(int)
        float_count = types.count(float)
    if max(int_count, float_count) < (len(values) * 0.7):
        return default
    if float_count >= int_count:
        return FieldType.real
    elif float_count < int_count:
        return FieldType.integer
    else:
        return default
# End _guess_data_type function


if __name__ == '__main__':  # pragma: no cover
    pass
