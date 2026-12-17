"""SEC-backed financial analysis for public companies."""

from .api import analyze_companies
from .cli import write_analysis
from .families import analyze_company, analyze_metric_family, compare_companies, metric_family

__version__ = "0.1.0"

__all__ = ["analyze_companies", "analyze_company", "analyze_metric_family", "compare_companies", "metric_family", "write_analysis", "__version__"]
