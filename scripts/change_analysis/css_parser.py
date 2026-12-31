import tinycss2
from .compare import compare

def _items(data):
    if data is None: return []
    rules=tinycss2.parse_stylesheet(data.decode("utf-8"), skip_whitespace=True, skip_comments=True)
    return [tinycss2.serialize([r]).strip() for r in rules if r.type!="error"]

def analyze(before, after):
    result=compare(_items(before), _items(after)); result["diagnostics"]=[]; return result
