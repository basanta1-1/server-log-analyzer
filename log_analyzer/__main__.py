"""Command-line interface.

    python3 -m log_analyzer analyze sample_access.log
    python3 -m log_analyzer report  sample_access.log -o output/report.html
    python3 -m log_analyzer serve   sample_access.log --open
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .analyzer import analyze_file
from .report import render_text, write_html_report
from .server import serve


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m log_analyzer",
        description="Summarize Apache/Nginx access logs and view the results.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    def add_common(sub: argparse.ArgumentParser) -> None:
        sub.add_argument("logfile", type=Path, help="path to the access log")
        sub.add_argument("--top", type=int, default=10, help="rows in top-N tables (default: 10)")

    analyze = commands.add_parser("analyze", help="print a summary in the terminal")
    add_common(analyze)
    analyze.add_argument("--json", action="store_true", help="print the raw JSON summary instead")

    report = commands.add_parser("report", help="write a self-contained HTML dashboard")
    add_common(report)
    report.add_argument("-o", "--output", type=Path, default=Path("output/report.html"),
                        help="where to write the HTML file (default: output/report.html)")

    server = commands.add_parser("serve", help="run a local dashboard server")
    add_common(server)
    server.add_argument("--host", default="127.0.0.1", help="host to bind (default: 127.0.0.1)")
    server.add_argument("--port", type=int, default=8000, help="port (default: 8000)")
    server.add_argument("--open", action="store_true", help="open the dashboard in your browser")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    if not args.logfile.is_file():
        print(f"error: log file not found: {args.logfile}", file=sys.stderr)
        return 1
    if args.top < 1:
        print("error: --top must be at least 1", file=sys.stderr)
        return 1

    if args.command == "analyze":
        summary = analyze_file(args.logfile, top_n=args.top)
        print(json.dumps(summary, indent=2) if args.json else render_text(summary))
    elif args.command == "report":
        summary = analyze_file(args.logfile, top_n=args.top)
        path = write_html_report(summary, args.output)
        print(f"Report written to {path}")
    elif args.command == "serve":
        serve(args.logfile, host=args.host, port=args.port, top_n=args.top, open_browser=args.open)

    return 0


if __name__ == "__main__":
    sys.exit(main())
