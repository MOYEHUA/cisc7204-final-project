"""Hotel booking exploratory analysis — shared computation package.

This package holds the single implementation of data loading, eligibility
rules, metric calculations and audit reporting that the CLI, the notebook and
the Dash application are all expected to call.  Importing it never starts a
server and never writes files; only :func:`hotel_analysis.pipeline.run` writes
output.
"""

from __future__ import annotations

__version__ = "0.1.0"
__all__ = ["__version__"]
