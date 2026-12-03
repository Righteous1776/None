#!/usr/bin/env python3
"""audit.py — 一个零依赖的依赖审计器。

它只回答一个问题：这段代码依赖了什么？

用法:
    python3 audit.py PATH [PATH ...]
    python3 audit.py PATH --allow requests --json

退出码:
    0  干净（无未声明的第三方依赖）
    1  存在未声明的第三方依赖
    2  用法错误、路径不存在或源码无法解析
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path

VERSION = "1.0.0"

STDLIB = frozenset(sys.stdlib_module_names) | frozenset(sys.builtin_module_names)
SKIP_DIRS = {
    ".git", ".hg", ".svn", "__pycache__", ".venv", "venv", "env",
    "node_modules", "build", "dist", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    # 第三方代码的老巢：从项目根审计时没有理由走进去
    "site-packages", "dist-packages",
}
OPTIONAL_GUARDS = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}


@dataclass(frozen=True)
class Finding:
    """一次模块引用。"""

    file: str
    line: int
    module: str
    root: str
    kind: str      # stdlib | local | third-party
    optional: bool  # 位于 try/except ImportError 或 if TYPE_CHECKING 中

    def as_dict(self) -> dict:
        return {
            "file": self.file,
            "line": self.line,
            "module": self.module,
            "root": self.root,
            "kind": self.kind,
            "optional": self.optional,
        }


# ---------------------------------------------------------------- 收集


def iter_python_files(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        if path.is_file():
            if path.suffix == ".py":
                files.append(path)
            continue
        for child in sorted(path.rglob("*.py")):
            if any(part in SKIP_DIRS for part in child.parts):
                continue
            files.append(child)
    return files


def _is_type_checking(test: ast.expr) -> bool:
    if isinstance(test, ast.Name):
        return test.id == "TYPE_CHECKING"
    if isinstance(test, ast.Attribute):
        return test.attr == "TYPE_CHECKING"
    return False


def _guards_import_error(handlers: list[ast.ExceptHandler]) -> bool:
    for handler in handlers:
        if handler.type is None:
            return True
        candidates = (
            handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
        )
        for candidate in candidates:
            name = candidate.id if isinstance(candidate, ast.Name) else getattr(candidate, "attr", "")
            if name in OPTIONAL_GUARDS:
                return True
    return False


def collect_imports(tree: ast.AST) -> list[tuple[str, int, bool]]:
    """返回 (模块名, 行号, 是否可选引用)。"""
    found: list[tuple[str, int, bool]] = []

    def walk(node: ast.AST, optional: bool) -> None:
        for child in ast.iter_child_nodes(node):
            flag = optional
            if isinstance(node, ast.If) and child in node.body and _is_type_checking(node.test):
                flag = True
            if isinstance(node, ast.Try) and child in node.body and _guards_import_error(node.handlers):
                flag = True

            if isinstance(child, ast.Import):
                for alias in child.names:
                    found.append((alias.name, child.lineno, flag))
            elif isinstance(child, ast.ImportFrom):
                module = "." * child.level + (child.module or "")
                found.append((module, child.lineno, flag))

            walk(child, flag)

    walk(tree, False)
    return found


def find_local_roots(files: list[Path], bases: list[Path]) -> set[str]:
    """哪些顶层名字算「本地模块」。"""
    roots = {f.stem for f in files}
    for f in files:
        for parent in f.parents:
            if (parent / "__init__.py").exists():
                roots.add(parent.name)
    for base in bases:
        roots.add(base.name)
        try:
            entries = list(base.iterdir())
        except OSError:
            continue
        for entry in entries:
            if entry.name.startswith("."):
                continue
            if entry.is_dir() and ((entry / "__init__.py").exists() or any(entry.glob("*.py"))):
                roots.add(entry.name)
            elif entry.suffix == ".py":
                roots.add(entry.stem)
    return roots


def classify(module: str, local_roots: set[str]) -> tuple[str, str]:
    if module.startswith("."):
        inner = module.lstrip(".").split(".")[0]
        return "local", inner or "."
    root = module.split(".")[0]
    if root in STDLIB:
        return "stdlib", root
    if root in local_roots:
        return "local", root
    return "third-party", root


# ---------------------------------------------------------------- 审计


def audit(paths: list[Path], allow: set[str]) -> tuple[list[Finding], list[str], int]:
    files = iter_python_files(paths)
    local_roots = find_local_roots(files, [p for p in paths if p.is_dir()])
    findings: list[Finding] = []
    errors: list[str] = []

    try:
        display_base = Path.cwd()
    except OSError:
        display_base = Path("/")

    for path in files:
        try:
            with tokenize.open(path) as handle:
                source = handle.read()
            tree = ast.parse(source, filename=str(path))
        except (OSError, SyntaxError, UnicodeDecodeError) as exc:
            errors.append(f"{path}: {exc}")
            continue
        try:
            shown = str(path.resolve().relative_to(display_base))
        except (ValueError, OSError):
            shown = str(path)
        for module, line, optional in collect_imports(tree):
            kind, root = classify(module, local_roots)
            findings.append(Finding(shown, line, module, root, kind, optional))

    return findings, errors, len(files)


def summarize(findings: list[Finding], allow: set[str]) -> dict:
    counts = {"stdlib": 0, "local": 0, "third-party": 0}
    declared: list[Finding] = []
    violations: list[Finding] = []
    optional_count = 0

    for finding in findings:
        counts[finding.kind] += 1
        if finding.optional:
            optional_count += 1
            continue
        if finding.kind != "third-party":
            continue
        if finding.root in allow:
            declared.append(finding)
        else:
            violations.append(finding)

    if violations:
        verdict = "fail"
    elif declared:
        verdict = "clean-with-declarations"
    else:
        verdict = "clean"

    return {
        "counts": counts,
        "references": len(findings),
        "optional": optional_count,
        "declared": declared,
        "violations": violations,
        "verdict": verdict,
    }


# ---------------------------------------------------------------- 输出


def render_text(summary: dict, files: int, errors: list[str]) -> str:
    counts = summary["counts"]
    file_word = "file" if files == 1 else "files"
    lines = [
        f"None Audit {VERSION}",
        f"scanned {files} {file_word} · {summary['references']} import references",
        f"  stdlib       {counts['stdlib']}",
        f"  local        {counts['local']}",
        f"  third-party  {counts['third-party']}",
    ]
    if summary["optional"]:
        lines.append(f"  optional     {summary['optional']}  (deferred, 不计入违规)")

    if summary["declared"]:
        names = ", ".join(sorted({f.root for f in summary["declared"]}))
        lines.append(f"  declared     {names}")

    if summary["violations"]:
        lines.append("")
        lines.append("violations:")
        for finding in summary["violations"]:
            lines.append(f"  {finding.file}:{finding.line}  {finding.module}")

    lines.append("")
    if summary["verdict"] == "fail":
        lines.append(f"verdict: FAIL — {len(summary['violations'])} 个未声明的第三方依赖")
    elif summary["verdict"] == "clean-with-declarations":
        names = len({f.root for f in summary["declared"]})
        lines.append(f"verdict: CLEAN — 零未声明依赖（{names} 个已声明例外）")
    else:
        lines.append("verdict: CLEAN — 零第三方依赖")

    if errors:
        lines.append("")
        lines.append(f"errors: {len(errors)} 个文件无法解析")
        for error in errors:
            lines.append(f"  {error}")

    return "\n".join(lines)


def render_json(summary: dict, files: int, errors: list[str]) -> str:
    return json.dumps(
        {
            "tool": "audit.py",
            "version": VERSION,
            "files": files,
            "references": summary["references"],
            "counts": summary["counts"],
            "optional": summary["optional"],
            "declared": [f.as_dict() for f in summary["declared"]],
            "violations": [f.as_dict() for f in summary["violations"]],
            "errors": errors,
            "verdict": summary["verdict"],
        },
        ensure_ascii=False,
        indent=2,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="audit.py",
        description="零依赖的依赖审计器：列出所有 import，判定哪些不是标准库或本地模块。",
    )
    parser.add_argument("paths", nargs="+", help="要审计的文件或目录")
    parser.add_argument("--allow", action="append", default=[], metavar="MODULE",
                        help="声明允许的第三方模块，可重复")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--version", action="version", version=f"audit.py {VERSION}")
    args = parser.parse_args(argv)

    paths = [Path(p) for p in args.paths]
    missing = [str(p) for p in paths if not p.exists()]
    if missing:
        print(f"audit.py: 路径不存在: {', '.join(missing)}", file=sys.stderr)
        return 2

    findings, errors, files = audit(paths, set(args.allow))
    summary = summarize(findings, set(args.allow))

    if args.json:
        print(render_json(summary, files, errors))
    else:
        print(render_text(summary, files, errors))

    if summary["verdict"] == "fail":
        return 1
    if errors:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
