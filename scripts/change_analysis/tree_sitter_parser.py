"""Shared Tree-sitter structural change analysis."""

from tree_sitter import Language, Parser
from .compare import compare


def analyze(before, after, grammar):
    parser = Parser(Language(grammar))

    def nodes(data):
        if data is None:
            return []
        tree = parser.parse(data)
        if tree.root_node.has_error:
            raise ValueError("Tree-sitter syntax error")
        result = []
        stack = [tree.root_node]
        while stack:
            node = stack.pop()
            if node.child_count == 0:
                value = data[node.start_byte:node.end_byte].decode("utf-8", errors="replace")
                result.append(node.type + ":" + value)
            else:
                result.append(node.type)
                stack.extend(reversed(node.children))
        return result

    result = compare(nodes(before), nodes(after))
    result["diagnostics"] = []
    return result
