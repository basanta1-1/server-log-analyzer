# server-log-analyzer

[日本語](#日本語) | [English](#english)

## 日本語

Apache / Nginx のアクセスログを読んで、リクエスト数やエラー、アクセスの多いページやIP、応答時間をまとめるツールです。結果はターミナル、HTMLファイル、ブラウザのダッシュボードで見られます。

Pythonは標準ライブラリだけ使っているので、Python 3.9以上があれば動きます。ダッシュボードはHTML / CSS / JavaScriptで作りました。

### 使い方

```bash
git clone https://github.com/basanta1-1/server-log-analyzer.git
cd server-log-analyzer

# ターミナルに表示
python3 -m log_analyzer analyze sample_access.log

# ダッシュボード（http://127.0.0.1:8000）
python3 -m log_analyzer serve sample_access.log --open

# HTMLレポート（output/report.html）
python3 -m log_analyzer report sample_access.log

# テスト
python3 -m unittest -v
```

自分のログを使うときは `sample_access.log` のところをファイルのパスに変えてください。

### サンプルログ

`sample_access.log` はネットショップの1日分の架空のログです（`scripts/generate_sample_log.py` で作りました）。夜中の脆弱性スキャンや、14時ごろの決済ページのエラーなどが入っているので、ダッシュボードで見つけられるか試せます。IPアドレスはドキュメント用の範囲のものです。

### ファイル

- `parser.py` ログの1行を読む
- `analyzer.py` 集計する
- `report.py` ターミナル用とHTML用の出力
- `server.py` ダッシュボード用のサーバー
- `dashboard/` ダッシュボードの画面

### これからやりたいこと

- `.gz` のログをそのまま読む
- 日時やステータスコードで絞り込む

---

## English

A tool that reads Apache / Nginx access logs and shows request counts, errors, the busiest pages and IPs, and response times. You can see the results in the terminal, as an HTML file, or in a dashboard in the browser.

The Python part only uses the standard library, so you just need Python 3.9 or newer. The dashboard is plain HTML, CSS and JavaScript.

### How to use

```bash
git clone https://github.com/basanta1-1/server-log-analyzer.git
cd server-log-analyzer

# print a summary
python3 -m log_analyzer analyze sample_access.log

# dashboard (http://127.0.0.1:8000)
python3 -m log_analyzer serve sample_access.log --open

# HTML report (output/report.html)
python3 -m log_analyzer report sample_access.log

# tests
python3 -m unittest -v
```

To use your own log, change `sample_access.log` to the path of your file.

### Sample log

`sample_access.log` is one made-up day of traffic for an online shop (made with `scripts/generate_sample_log.py`). It has a vulnerability scan at night and checkout errors around 14:00, so you can try finding them in the dashboard. The IP addresses are from the documentation ranges.

### Files

- `parser.py` reads each log line
- `analyzer.py` makes the summary
- `report.py` terminal and HTML output
- `server.py` server for the dashboard
- `dashboard/` the dashboard page

### Things I want to add

- read `.gz` logs directly
- filter by time or status code
