"""server-log-analyzer: summarize web server access logs and view them in a dashboard."""
from .analyzer import analyze_file, summarize
from .parser import LogEntry, ParseResult, parse_file, parse_line, parse_lines

__all__ = [
    "LogEntry",
    "ParseResult",
    "analyze_file",
    "parse_file",
    "parse_line",
    "parse_lines",
    "summarize",
]
__version__ = "1.0.0"
