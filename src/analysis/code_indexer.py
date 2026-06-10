"""
Code indexing via AST chunking (extracted from step5_architecture_analysis.py).

Provides:
- extract_code_chunks(file_path) — split a .py file into function/class/method blocks via AST
- build_project_index(root) — scan a project and return all chunks as a list of dicts
- push_chunks_to_chroma(chunks, chroma_client) — persist to any Chroma collection
- is_excluded(file_path, root) — exclusion check using predefined patterns
"""
from pathlib import Path
import ast
from typing import List, Dict, Optional, Callable

DEFAULT_EXCLUDE_PATTERNS = [
    ".git", "__pycache__", "chroma_memory", "local_model",
    "env", "venv", ".venv", ".env", ".gitignore",
    "_archived",  # archived scripts should not be indexed
    "step1_api_test.py", "step2_memory.py", "step3_longterm_memory.py",
    "step4_file_index.py", "step5_architecture_analysis.py",
]


def is_excluded(file_path: Path, root: Path, exclude_patterns: Optional[List[str]] = None) -> bool:
    patterns = exclude_patterns or DEFAULT_EXCLUDE_PATTERNS
    try:
        rel_path = file_path.relative_to(root).as_posix()
    except Exception:
        rel_path = str(file_path)
    for pattern in patterns:
        if pattern in file_path.parts or rel_path.endswith(pattern):
            return True
    return False


def extract_code_chunks(file_path: Path) -> List[Dict]:
    """Parse a .py file with AST and split into function/class/method chunks.

    Returns a list of dicts, each with keys:
      type, name, start_line, end_line, code, docstring
    """
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            source = f.read()
    except Exception:
        return []

    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    lines = source.splitlines(keepends=True)
    chunks = []

    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.FunctionDef):
            docstring = ast.get_docstring(node) or ""
            start = node.lineno - 1
            end = (node.end_lineno - 1) if getattr(node, 'end_lineno', None) else start
            code_snippet = "".join(lines[start:end+1])
            chunks.append({
                "type": "function",
                "name": node.name,
                "start_line": node.lineno,
                "end_line": node.end_lineno or node.lineno,
                "code": code_snippet,
                "docstring": docstring[:200]
            })
        elif isinstance(node, ast.ClassDef):
            docstring = ast.get_docstring(node) or ""
            start = node.lineno - 1
            end = (node.end_lineno - 1) if getattr(node, 'end_lineno', None) else start
            code_snippet = "".join(lines[start:end+1])
            chunks.append({
                "type": "class",
                "name": node.name,
                "start_line": node.lineno,
                "end_line": node.end_lineno or node.lineno,
                "code": code_snippet,
                "docstring": docstring[:200]
            })
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.FunctionDef):
                    docstring = ast.get_docstring(child) or ""
                    cs = child.lineno - 1
                    ce = (child.end_lineno - 1) if getattr(child, 'end_lineno', None) else cs
                    code_snippet = "".join(lines[cs:ce+1])
                    chunks.append({
                        "type": "method",
                        "name": f"{node.name}.{child.name}",
                        "start_line": child.lineno,
                        "end_line": child.end_lineno or child.lineno,
                        "code": code_snippet,
                        "docstring": docstring[:200]
                    })

    if not chunks and lines:
        chunks.append({
            "type": "module",
            "name": "__main__",
            "start_line": 1,
            "end_line": len(lines),
            "code": source,
            "docstring": ""
        })

    return chunks


def build_project_index(root: Path, exclude_patterns: Optional[List[str]] = None) -> List[Dict]:
    """Scan a project root for .py files and build an in-memory chunk index.

    Returns a flat list of chunk dicts, each enriched with relative_path and filename.
    This index can be passed to push_chunks_to_chroma() for persistence.
    """
    root = Path(root)
    chunks = []
    for py_file in root.rglob("*.py"):
        if is_excluded(py_file, root, exclude_patterns=exclude_patterns):
            continue
        file_chunks = extract_code_chunks(py_file)
        if not file_chunks:
            continue
        rel_path = py_file.relative_to(root).as_posix()
        for chunk in file_chunks:
            entry = {
                "relative_path": rel_path,
                "filename": py_file.name,
                "type": chunk["type"],
                "name": chunk["name"],
                "start_line": chunk["start_line"],
                "end_line": chunk["end_line"],
                "docstring": chunk.get("docstring", ""),
                "code": chunk.get("code", "")
            }
            chunks.append(entry)
    return chunks


def push_chunks_to_chroma(
    chunks: List[Dict],
    chroma_client,
    collection_name: str = "project_code_ast",
    embedding_text_fn: Optional[Callable] = None
) -> bool:
    """Persist code chunks into a Chroma collection (creates/replaces collection).

    Args:
        chunks: output of build_project_index()
        chroma_client: a chromadb.PersistentClient or similar
        collection_name: name of the Chroma collection
        embedding_text_fn: optional callable(chunk_dict) -> str; defaults to
            "{type} {name}: {docstring}\\n{code[:1000]}"

    Returns True on success.
    """
    try:
        try:
            chroma_client.delete_collection(collection_name)
        except Exception:
            pass
        col = chroma_client.create_collection(name=collection_name)
    except Exception as e:
        raise RuntimeError(f"Failed to create chroma collection '{collection_name}': {e}")

    for chunk in chunks:
        text = (
            embedding_text_fn(chunk)
            if embedding_text_fn
            else f"{chunk['type']} {chunk['name']}: {chunk['docstring']}\n{chunk['code'][:1000]}"
        )
        meta = {
            "filename": chunk.get("filename"),
            "relative_path": chunk.get("relative_path"),
            "type": chunk.get("type"),
            "name": chunk.get("name"),
            "start_line": str(chunk.get("start_line", "")),
            "end_line": str(chunk.get("end_line", "")),
        }
        doc_id = f"{chunk['relative_path']}:{chunk['type']}:{chunk['name']}:{chunk['start_line']}"
        try:
            col.add(documents=[text], metadatas=[meta], ids=[doc_id])
        except Exception:
            continue
    return True
