"""Version installée du paquet."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("jsonschema-to-autolisp")
except PackageNotFoundError:  # pragma: no cover - source tree non installé
    __version__ = "0.1.0"
