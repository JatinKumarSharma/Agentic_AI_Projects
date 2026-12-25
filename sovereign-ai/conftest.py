"""Pytest configuration.

On Windows this sandbox maps a 0o700 directory mode to an ACL that denies
later access, so pytest's own temp dirs are unreadable. Create temp dirs with
the default mode and use a fresh temp root instead.
"""

import os
import sys
import tempfile

if sys.platform == "win32":
    _orig_mkdir = os.mkdir

    def _mkdir(path, mode=0o777, *args, **kwargs):
        return _orig_mkdir(path, 0o777, *args, **kwargs)

    os.mkdir = _mkdir
    _root = os.path.join(tempfile.gettempdir(), "pytest-temp-root")
    os.makedirs(_root, exist_ok=True)
    os.environ.setdefault("PYTEST_DEBUG_TEMPROOT", _root)
