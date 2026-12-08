"""Turn parsed log entries into a summary dictionary (JSON-friendly)."""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean
from typing import Dict, List, Optional, Sequence, Union

from .parser import LogEntry, ParseResult, parse_file

STATUS_CLASSES = ("2xx", "3xx", "4xx", "5xx")

# Above this many hours of data the timeline is grouped by day instead of hour.
MAX_HOURLY_SPAN_HOURS = 72

# An endpoint needs at least this many timed requests to count as "slow".
MIN_SAMPLES_FOR_LATENCY = 5


def percentile(values: Sequence[float], pct: float) -> Optional[float]:
    """Linear-interpolated percentile (same method as numpy's default)."""
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * pct / 100
    lower, upper = math.floor(position), math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * weight


def _ms(seconds: Optional[float]) -> Optional[float]:
    return None if seconds is None else round(seconds * 1000, 1)


def _timeline(entries: List[LogEntry]) -> dict:
    """Request and error counts per hour (or per day for long logs), gaps filled."""
    if not entries:
        return {"bucket": "hour", "points": []}

    start = min(e.timestamp for e in entries)
    end = max(e.timestamp for e in entries)
    by_day = (end - start) > timedelta(hours=MAX_HOURLY_SPAN_HOURS)

    def bucket_of(ts: datetime) -> datetime:
        ts = ts.astimezone(start.tzinfo)  # keep one timezone for all buckets
        if by_day:
            return ts.replace(hour=0, minute=0, second=0, microsecond=0)
        return ts.replace(minute=0, second=0, microsecond=0)

    requests: Counter = Counter()
    errors: Counter = Counter()
    for entry in entries:
        key = bucket_of(entry.timestamp)
        requests[key] += 1
        if entry.status >= 400:
            errors[key] += 1

    step = timedelta(days=1) if by_day else timedelta(hours=1)
    label_format = "%Y-%m-%d" if by_day else "%Y-%m-%d %H:00"
    points = []
    current, last = bucket_of(start), bucket_of(end)
    while current <= last:
        points.append(
            {
                "label": current.strftime(label_format),
                "requests": requests[current],
                "errors": errors[current],
            }
        )
        current += step

    return {"bucket": "day" if by_day else "hour", "points": points}


def summarize(result: ParseResult, source: str = "", top_n: int = 10) -> dict:
    """Build the full summary used by both the terminal output and the dashboard."""
    entries = result.entries
    total = len(entries)

    status_codes = Counter(e.status for e in entries)
    classes = Counter(e.status_class for e in entries)
    count_4xx, count_5xx = classes["4xx"], classes["5xx"]
    times = [e.response_time for e in entries if e.response_time is not None]

    # Per-endpoint and per-IP tallies.
    endpoint_hits: Counter = Counter()
    endpoint_4xx: Counter = Counter()
    endpoint_5xx: Counter = Counter()
    endpoint_times: Dict[str, List[float]] = defaultdict(list)
    ip_hits: Counter = Counter()
    ip_4xx: Counter = Counter()
    ip_5xx: Counter = Counter()

    for e in entries:
        endpoint_hits[e.endpoint] += 1
        ip_hits[e.ip] += 1
        if 400 <= e.status < 500:
            endpoint_4xx[e.endpoint] += 1
            ip_4xx[e.ip] += 1
        elif e.status >= 500:
            endpoint_5xx[e.endpoint] += 1
            ip_5xx[e.ip] += 1
        if e.response_time is not None:
            endpoint_times[e.endpoint].append(e.response_time)

    def endpoint_latency(endpoint: str) -> dict:
        samples = endpoint_times.get(endpoint, [])
        return {
            "avg_ms": _ms(mean(samples)) if samples else None,
            "p95_ms": _ms(percentile(samples, 95)),
        }

    top_endpoints = [
        {
            "endpoint": endpoint,
            "requests": hits,
            "errors": endpoint_4xx[endpoint] + endpoint_5xx[endpoint],
            **endpoint_latency(endpoint),
        }
        for endpoint, hits in endpoint_hits.most_common(top_n)
    ]

    top_ips = [
        {
            "ip": ip,
            "requests": hits,
            "errors_4xx": ip_4xx[ip],
            "errors_5xx": ip_5xx[ip],
        }
        for ip, hits in ip_hits.most_common(top_n)
    ]

    error_endpoints = sorted(
        set(endpoint_4xx) | set(endpoint_5xx),
        key=lambda ep: (-(endpoint_4xx[ep] + endpoint_5xx[ep]), ep),
    )[:top_n]
    top_error_endpoints = [
        {
            "endpoint": endpoint,
            "errors_4xx": endpoint_4xx[endpoint],
            "errors_5xx": endpoint_5xx[endpoint],
            "requests": endpoint_hits[endpoint],
        }
        for endpoint in error_endpoints
    ]

    slow_candidates = [
        ep for ep, samples in endpoint_times.items()
        if len(samples) >= MIN_SAMPLES_FOR_LATENCY
    ]
    slowest_endpoints = sorted(
        (
            {"endpoint": ep, "requests": endpoint_hits[ep], **endpoint_latency(ep)}
            for ep in slow_candidates
        ),
        key=lambda row: -(row["p95_ms"] or 0),
    )[:top_n]

    return {
        "source": source,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "time_range": {
            "start": min(e.timestamp for e in entries).isoformat() if entries else None,
            "end": max(e.timestamp for e in entries).isoformat() if entries else None,
        },
        "totals": {
            "lines": result.total_lines,
            "requests": total,
            "malformed_lines": len(result.malformed_lines),
            "unique_ips": len(ip_hits),
            "unique_endpoints": len(endpoint_hits),
            "bytes_sent": sum(e.size for e in entries),
        },
        "status": {
            "classes": {name: classes[name] for name in STATUS_CLASSES},
            "codes": {str(code): n for code, n in sorted(status_codes.items())},
            "errors_4xx": count_4xx,
            "errors_5xx": count_5xx,
            "error_rate": round((count_4xx + count_5xx) / total, 4) if total else 0.0,
        },
        "methods": dict(Counter(e.method for e in entries).most_common()),
        "response_time": {
            "samples": len(times),
            "avg_ms": _ms(mean(times)) if times else None,
            "p50_ms": _ms(percentile(times, 50)),
            "p95_ms": _ms(percentile(times, 95)),
            "max_ms": _ms(max(times)) if times else None,
        },
        "top_endpoints": top_endpoints,
        "top_ips": top_ips,
        "top_error_endpoints": top_error_endpoints,
        "slowest_endpoints": slowest_endpoints,
        "timeline": _timeline(entries),
    }


def analyze_file(path: Union[str, Path], top_n: int = 10) -> dict:
    """Parse a log file and summarize it in one call."""
    return summarize(parse_file(path), source=Path(path).name, top_n=top_n)
