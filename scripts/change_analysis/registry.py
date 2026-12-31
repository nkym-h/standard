from pathlib import Path
from . import html_parser, css_parser, javascript_parser, typescript_parser, json_parser, yaml_parser, delimited_parser, sql_parser

import tree_sitter_c
import tree_sitter_cpp
import tree_sitter_php
import tree_sitter_bash
from .tree_sitter_parser import analyze as analyze_tree_sitter

from .text_structure_parser import analyze as analyze_text_structure
from .config_parser import analyze as analyze_config

PARSERS = {
    ".pl": ("perl", lambda b,a: analyze_text_structure(b,a,"perl")),
    ".pm": ("perl", lambda b,a: analyze_text_structure(b,a,"perl")),
    ".ps1": ("powershell", lambda b,a: analyze_text_structure(b,a,"powershell")),
    ".psm1": ("powershell", lambda b,a: analyze_text_structure(b,a,"powershell")),
    ".md": ("markdown", lambda b,a: analyze_text_structure(b,a,"markdown")),
    ".markdown": ("markdown", lambda b,a: analyze_text_structure(b,a,"markdown")),
    ".adoc": ("asciidoc", lambda b,a: analyze_text_structure(b,a,"asciidoc")),
    ".asciidoc": ("asciidoc", lambda b,a: analyze_text_structure(b,a,"asciidoc")),
    ".toml": ("toml", lambda b,a: analyze_config(b,a,"toml")),
    ".tf": ("hcl", lambda b,a: analyze_config(b,a,"hcl")),
    ".hcl": ("hcl", lambda b,a: analyze_config(b,a,"hcl")),

    ".c": ("c", lambda b,a: analyze_tree_sitter(b,a,tree_sitter_c.language())),
    ".h": ("c", lambda b,a: analyze_tree_sitter(b,a,tree_sitter_c.language())),
    ".cpp": ("cpp", lambda b,a: analyze_tree_sitter(b,a,tree_sitter_cpp.language())),
    ".cc": ("cpp", lambda b,a: analyze_tree_sitter(b,a,tree_sitter_cpp.language())),
    ".hpp": ("cpp", lambda b,a: analyze_tree_sitter(b,a,tree_sitter_cpp.language())),
    ".php": ("php", lambda b,a: analyze_tree_sitter(b,a,tree_sitter_php.language_php())),
    ".sh": ("shell", lambda b,a: analyze_tree_sitter(b,a,tree_sitter_bash.language())),
    ".bash": ("shell", lambda b,a: analyze_tree_sitter(b,a,tree_sitter_bash.language())),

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
