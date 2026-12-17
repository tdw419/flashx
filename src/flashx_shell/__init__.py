"""flashx_shell — GTK4 editor shell skeleton (rung004, render-only).

The shell decision and layout numbers come from docs/SHELL_PROBE.md
(probe-measured docked grid). This package is import-safe without gi:
surface.py is pure Python; app.py guards its gi import.
"""

from flashx_shell.surface import surface_html

__all__ = ["surface_html"]
