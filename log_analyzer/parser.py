"""Parse Apache/Nginx "combined" access log lines into structured entries.

Expected line format (Nginx/Apache combined format, plus an optional
response time in seconds at the end, e.g. Nginx's $request_time):

    203.0.113.7 - - [07/Dec/2026:14:03:11 +0900] "GET /api/products?page=2 HTTP/1.1" 200 1532 "-" "Mozilla/5.0" 0.084

The referrer/user-agent pair and the response time are optional, so plain
"common log format" lines are accepted too.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, List, Optional, Union

LOG_PATTERN = re.compile(
    r'^(?P<ip>\S+) \S+ (?P<user>\S+) '
    r'\[(?P<time>[^\]]+)\] '
    r'"(?P<method>[A-Z]+) (?P<path>\S+) (?P<protocol>[^"]+)" '
    r'(?P<status>\d{3}) (?P<size>\d+|-)'
    r'(?: "(?P<referrer>[^"]*)" "(?P<user_agent>[^"]*)")?'
    r'(?: (?P<response_time>\d+(?:\.\d+)?))?$'
)

TIME_FORMAT = "%d/%b/%Y:%H:%M:%S %z"


@dataclass(frozen=True)
class LogEntry:
    """One parsed request from the access log."""

    ip: str
    timestamp: datetime
    method: str
    path: str
    protocol: str
    status: int
    size: int
    referrer: str
    user_agent: str
    response_time: Optional[float]  # seconds, None if the line has no timing

    @property
    def endpoint(self) -> str:
        """The path without its query string: /products?page=2 -> /products."""
        return self.path.split("?", 1)[0]

    @property
    def status_class(self) -> str:
        """Status family such as '2xx' or '5xx'."""
        return f"{self.status // 100}xx"


@dataclass
class ParseResult:
    """Everything parse_lines() found in a log."""

    entries: List[LogEntry]
    total_lines: int  # non-empty lines read
    malformed_lines: List[int]  # 1-based line numbers that did not match


def parse_line(line: str) -> Optional[LogEntry]:
    """Parse one log line. Returns None if the line is not a valid entry."""
    match = LOG_PATTERN.match(line.strip())
    if match is None:
        return None

    fields = match.groupdict()
    try:
        timestamp = datetime.strptime(fields["time"], TIME_FORMAT)
    except ValueError:
        return None

    response_time = fields["response_time"]
    return LogEntry(
        ip=fields["ip"],
        timestamp=timestamp,
        method=fields["method"],
        path=fields["path"],
        protocol=fields["protocol"],
        status=int(fields["status"]),
        size=0 if fields["size"] == "-" else int(fields["size"]),
        referrer=fields["referrer"] or "-",
        user_agent=fields["user_agent"] or "-",
        response_time=float(response_time) if response_time else None,
    )


def parse_lines(lines: Iterable[str]) -> ParseResult:
    """Parse many lines, keeping track of the ones that could not be read."""
    entries: List[LogEntry] = []
    malformed: List[int] = []
    total = 0

    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        total += 1
        entry = parse_line(line)
        if entry is None:
            malformed.append(number)
        else:
            entries.append(entry)

    return ParseResult(entries=entries, total_lines=total, malformed_lines=malformed)


def parse_file(path: Union[str, Path]) -> ParseResult:
    """Parse a log file from disk."""
    with open(path, encoding="utf-8", errors="replace") as handle:
        return parse_lines(handle)
