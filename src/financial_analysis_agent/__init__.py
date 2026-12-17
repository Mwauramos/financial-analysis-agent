"""SEC-backed financial analysis for public companies."""

from .api import analyze_companies
from .cli import write_analysis

__version__ = "0.1.0"

__all__ = ["analyze_companies", "write_analysis", "__version__"]
