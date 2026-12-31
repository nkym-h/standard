from tree_sitter import Language, Parser
import tree_sitter_typescript
from .compare import compare
from .javascript_parser import _walk

def _nodes(data, tsx=False):
    if data is None: return []
    tree=Parser(Language(tree_sitter_typescript.language_tsx() if tsx else tree_sitter_typescript.language_typescript())).parse(data)
    if tree.root_node.has_error: raise ValueError("TypeScript syntax error")
    return [node.type + ":" + data[node.start_byte:node.end_byte].decode("utf-8", errors="replace") if node.child_count == 0 else node.type for node in _walk(tree.root_node)]

def analyze(before, after, tsx=False):
    result=compare(_nodes(before, tsx), _nodes(after, tsx)); result["diagnostics"]=[]; return result
