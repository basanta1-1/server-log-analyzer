# server-log-analyzer

[日本語](#日本語) | [English](#english)

![Dashboard screenshot](docs/dashboard.png)

---

## 日本語

Apache／Nginxのアクセスログを読み込み、何が起きていたかをまとめるコマンドラインツールとWebダッシュボードです。リクエスト数、4xx／5xxエラー、アクセスの多いエンドポイントやIPアドレス、応答時間のパーセンタイルを集計します。

Python側は**標準ライブラリのみ**で作っているため、Python 3.9以上があれば追加のインストールは不要です。ダッシュボードはHTML・CSS・JavaScriptのみ（フレームワーク・ビルド作業なし）です。

### できること

- **ログの解析**：Nginx／Apacheの「combined」形式のログ（行末の応答時間は任意）を読み込みます。読めない行は件数を数えてスキップするので、途中で止まりません。
- **集計**：
  - 総リクエスト数、ユニークIP数、ユニークエンドポイント数
  - ステータスコードの内訳（2xx／3xx／4xx／5xx）とエラー率
  - 応答時間の平均、中央値（p50）、p95、最大値
  - アクセスの多いエンドポイント（クエリ文字列はまとめるので、`/products?page=2` は `/products` として集計）
  - アクセスの多いIPアドレスと、それぞれの4xx／5xx件数
  - エラーを返したエンドポイントと、p95で見た遅いエンドポイント
  - 1時間ごとのリクエスト数（3日を超えるログは1日ごと）
- **結果の表示**（3通り）：
  - ターミナルにテキストで表示
  - 1つのHTMLファイルとして出力（そのまま開いたり共有したりできます）
  - ローカルWebサーバーでダッシュボードを表示（**Refresh** を押すとログを読み直します）

### 構成

```
log_analyzer/
├── __main__.py   # コマンドライン（analyze / report / serve）
├── parser.py     # 正規表現でログ1行 → LogEntry に変換
├── analyzer.py   # LogEntry の一覧 → 集計結果（辞書）
├── report.py     # 集計結果 → ターミナル用テキスト／HTML
├── server.py     # ダッシュボード用ローカルサーバー（http.server）
└── dashboard/    # フロントエンド（index.html / styles.css / app.js）
scripts/generate_sample_log.py   # サンプルログの生成
tests/                           # 単体テスト
```

処理の流れ：`access.log` → `parser.py` → `analyzer.py` → 集計結果 → ターミナル表示／HTMLレポート／ダッシュボード

3つの出力は同じ集計結果を使っているので、どれで見ても数字が一致します。

### 実行方法

Python 3.9以上が必要です（`python3 --version` で確認できます）。

```bash
git clone https://github.com/basanta1-1/server-log-analyzer.git
cd server-log-analyzer

# ターミナルに集計を表示（--top 5 で表を短く、--json で生データ）
python3 -m log_analyzer analyze sample_access.log

# ダッシュボードを開く（http://127.0.0.1:8000、Ctrl+C で終了、--port 8080 でポート変更）
python3 -m log_analyzer serve sample_access.log --open

# 単体のHTMLレポートを作成（output/report.html）
python3 -m log_analyzer report sample_access.log

# テストの実行
python3 -m unittest -v
```

自分のログを解析する場合は、ファイルのパスを指定します（例：`python3 -m log_analyzer analyze /path/to/access.log`）。応答時間も集計したい場合は、Nginxの `log_format` の末尾に `$request_time` を追加してください（設定例は英語版を参照）。なくても動作し、応答時間の項目だけが空になります。

### サンプルログについて

`sample_access.log` は、小さなネットショップの1日分（2026年12月7日、日本時間）の架空のアクセスログで、約2,800行あります。次のような「見つけるべきこと」を含めています。

- 昼と夜のアクセスのピーク、夜間の少ない時間帯
- 03:12ごろ、脆弱性スキャナーが `/wp-login.php` や `/.env` などを探るアクセス（1つのIPから404が70件）
- 14:00〜14:40に決済ページで障害（500／502／503エラー、数秒かかる応答）
- ログイン失敗（401）、キャッシュされた静的ファイル（304）、5分ごとの `/health` 監視
- パーサーがスキップする壊れた行が3行

IPアドレスはすべてドキュメント用（RFC 5737）またはプライベートの範囲です。`python3 scripts/generate_sample_log.py` で再生成できます。

### 設計で意識したこと

- **標準ライブラリのみ**：`re`、`collections.Counter`、`statistics`、`http.server`、`argparse` で全機能をまかない、動かしやすく読みやすい構成にしました。
- **壊れた行があっても止まらない**：実際のログには途中で切れた行や不正なデータが混ざるため、止まらずに件数として報告します。
- **ログのデータは信用しない**：パスやIPはリクエストを送った側が決められる値なので、ダッシュボードでは `innerHTML` ではなく `textContent` で表示し、HTMLレポートに埋め込むJSONもエスケープしています（`</script>` のようなパスでもページが壊れません）。これを確認するテストもあります。
- **平均よりパーセンタイル**：p95は平均では見えない遅いリクエストを示します。サンプルでは決済ページの平均は1.45秒ですが、p95は5秒を超えています。
- **サーバーは127.0.0.1にバインド**：同じネットワークの他の端末からダッシュボードが見えないようにしています。

### 今後の改善案

- 大きなファイルをメモリに全部載せず、少しずつ読み込む
- ローテーションされた `.gz` ログを直接読む
- 期間・ステータスコード・IPでの絞り込み
- 動的なパスをまとめる（`/products/123` → `/products/:id`）
- 怪しいIP（短時間に404が多いなど）の自動検出

---

## English

A small command-line tool and web dashboard that reads Apache/Nginx access logs and summarizes what happened: request volume, 4xx/5xx errors, the busiest endpoints and IP addresses, and response-time percentiles.

The Python side uses **only the standard library**, so there is nothing to install beyond Python 3.9+. The dashboard is plain HTML, CSS and JavaScript (no frameworks, no build step).

### What it does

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

### Project structure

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

### How to run it (macOS)

You need Python 3.9 or newer. Check with:

```bash
python3 --version
```

If `python3` isn't found, install it from [python.org](https://www.python.org/downloads/) or with Homebrew (`brew install python`).

#### 1. Get the code

```bash
git clone https://github.com/basanta1-1/server-log-analyzer.git
cd server-log-analyzer
code .   # opens the folder in VS Code
```

Run the commands below in VS Code's terminal (**Terminal → New Terminal**), from the project folder.

#### 2. Print a summary in the terminal

```bash
python3 -m log_analyzer analyze sample_access.log
```

Add `--top 5` to shorten the tables, or `--json` to print the raw summary.

#### 3. Open the live dashboard

```bash
python3 -m log_analyzer serve sample_access.log --open
```

This starts a server at <http://127.0.0.1:8000> and opens it in your browser. Press `Ctrl+C` in the terminal to stop. Use `--port 8080` if port 8000 is taken.

#### 4. Or build a standalone HTML report

```bash
python3 -m log_analyzer report sample_access.log
open output/report.html
```

The file has the CSS, JavaScript and data built in, so it opens without a server and can be sent to someone as one file.

#### Run the tests

```bash
python3 -m unittest -v
```

#### Analyze your own logs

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

### Log format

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

### About the sample log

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

### Design notes

- **Standard library only.** `re`, `collections.Counter`, `statistics`, `http.server` and `argparse` cover everything, which keeps the project easy to run and to read.
- **Bad lines don't stop the run.** Real logs contain truncated writes and junk (for example TLS handshakes sent to an HTTP port). They are counted and reported instead.
- **Log data is treated as untrusted.** Paths and IPs come from whoever sent the request, so the dashboard inserts them with `textContent`, never `innerHTML`, and the embedded JSON in the HTML report is escaped so a path like `</script>` cannot break the page. There is a test for this.
- **Percentiles over averages.** p95 shows the slow tail that an average hides. In the sample, checkout averages 1.45 s but its p95 is over 5 s.
- **The server binds to 127.0.0.1** by default, so the dashboard isn't visible to other machines on your network.

### Possible next steps

- Stream very large files instead of keeping all entries in memory
- Read `.gz` rotated logs directly
- Filter by time range, status code or IP from the command line and the dashboard
- Group dynamic paths (`/products/123` → `/products/:id`)
- Flag suspicious IPs automatically (for example, many 404s in a short time)
