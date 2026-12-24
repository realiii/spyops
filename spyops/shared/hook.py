# -*- coding: utf-8 -*-
"""
Optional Hooks
"""


import sys
from traceback import StackSummary, TracebackException


def validation_excepthook(exc_type, exc_value, tb) -> None:
    """
    Strips out frames from validation decorators
    """
    formatted = TracebackException(exc_type, exc_value, tb)
    frames = [frame for frame in formatted.stack
              if not (frame.name == 'wrapper' and '/spyops/validation/' in
                      frame.filename.replace('\\', '/'))]
    formatted.stack = StackSummary.from_list(frames)
    sys.stderr.writelines(formatted.format())
# End validation_excepthook function


if __name__ == '__main__':  # pragma: no cover
    pass
