"""Render a summary as plain text (terminal) or as a self-contained HTML file."""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional, Sequence

DASHBOARD_DIR = Path(__file__).parent / "dashboard"

CSS_TAG = '<link rel="stylesheet" href="styles.css">'
JS_TAG = '<script src="app.js"></script>'


def _fmt_ms(value: Optional[float]) -> str:
    if value is None:
        return "-"
    return f"{value / 1000:.2f} s" if value >= 1000 else f"{value:.0f} ms"


def _table(headers: Sequence[str], rows: List[Sequence[object]]) -> str:
    """Simple fixed-width table: first column left-aligned, the rest right-aligned."""
    cells = [list(map(str, headers))] + [[str(c) for c in row] for row in rows]
    widths = [max(len(row[i]) for row in cells) for i in range(len(headers))]

    def line(row: Sequence[str]) -> str:
        parts = [row[0].ljust(widths[0])]
        parts += [cell.rjust(width) for cell, width in zip(row[1:], widths[1:])]
        return "  " + "  ".join(parts)

    divider = "  " + "  ".join("-" * w for w in widths)
    return "\n".join([line(cells[0]), divider] + [line(r) for r in cells[1:]])


def render_text(summary: dict) -> str:
    totals = summary["totals"]
    status = summary["status"]
    timing = summary["response_time"]
    span = summary["time_range"]

    out = [
        f"Server Log Analyzer - {summary['source']}",
        f"Period:    {span['start']}  ->  {span['end']}",
        f"Lines:     {totals['lines']:,} read, {totals['malformed_lines']:,} malformed (skipped)",
        f"Requests:  {totals['requests']:,} from {totals['unique_ips']:,} unique IPs "
        f"to {totals['unique_endpoints']:,} endpoints",
        "Status:    " + "   ".join(f"{k}: {v:,}" for k, v in status["classes"].items()),
        f"Errors:    4xx {status['errors_4xx']:,} | 5xx {status['errors_5xx']:,} "
        f"| error rate {status['error_rate'] * 100:.1f}%",
        f"Latency:   avg {_fmt_ms(timing['avg_ms'])} | p50 {_fmt_ms(timing['p50_ms'])} "
        f"| p95 {_fmt_ms(timing['p95_ms'])} | max {_fmt_ms(timing['max_ms'])}",
        "",
        "Top endpoints",
        _table(
            ["Endpoint", "Requests", "Errors", "Avg", "p95"],
            [
                [r["endpoint"], f"{r['requests']:,}", r["errors"], _fmt_ms(r["avg_ms"]), _fmt_ms(r["p95_ms"])]
                for r in summary["top_endpoints"]
            ],
        ),
        "",
        "Top IP addresses",
        _table(
            ["IP", "Requests", "4xx", "5xx"],
            [[r["ip"], f"{r['requests']:,}", r["errors_4xx"], r["errors_5xx"]] for r in summary["top_ips"]],
        ),
    ]

    if summary["top_error_endpoints"]:
        out += [
            "",
            "Endpoints with errors",
            _table(
                ["Endpoint", "4xx", "5xx", "Requests"],
                [
                    [r["endpoint"], r["errors_4xx"], r["errors_5xx"], f"{r['requests']:,}"]
                    for r in summary["top_error_endpoints"]
                ],
            ),
        ]

    return "\n".join(out)


def render_html(summary: dict) -> str:
    """Build one HTML file with the CSS, JS and data inlined (opens without a server)."""
    html = (DASHBOARD_DIR / "index.html").read_text(encoding="utf-8")
    css = (DASHBOARD_DIR / "styles.css").read_text(encoding="utf-8")
    js = (DASHBOARD_DIR / "app.js").read_text(encoding="utf-8")

    if CSS_TAG not in html or JS_TAG not in html:
        raise ValueError("dashboard/index.html is missing the styles.css or app.js tag")

    # Escape "</" so a log path like "</script>" cannot break out of the script tag.
    data = json.dumps(summary).replace("</", "<\\/")

    html = html.replace(CSS_TAG, f"<style>\n{css}</style>")
    html = html.replace(
        JS_TAG,
        f"<script>window.__LOG_SUMMARY__ = {data};</script>\n<script>\n{js}</script>",
    )
    return html


def write_html_report(summary: dict, output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_html(summary), encoding="utf-8")
    return output
