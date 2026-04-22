"""Repository abstractions."""

from app.repositories.app_config import AppConfigRepository, build_app_config_repository

__all__ = ["AppConfigRepository", "build_app_config_repository"]
