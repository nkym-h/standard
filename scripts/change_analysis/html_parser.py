"""HTML structural change analysis."""

from html.parser import HTMLParser
from .compare import compare


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.elements = []

    def handle_starttag(self, tag, attrs):
        attributes = tuple(sorted((key, value or "") for key, value in attrs))
        self.elements.append(repr((tag, attributes)))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def _elements(data: bytes | None) -> list[str]:
    if data is None:
        return []
    parser = _Parser()
    parser.feed(data.decode("utf-8"))
    parser.close()
    return parser.elements


def analyze(before: bytes | None, after: bytes | None) -> dict:
    """Compare HTML start tags and attributes as multisets."""
    result = compare(_elements(before), _elements(after))
    result["diagnostics"] = []
    return result
