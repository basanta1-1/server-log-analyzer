# server-log-analyzer

A small command-line tool and web dashboard that reads Apache/Nginx access logs and summarizes what happened: request volume, 4xx/5xx errors, the busiest endpoints and IP addresses, and response-time percentiles.

The Python side uses **only the standard library**, so there is nothing to install beyond Python 3.9+. The dashboard is plain HTML, CSS and JavaScript (no frameworks, no build step).

![Dashboard screenshot](docs/dashboard.png)

## What it does

- **Parses** access log lines in the Nginx/Apache "combined" format, plus an optional response time at the end of the line. Lines that can't be read are counted and skipped, so the tool doesn't crash on them.
- **Summarizes** the log:
  - total requests, unique IPs and unique endpoints
  - status code breakdown (2xx / 3xx / 4xx / 5xx) and error rate
  - response time average, median (p50), p95 and max
  - top endpoints (query strings are grouped, so `/products?page=2` counts as `/products`)
  - top IP addresses, with their 4xx and 5xx counts
  - endpoints that returned errors, and the slowest endpoints by p95
  - requests per hour (or per day for logs longer than 3 days)
- **Shows the results** in one of three ways:
  - a text report in the terminal
  - a single self-contained HTML file you can open or share
  - a local web server with a live dashboard that re-reads the log when you press **Refresh**

## Project structure

```
server-log-analyzer/
├── log_analyzer/              # the Python package
│   ├── __init__.py
│   ├── __main__.py            # command-line interface (analyze / report / serve)
│   ├── parser.py              # regex parser: log line -> LogEntry
│   ├── analyzer.py            # LogEntry list -> summary dictionary
│   ├── report.py              # summary -> terminal text or standalone HTML
│   ├── server.py              # local dashboard server (http.server)
│   └── dashboard/             # front end
│       ├── index.html
│       ├── styles.css
│       └── app.js
├── scripts/
│   └── generate_sample_log.py # recreates sample_access.log
├── tests/
│   ├── test_parser.py
│   └── test_analyzer.py
├── docs/
│   └── dashboard.png
├── sample_access.log          # one day of realistic sample traffic
├── .gitignore
└── README.md
```

How the pieces fit together:

```
access.log --> parser.py --> analyzer.py --> summary (dict / JSON)
                                                |
                         +----------------------+----------------------+
                         |                      |                      |
                  report.render_text    report.render_html      server.py /api/summary
                    (terminal)       (output/report.html)     (dashboard/app.js fetches it)
```

The same summary dictionary feeds every output, so the terminal report, the HTML file and the live dashboard always agree.

## How to run it (macOS)

You need Python 3.9 or newer. Check with:

```bash
python3 --version
```

If `python3` isn't found, install it from [python.org](https://www.python.org/downloads/) or with Homebrew (`brew install python`).

### 1. Get the code

```bash
git clone https://github.com/<your-username>/server-log-analyzer.git
cd server-log-analyzer
code .   # opens the folder in VS Code
```

Run the commands below in VS Code's terminal (**Terminal → New Terminal**), from the project folder.

### 2. Print a summary in the terminal

```bash
python3 -m log_analyzer analyze sample_access.log
```

Add `--top 5` to shorten the tables, or `--json` to print the raw summary.

### 3. Open the live dashboard

```bash
python3 -m log_analyzer serve sample_access.log --open
```

This starts a server at <http://127.0.0.1:8000> and opens it in your browser. Press `Ctrl+C` in the terminal to stop. Use `--port 8080` if port 8000 is taken.

### 4. Or build a standalone HTML report

```bash
python3 -m log_analyzer report sample_access.log
open output/report.html
```

The file has the CSS, JavaScript and data built in, so it opens without a server and can be sent to someone as one file.

### Run the tests

```bash
python3 -m unittest -v
```

### Analyze your own logs

Point any command at your own file:

```bash
python3 -m log_analyzer analyze /path/to/access.log
```

To include response times, add `$request_time` to the end of your Nginx `log_format`:

```nginx
log_format timed '$remote_addr - $remote_user [$time_local] "$request" '
                 '$status $body_bytes_sent "$http_referer" "$http_user_agent" $request_time';
access_log /var/log/nginx/access.log timed;
```

Without it, everything still works and only the response-time figures are left empty.

## Log format

Each line looks like this:

```
203.0.113.7 - - [07/Dec/2026:14:03:11 +0900] "GET /api/products?page=2 HTTP/1.1" 200 1532 "-" "Mozilla/5.0" 0.084
│             │   │                            │                                  │   │    │   │              └ response time (s, optional)
│             │   │                            │                                  │   │    │   └ user agent (optional)
│             │   │                            │                                  │   │    └ referrer (optional)
│             │   │                            │                                  │   └ response size in bytes
│             │   │                            │                                  └ status code
│             │   │                            └ method, path, protocol
│             │   └ timestamp with timezone
│             └ remote user
└ client IP
```

## About the sample log

`sample_access.log` is one day (7 Dec 2026, Tokyo time) of made-up traffic for a small online shop, with about 2,800 lines. It contains a few things worth finding:

- a daytime and evening traffic peak with quiet nights
- a vulnerability scanner probing `/wp-login.php`, `/.env` and similar paths around 03:12 (70 × 404 from one IP)
- a checkout outage between 14:00 and 14:40, with 500/502/503 errors and multi-second response times
- failed logins (401), cached static files (304) and a monitor calling `/health` every 5 minutes
- three malformed lines that the parser skips

All IP addresses are from ranges reserved for documentation (RFC 5737) or private networks. To recreate the file:

```bash
python3 scripts/generate_sample_log.py
```

## Design notes

- **Standard library only.** `re`, `collections.Counter`, `statistics`, `http.server` and `argparse` cover everything, which keeps the project easy to run and to read.
- **Bad lines don't stop the run.** Real logs contain truncated writes and junk (for example TLS handshakes sent to an HTTP port). They are counted and reported instead.
- **Log data is treated as untrusted.** Paths and IPs come from whoever sent the request, so the dashboard inserts them with `textContent`, never `innerHTML`, and the embedded JSON in the HTML report is escaped so a path like `</script>` cannot break the page. There is a test for this.
- **Percentiles over averages.** p95 shows the slow tail that an average hides. In the sample, checkout averages 1.45 s but its p95 is over 5 s.
- **The server binds to 127.0.0.1** by default, so the dashboard isn't visible to other machines on your network.

## Possible next steps

- Stream very large files instead of keeping all entries in memory
- Read `.gz` rotated logs directly
- Filter by time range, status code or IP from the command line and the dashboard
- Group dynamic paths (`/products/123` → `/products/:id`)
- Flag suspicious IPs automatically (for example, many 404s in a short time)
