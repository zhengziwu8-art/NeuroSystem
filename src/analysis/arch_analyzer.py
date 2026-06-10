"""
Project architecture analyzer (extracted from step5_architecture_analysis.py).

Provides ProjectAnalyzer that scans project files, builds a module map,
parses imports via AST, detects circular dependencies, and generates a
human-readable architecture report.
"""
from pathlib import Path
import ast
from collections import defaultdict
from typing import Dict, List, Optional

from .code_indexer import is_excluded


class ProjectAnalyzer:
    """Scan a Python project and produce an architecture report.

    Usage::

        analyzer = ProjectAnalyzer(Path("./my_project"))
        analyzer.scan()
        report = analyzer.generate_report()
        print(report)
    """

    def __init__(self, root: Path, exclude_patterns: Optional[List[str]] = None):
        self.root = Path(root)
        self.exclude_patterns = exclude_patterns
        self.modules: Dict[str, Dict] = {}
        self._module_map: Dict[str, str] = {}
        self.dep_graph = defaultdict(set)
        self.reverse_deps = defaultdict(set)

    # ------------------------------------------------------------------
    # Module name helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _rel_path_to_module_name(rel_path: str) -> str:
        name = rel_path.replace("\\", "/")
        if name.endswith(".py"):
            name = name[:-3]
        if name.endswith("/__init__"):
            name = name[:-9]
        return name.replace("/", ".")

    # ------------------------------------------------------------------
    # First pass: build module map
    # ------------------------------------------------------------------

    def _build_module_map(self):
        self.modules = {}
        self._module_map = {}
        for py_file in self.root.rglob("*.py"):
            if is_excluded(py_file, self.root, exclude_patterns=self.exclude_patterns):
                continue
            rel_path = py_file.relative_to(self.root).as_posix()
            module_name = self._rel_path_to_module_name(rel_path)
            self._module_map[module_name] = rel_path
            self.modules[rel_path] = {
                "source": "",
                "imports": [],
                "classes": [],
                "functions": [],
                "line_count": 0,
                "module_name": module_name,
            }

    # ------------------------------------------------------------------
    # Relative import resolver
    # ------------------------------------------------------------------

    def _resolve_relative_import(self, rel_path: str, level: int,
                                 module: Optional[str]) -> Optional[str]:
        current_module = self._rel_path_to_module_name(rel_path)
        parts = current_module.split(".")
        for _ in range(level - 1):
            if parts:
                parts.pop()
            else:
                return None
        if module:
            parts.append(module)
        if not parts:
            return None
        candidate = ".".join(parts)
        return candidate if candidate in self._module_map else None

    @staticmethod
    def _name(node) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            return f"{ProjectAnalyzer._name(node.value)}.{node.attr}"
        return str(node)

    # ------------------------------------------------------------------
    # Second pass: parse imports, classes, functions
    # ------------------------------------------------------------------

    def _analyze_file_imports(self, file_path: Path, rel_path: str):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                source = f.read()
        except Exception:
            return [], [], [], ""
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return [], [], [], source

        imports: List[str] = []
        classes: List[Dict] = []
        functions: List[Dict] = []

        # Collect method names to exclude them from top-level functions
        class_method_names: set = set()
        for cls_node in ast.walk(tree):
            if isinstance(cls_node, ast.ClassDef):
                for item in cls_node.body:
                    if isinstance(item, ast.FunctionDef):
                        class_method_names.add(item.name)

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.level and node.level > 0:
                    resolved = self._resolve_relative_import(
                        rel_path, node.level, node.module
                    )
                    if resolved:
                        imports.append(resolved)
                elif node.module:
                    imports.append(node.module)
            elif isinstance(node, ast.ClassDef):
                methods = [m.name for m in node.body
                           if isinstance(m, ast.FunctionDef)]
                classes.append({
                    "name": node.name,
                    "line": node.lineno,
                    "methods": methods,
                    "bases": [self._name(b) for b in node.bases]
                })
            elif isinstance(node, ast.FunctionDef):
                if node.name not in class_method_names:
                    functions.append({
                        "name": node.name,
                        "line": node.lineno,
                        "args": [a.arg for a in node.args.args],
                        "decorators": [
                            d.id for d in node.decorator_list
                            if isinstance(d, ast.Name)
                        ]
                    })

        return imports, classes, functions, source

    # ------------------------------------------------------------------
    # Scan entry point
    # ------------------------------------------------------------------

    def scan(self):
        """Two-pass scan: (1) module map (2) parse imports & symbols."""
        self._build_module_map()

        for rel_path in list(self.modules.keys()):
            py_file = self.root / rel_path
            imports, classes, functions, source = self._analyze_file_imports(
                py_file, rel_path
            )
            line_count = len(source.splitlines()) if source else 0
            self.modules[rel_path] = {
                "source": source,
                "imports": imports,
                "classes": classes,
                "functions": functions,
                "line_count": line_count,
                "module_name": self._module_map.get(rel_path, rel_path),
            }
            for imp in imports:
                if imp in self._module_map:
                    self.dep_graph[rel_path].add(imp)

        # Reverse deps
        self.reverse_deps = defaultdict(set)
        for mod, deps in self.dep_graph.items():
            for dep in deps:
                dep_path = self._module_map.get(dep)
                if dep_path and dep_path in self.modules:
                    self.reverse_deps[dep_path].add(mod)

    # ------------------------------------------------------------------
    # Circular dependency detection (DFS)
    # ------------------------------------------------------------------

    def detect_circular(self) -> List[List[str]]:
        """Return a list of cycles (each cycle is a list of module names)."""
        circular = []
        visited = set()
        stack: List[str] = []

        def dfs(mod: str):
            if mod in stack:
                cycle = stack[stack.index(mod):] + [mod]
                circular.append(cycle)
                return
            if mod in visited or mod not in self.modules:
                return
            visited.add(mod)
            stack.append(mod)
            for dep in self.dep_graph.get(mod, set()):
                dep_path = self._module_map.get(dep)
                if dep_path:
                    dfs(dep_path)
            stack.pop()

        for mod in self.modules:
            dfs(mod)
        return circular

    # ------------------------------------------------------------------
    # Report generation
    # ------------------------------------------------------------------

    def generate_report(self) -> str:
        """Produce a Markdown architecture report."""
        report: List[str] = []
        report.append("# 项目架构分析报告\n")
        report.append(f"**分析根目录**: {self.root}")
        report.append(f"**模块总数**: {len(self.modules)}")
        total_lines = sum(m["line_count"] for m in self.modules.values())
        report.append(f"**总代码行数**: {total_lines}")
        total_classes = sum(len(m["classes"]) for m in self.modules.values())
        total_funcs = sum(len(m["functions"]) for m in self.modules.values())
        report.append(f"**独立类数量**: {total_classes}")
        report.append(f"**独立函数数量**: {total_funcs}\n")

        report.append("## 模块清单\n")
        for rel_path, info in self.modules.items():
            mod_name = info.get("module_name", rel_path)
            report.append(
                f"### {mod_name} (`{rel_path}`, {info['line_count']} 行)"
            )
            if info['classes']:
                for c in info['classes']:
                    report.append(
                        f"- **类** `{c['name']}` (行 {c['line']}), "
                        f"方法: {', '.join(c['methods'])}"
                    )
            if info['functions']:
                for f in info['functions']:
                    report.append(
                        f"- **函数** `{f['name']}` (行 {f['line']}), "
                        f"参数: {f['args']}"
                    )
            report.append("")

        report.append("## 模块间依赖关系\n")
        for mod, deps in self.dep_graph.items():
            mod_label = self.modules.get(mod, {}).get("module_name", mod)
            project_deps = []
            for d in deps:
                d_path = self._module_map.get(d)
                if d_path and d_path in self.modules:
                    project_deps.append(
                        self.modules[d_path].get("module_name", d)
                    )
            if project_deps:
                report.append(f"- `{mod_label}` 依赖: {', '.join(project_deps)}")
        report.append("")

        circular = self.detect_circular()
        if circular:
            report.append("## ⚠️ 循环依赖警告")
            for cycle in circular:
                report.append(f"- {' → '.join(cycle)}")
        else:
            report.append("## ✅ 未检测到循环依赖")
        report.append("")

        long_files = [
            (m, info["line_count"])
            for m, info in self.modules.items()
            if info["line_count"] > 300
        ]
        if long_files:
            report.append("## 过长文件（>300行）")
            for m, cnt in long_files:
                label = self.modules[m].get("module_name", m)
                report.append(f"- `{label}` (`{m}`): {cnt} 行")
        return "\n".join(report)
