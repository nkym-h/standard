#!/usr/bin/env python3
"""Generate a static single-repository change analysis dashboard."""
import argparse
import html
import json
from pathlib import Path
from change_analysis.report import build_report


def generate(source, destination):
    data = json.loads(Path(source).read_text(encoding="utf-8"))
    report = build_report(data)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    rows = []
    for day, values in report["daily"].items():
        rows.append("<tr><td>" + html.escape(day) + "</td><td>" + str(values["events"]) + "</td><td>" + str(values["additions"]) + "</td><td>" + str(values["deletions"]) + "</td><td>" + str(values["score_total"]) + "</td></tr>")
    page = "<!doctype html><html lang=ja><meta charset=utf-8><title>Change Analysis</title><h1>変更規模分析</h1><table border=1><tr><th>日付</th><th>Push</th><th>追加</th><th>削除</th><th>スコア合計</th></tr>" + "".join(rows) + "</table></html>"
    (destination / "dashboard.html").write_text(page, encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    generate(args.source, args.destination)


if __name__ == "__main__":
    main()
