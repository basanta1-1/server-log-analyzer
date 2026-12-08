"""Generate sample_access.log: one realistic day of traffic for a small web shop.

The output is deterministic (fixed random seed), so the committed sample file can
always be recreated with:

    python3 scripts/generate_sample_log.py

What's inside, so the dashboard has something to find:
  - normal browsing with a daytime peak and quiet nights
  - static assets served as 200 or 304 (cached)
  - a health-check monitor hitting /health every 5 minutes
  - a vulnerability scanner probing /wp-login.php, /.env, etc. (404s)
  - failed logins (401) and a few missing product pages (404)
  - a checkout outage 14:00-14:40 with 500/502/503 errors and slow responses
  - a few malformed lines the parser should skip
All IP addresses are from reserved documentation ranges (RFC 5737) or private ranges.
"""
from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

SEED = 42
DAY = datetime(2026, 12, 7, tzinfo=timezone(timedelta(hours=9)))  # Tokyo time
TIME_FORMAT = "%d/%b/%Y:%H:%M:%S %z"

# Relative traffic per hour of the day (0-23): quiet at night, busy evenings.
HOURLY_WEIGHT = [2, 1, 1, 1, 1, 2, 3, 5, 7, 8, 9, 10, 12, 10, 10, 9, 9, 10, 12, 14, 15, 13, 8, 4]

USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Linux; Android 15; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0",
]
SCANNER_UA = "Mozilla/5.0 zgrab/0.x"
MONITOR_UA = "HealthCheck/1.2"
SITE = "https://shop.example.com"

SCANNER_IP = "198.51.100.77"
MONITOR_IP = "10.0.0.5"
SCANNER_PATHS = ["/wp-login.php", "/.env", "/admin", "/phpmyadmin/", "/.git/config",
                 "/wp-admin/setup-config.php", "/config.php", "/xmlrpc.php"]

OUTAGE_START = DAY.replace(hour=14, minute=0)
OUTAGE_END = DAY.replace(hour=14, minute=40)


def build_visitors(rng: random.Random) -> list:
    """Visitor IPs with uneven activity, so a few IPs dominate like real traffic."""
    ips = [f"203.0.113.{n}" for n in rng.sample(range(2, 250), 28)]
    ips += [f"192.0.2.{n}" for n in rng.sample(range(2, 250), 14)]
    weights = [rng.paretovariate(2.0) for _ in ips]
    return list(zip(ips, weights))


def pick_request(rng: random.Random, when: datetime):
    """Return (method, path, status, bytes, seconds) for one visitor request."""
    roll = rng.random()
    in_outage = OUTAGE_START <= when < OUTAGE_END

    if roll < 0.22:  # static assets
        path = rng.choice(["/static/css/main.css", "/static/js/app.js",
                           "/static/img/logo.svg", "/favicon.ico"])
        if rng.random() < 0.45:
            return "GET", path, 304, 0, rng.uniform(0.001, 0.004)
        return "GET", path, 200, rng.randint(1200, 48000), rng.uniform(0.002, 0.02)

    if roll < 0.36:
        return "GET", "/", 200, rng.randint(8000, 12000), rng.uniform(0.03, 0.12)

    if roll < 0.37:
        return "GET", "/home", 301, 178, rng.uniform(0.001, 0.003)

    if roll < 0.50:
        page = rng.choice(["", "", "?page=2", "?page=3", "?sort=price"])
        return "GET", f"/products{page}", 200, rng.randint(15000, 22000), rng.uniform(0.06, 0.25)

    if roll < 0.62:
        product_id = rng.randint(100, 180)
        if rng.random() < 0.04:  # old link to a removed product
            return "GET", f"/products/{rng.randint(9000, 9999)}", 404, 512, rng.uniform(0.01, 0.03)
        return "GET", f"/products/{product_id}", 200, rng.randint(9000, 14000), rng.uniform(0.05, 0.2)

    if roll < 0.75:
        query = rng.choice(["", "?category=shoes", "?category=bags", "?q=wallet", "?page=2"])
        return "GET", f"/api/products{query}", 200, rng.randint(2000, 9000), rng.uniform(0.04, 0.3)

    if roll < 0.84:
        method = rng.choice(["GET", "GET", "POST", "DELETE"])
        status = 200 if method == "GET" else (201 if method == "POST" else 204)
        return method, "/api/cart", status, 0 if status == 204 else rng.randint(300, 1500), rng.uniform(0.03, 0.15)

    if roll < 0.90:
        if rng.random() < 0.5:
            return "GET", "/login", 200, 4100, rng.uniform(0.02, 0.06)
        if rng.random() < 0.18:  # wrong password
            return "POST", "/login", 401, 312, rng.uniform(0.2, 0.4)
        return "POST", "/login", 302, 0, rng.uniform(0.15, 0.35)

    if roll < 0.95:  # checkout: slow normally, broken during the outage
        if in_outage and rng.random() < 0.7:
            status = rng.choice([500, 502, 502, 503])
            seconds = rng.uniform(4.5, 10.0) if status == 502 else rng.uniform(0.8, 3.0)
            return "POST", "/api/checkout", status, 0 if status == 502 else 165, seconds
        return "POST", "/api/checkout", 201, rng.randint(400, 900), rng.uniform(0.3, 1.2)

    return "GET", "/api/orders", 200, rng.randint(800, 4000), rng.uniform(0.08, 0.4)


def format_line(ip, when, method, path, status, size, referrer, agent, seconds) -> str:
    return (
        f'{ip} - - [{when.strftime(TIME_FORMAT)}] "{method} {path} HTTP/1.1" '
        f'{status} {size} "{referrer}" "{agent}" {seconds:.3f}'
    )


def generate(total_requests: int = 2400) -> list:
    rng = random.Random(SEED)
    visitors = build_visitors(rng)
    ips, ip_weights = zip(*visitors)
    events = []  # (timestamp, line)

    # Normal visitor traffic, spread over the day by HOURLY_WEIGHT.
    hours = rng.choices(range(24), weights=HOURLY_WEIGHT, k=total_requests)
    for hour in hours:
        when = DAY + timedelta(hours=hour, seconds=rng.randint(0, 3599))
        method, path, status, size, seconds = pick_request(rng, when)
        ip = rng.choices(ips, weights=ip_weights, k=1)[0]
        referrer = rng.choice(["-", "-", f"{SITE}/", f"{SITE}/products"])
        agent = rng.choice(USER_AGENTS)
        events.append((when, format_line(ip, when, method, path, status, size, referrer, agent, seconds)))

    # Customers retrying checkout during the outage.
    for _ in range(45):
        when = OUTAGE_START + timedelta(seconds=rng.randint(0, 2399))
        status = rng.choice([500, 502, 503, 503, 201])
        seconds = rng.uniform(4.5, 10.0) if status == 502 else rng.uniform(0.5, 3.0)
        ip = rng.choices(ips, weights=ip_weights, k=1)[0]
        events.append((when, format_line(ip, when, "POST", "/api/checkout", status, 0 if status >= 500 else 640,
                                         f"{SITE}/cart", rng.choice(USER_AGENTS), seconds)))

    # Health checks every 5 minutes (this endpoint stays fast and healthy).
    for minute in range(0, 24 * 60, 5):
        when = DAY + timedelta(minutes=minute, seconds=rng.randint(0, 2))
        events.append((when, format_line(MONITOR_IP, when, "GET", "/health", 200, 15, "-", MONITOR_UA,
                                         rng.uniform(0.001, 0.004))))

    # A scanner probing for common vulnerable paths around 03:12.
    start = DAY.replace(hour=3, minute=12)
    for i in range(70):
        when = start + timedelta(seconds=i * 2 + rng.randint(0, 1))
        method = "POST" if i % 9 == 0 else "GET"
        path = SCANNER_PATHS[i % len(SCANNER_PATHS)]
        events.append((when, format_line(SCANNER_IP, when, method, path, 404, 153, "-", SCANNER_UA,
                                         rng.uniform(0.001, 0.005))))

    events.sort(key=lambda item: item[0])
    lines = [line for _, line in events]

    # A few broken lines, as real logs often have (truncated writes, junk, TLS on HTTP).
    lines.insert(400, '203.0.113.9 - - [07/Dec/2026:06:41:02 +0900] "GET /products HTTP/1.1" 200')
    lines.insert(1200, "\\x16\\x03\\x01\\x02\\x00\\x01\\x00\\x01\\xfc\\x03\\x03")
    lines.insert(2000, "-- log rotated --")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    default_output = Path(__file__).resolve().parent.parent / "sample_access.log"
    parser.add_argument("-o", "--output", type=Path, default=default_output)
    parser.add_argument("-n", "--requests", type=int, default=2400, help="visitor requests to generate")
    args = parser.parse_args()

    lines = generate(args.requests)
    args.output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {len(lines):,} lines to {args.output}")


if __name__ == "__main__":
    main()
