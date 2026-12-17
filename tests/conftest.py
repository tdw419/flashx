"""Make the src/ tree importable for the test suite (stdlib-only repo).

conftest.py sits in tests/, so the src/ tree is one level UP from here.
"""

import os
import sys

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_REPO_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
