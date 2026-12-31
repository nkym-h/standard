from tree_sitter import Language, Parser
import tree_sitter_javascript
from .compare import compare

def _nodes(data):
    if data is None: return []
    tree=Parser(Language(tree_sitter_javascript.language())).parse(data)
    if tree.root_node.has_error: raise ValueError("JavaScript syntax error")
    return [node.type + ":" + data[node.start_byte:node.end_byte].decode("utf-8", errors="replace") if node.child_count == 0 else node.type for node in _walk(tree.root_node)]

def _walk(node):
    yield node
    for child in node.children: yield from _walk(child)

def analyze(before, after):
    result=compare(_nodes(before), _nodes(after)); result["diagnostics"]=[]; return result
