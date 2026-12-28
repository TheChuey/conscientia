"""Interface of the builder launcher. It has no routes.

Public API: ``builder`` (``server.py`` calls its ``start()`` and ``stop()``).
"""
from __future__ import annotations

from builder_launcher.logic_builder_launcher import builder

__all__ = ["builder"]
