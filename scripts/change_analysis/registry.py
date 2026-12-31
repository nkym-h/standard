from pathlib import Path
from . import html_parser, css_parser, javascript_parser, typescript_parser, json_parser, yaml_parser, delimited_parser, sql_parser

PARSERS = {
    ".html": ("html", html_parser.analyze),
    ".htm": ("html", html_parser.analyze),
    ".css": ("css", css_parser.analyze),
    ".js": ("javascript", javascript_parser.analyze),
    ".jsx": ("javascript", javascript_parser.analyze),
    ".ts": ("typescript", typescript_parser.analyze),
    ".tsx": ("typescript", lambda before, after: typescript_parser.analyze(before, after, tsx=True)),
    ".json": ("json", json_parser.analyze),
    ".yaml": ("yaml", yaml_parser.analyze),
    ".yml": ("yaml", yaml_parser.analyze),
    ".csv": ("csv", delimited_parser.analyze),
    ".tsv": ("tsv", lambda before, after: delimited_parser.analyze(before, after, delimiter="\t")),
    ".sql": ("sql", sql_parser.analyze),
}

def get_parser(path: str):
    return PARSERS.get(Path(path).suffix.lower())
