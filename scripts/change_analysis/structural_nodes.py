"""Language-specific syntax nodes for common structural observations."""

NODE_TYPES = {
    "python": {
        "functions": {"function_definition"},
        "classes": {"class_definition"},
        "branches": {"if_statement"},
        "loops": {"for_statement", "while_statement"},
    },
    "javascript": {
        "functions": {"function_declaration", "method_definition"},
        "classes": {"class_declaration"},
        "branches": {"if_statement"},
        "loops": {"for_statement", "while_statement", "do_statement", "for_in_statement"},
    },
    "typescript": {
        "functions": {"function_declaration", "method_definition"},
        "classes": {"class_declaration"},
        "branches": {"if_statement"},
        "loops": {"for_statement", "while_statement", "do_statement", "for_in_statement"},
    },
    "tsx": {
        "functions": {"function_declaration", "method_definition"},
        "classes": {"class_declaration"},
        "branches": {"if_statement"},
        "loops": {"for_statement", "while_statement", "do_statement", "for_in_statement"},
    },
    "c": {
        "functions": {"function_definition"},
        "classes": set(),
        "branches": {"if_statement"},
        "loops": {"for_statement", "while_statement", "do_statement"},
    },
    "cpp": {
        "functions": {"function_definition"},
        "classes": {"class_specifier"},
        "branches": {"if_statement"},
        "loops": {"for_statement", "while_statement", "do_statement"},
    },
    "php": {
        "functions": {"function_definition", "method_declaration"},
        "classes": {"class_declaration"},
        "branches": {"if_statement"},
        "loops": {"for_statement", "while_statement", "do_statement", "foreach_statement"},
    },
    "bash": {
        "functions": {"function_definition"},
        "classes": set(),
        "branches": {"if_statement"},
        "loops": {"for_statement", "while_statement", "until_statement"},
    },
    "perl": {
        "functions": {"subroutine_declaration_statement"},
        "classes": set(),
        "branches": {"conditional_statement"},
        "loops": {"for_statement", "foreach_statement", "while_statement"},
    },
    "powershell": {
        "functions": {"function_statement"},
        "classes": set(),
        "branches": {"if_statement"},
        "loops": {"for_statement", "foreach_statement", "while_statement"},
    },
}
