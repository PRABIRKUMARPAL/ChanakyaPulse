"""Compatibility import for the canonical backend settings module.

Keep this module for older imports while ensuring every service uses one
Pydantic settings instance and one set of environment defaults.
"""
from backend.config.settings import DEVELOPMENT_SECRET, Settings, settings

__all__ = ["DEVELOPMENT_SECRET", "Settings", "settings"]
