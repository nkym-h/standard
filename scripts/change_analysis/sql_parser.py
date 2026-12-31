import sqlglot
from .compare import compare

def _items(data):
    if data is None: return []
    return [expression.sql() for expression in sqlglot.parse(data.decode("utf-8")) if expression is not None]

def analyze(before, after):
    result=compare(_items(before), _items(after)); result["diagnostics"]=[]; return result
