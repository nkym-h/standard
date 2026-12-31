"""Tree-sitter grammars for supported programming languages."""

import tree_sitter_python
import tree_sitter_javascript
import tree_sitter_typescript
import tree_sitter_c
import tree_sitter_cpp
import tree_sitter_php
import tree_sitter_bash
import tree_sitter_perl
import tree_sitter_powershell


GRAMMARS = {
    "python": tree_sitter_python.language(),
    "javascript": tree_sitter_javascript.language(),
    "typescript": tree_sitter_typescript.language_typescript(),
    "tsx": tree_sitter_typescript.language_tsx(),
    "c": tree_sitter_c.language(),
    "cpp": tree_sitter_cpp.language(),
    "php": tree_sitter_php.language_php(),
    "bash": tree_sitter_bash.language(),
    "perl": tree_sitter_perl.language(),
    "powershell": tree_sitter_powershell.language(),
}

EXTENSIONS = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".hpp": "cpp",
    ".php": "php",
    ".sh": "bash",
    ".bash": "bash",
    ".pl": "perl",
    ".pm": "perl",
    ".ps1": "powershell",
    ".psm1": "powershell",
}
