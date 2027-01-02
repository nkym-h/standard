#!/usr/bin/env python3
"""Generate a static dashboard for observed change metrics."""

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

    (destination / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    def table(headers, rows):
        head = "".join(f"<th>{html.escape(str(value))}</th>" for value in headers)
        body = "".join(
            "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in row) + "</tr>"
            for row in rows
        )
        return f"<table border='1'><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

    daily_rows = [
        (day, values["events"], values["additions"], values["deletions"])
        for day, values in report["daily"].items()
    ]
    language_rows = [
        (language, values["files_analyzed"], values["added"], values["removed"], values["modified"])
        for language, values in report["languages"].items()
    ]

    structural = report["structural"]

    common_rows = [
        (metric, value)
        for metric, value in sorted(structural["common"].items())
    ]

    definition_rows = [
        (category, values["added"], values["removed"], values["modified"])
        for category, values in structural["definitions"].items()
    ]

    status_rows = [
        (status, structural[status])
        for status in ("success", "failed", "unsupported", "unobserved")
    ]

    language_structural_rows = []
    for language, values in sorted(structural["languages"].items()):
        for metric, value in sorted(values["common"].items()):
            language_structural_rows.append((language, metric, value))

    file_rows = []
    for item in report["files"]:
        common = item["common"] or {}
        structure = common.get("structure") or {}
        delta = structure.get("delta") or {}
        definitions = common.get("definitions") or {}

        functions = definitions.get("functions") or {}
        classes = definitions.get("classes") or {}

        file_rows.append((
            item["timestamp"] or "unknown",
            item["event_id"],
            item["path"],
            item["language"] or "unknown",
            item["status"],
            item["additions"],
            item["deletions"],
            delta.get("functions", "-"),
            delta.get("classes", "-"),
            delta.get("branches", "-"),
            delta.get("loops", "-"),
            functions.get("added", "-"),
            functions.get("removed", "-"),
            functions.get("modified", "-"),
            classes.get("added", "-"),
            classes.get("removed", "-"),
            classes.get("modified", "-"),
        ))

    pr_rows = [(item["timestamp"] or "-", item["number"] if item["number"] is not None else "-", item["title"] or "-", item["source_branch"] or "-", item["target_branch"] or "-", item["status"], item["files_changed"], item["additions"], item["deletions"]) for item in report["pull_requests"]]

    def summary_rows(key):
        return [(name, values["events"], values["files_changed"], values["additions"], values["deletions"]) for name, values in report[key].items()]

    page = (
        "<!doctype html><html lang='ja'><meta charset='utf-8'>"
        "<title>変更観測ダッシュボード</title>"
        "<h1>変更観測ダッシュボード</h1>"
        "<h2>Git観測値</h2>"
        + table(("日付", "Push", "追加行", "削除行"), daily_rows)
        + "<h2>言語別構造観測値</h2>"
        + table(("言語", "解析ファイル", "追加", "削除", "変更"), language_rows)
        + "<h2>共通AST観測値</h2>"
        + table(("項目", "増減"), common_rows)
        + "<h2>定義変更</h2>"
        + table(("種類", "追加", "削除", "変更"), definition_rows)
        + "<h2>言語別AST観測値</h2>"
        + table(("言語", "項目", "増減"), language_structural_rows)
        + "<h2>解析状態</h2>"
        + table(("状態", "件数"), status_rows)
        + "<h2>開発工程別観測値</h2>"
        + table(("工程", "Push", "変更ファイル", "追加行", "削除行"), summary_rows("development_phases"))
        + "<h2>リリース段階別観測値</h2>"
        + table(("段階", "Push", "変更ファイル", "追加行", "削除行"), summary_rows("release_stages"))
        + "<h2>作業種別観測値</h2>"
        + table(("作業種別", "Push", "変更ファイル", "追加行", "削除行"), summary_rows("work_types"))
        + "<h2>PR・マージ単位の観測値</h2>"
        + table(("日時", "PR番号", "作業内容", "作業ブランチ", "マージ先", "取得状態", "変更ファイル", "追加行", "削除行"), pr_rows)
        + "<h2>Push・ファイル別観測値</h2>"
        + table(
            (
                "日時", "イベント", "ファイル", "言語", "解析状態",
                "追加行", "削除行",
                "関数増減", "クラス増減", "分岐増減", "ループ増減",
                "関数追加", "関数削除", "関数変更",
                "クラス追加", "クラス削除", "クラス変更",
            ),
            file_rows,
        )
        + "</html>"
    )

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
