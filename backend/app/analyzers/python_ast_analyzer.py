"""Deterministic Python AST analyzer for syntax, bug risks, duplication, and security."""

import ast
import hashlib
from collections import defaultdict

from app.analyzers.base import AnalyzerOutput, BaseCodeAnalyzer
from app.schemas.analysis import (
    AnalysisFinding,
    FindingCategory,
    SeverityLevel,
    ToolExecutionStatus,
)

_SECRET_VAR_KEYWORDS = ("password", "passwd", "secret", "api_key", "token", "private_key")


class PythonASTAnalyzer(BaseCodeAnalyzer):
    """Analyzes Python source code using the built-in `ast` module."""

    @property
    def tool_name(self) -> str:
        return "python_ast"

    def analyze(self, source_code: str, filename: str) -> AnalyzerOutput:
        """Parse and traverse Python AST to produce deterministic findings."""
        try:
            tree = ast.parse(source_code, filename=filename)
        except SyntaxError as exc:
            finding = AnalysisFinding(
                source_tool=self.tool_name,
                category=FindingCategory.SYNTAX,
                severity=SeverityLevel.CRITICAL,
                line_number=exc.lineno or 1,
                column_number=exc.offset or 1,
                rule_id="AST-SYNTAX",
                message=f"SyntaxError: {exc.msg}",
                suggestion="Fix the Python syntax error before running full static or runtime checks.",
                is_deterministic=True,
            )
            return AnalyzerOutput(
                tool_status=ToolExecutionStatus(
                    tool_name=self.tool_name,
                    available=True,
                    executed=True,
                    findings_count=1,
                    note="Syntax error prevented full AST traversal.",
                ),
                findings=[finding],
                syntax_valid=False,
            )

        visitor = _PythonASTVisitor(self.tool_name)
        visitor.visit(tree)
        findings = visitor.finalize_findings()

        return AnalyzerOutput(
            tool_status=ToolExecutionStatus(
                tool_name=self.tool_name,
                available=True,
                executed=True,
                findings_count=len(findings),
            ),
            findings=findings,
            syntax_valid=True,
        )


class _PythonASTVisitor(ast.NodeVisitor):
    """Single-pass AST visitor collecting imports, locals, bug risks, and structural hashes."""

    def __init__(self, tool_name: str) -> None:
        self._tool_name = tool_name
        self.findings: list[AnalysisFinding] = []
        self._imported_names: dict[str, int] = {}
        self._used_root_names: set[str] = set()
        self._loop_depth = 0
        self._function_hashes: dict[str, list[tuple[str, int]]] = defaultdict(list)

    def finalize_findings(self) -> list[AnalysisFinding]:
        """Emit findings that require module-wide aggregation after traversal."""
        for name, lineno in sorted(self._imported_names.items(), key=lambda item: item[1]):
            if name not in self._used_root_names and not name.startswith("_"):
                self.findings.append(
                    AnalysisFinding(
                        source_tool=self._tool_name,
                        category=FindingCategory.UNUSED_CODE,
                        severity=SeverityLevel.LOW,
                        line_number=lineno,
                        rule_id="AST-UNUSED-IMPORT",
                        message=f"Imported symbol '{name}' appears unused in this module.",
                        suggestion=f"Remove unused import '{name}' if it is not re-exported.",
                    )
                )

        for locations in self._function_hashes.values():
            if len(locations) > 1:
                names = ", ".join(f"{fn} (line {ln})" for fn, ln in locations)
                first_line = locations[0][1]
                for fn, ln in locations[1:]:
                    self.findings.append(
                        AnalysisFinding(
                            source_tool=self._tool_name,
                            category=FindingCategory.DUPLICATION,
                            severity=SeverityLevel.MEDIUM,
                            line_number=ln,
                            rule_id="AST-DUPLICATE-FUNC",
                            message=(
                                f"Function '{fn}' has an identical normalized AST body to "
                                f"an earlier function ({names})."
                            ),
                            suggestion="Extract shared logic into a single reusable helper function.",
                        )
                    )
                    _ = first_line  # preserved for readability

        return self.findings

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            bound_name = alias.asname or alias.name.split(".")[0]
            self._imported_names.setdefault(bound_name, node.lineno)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module == "__future__":
            return
        for alias in node.names:
            if alias.name == "*":
                self.findings.append(
                    AnalysisFinding(
                        source_tool=self._tool_name,
                        category=FindingCategory.CODE_QUALITY,
                        severity=SeverityLevel.MEDIUM,
                        line_number=node.lineno,
                        rule_id="AST-WILDCARD-IMPORT",
                        message=f"Wildcard import 'from {node.module} import *' obscures namespace.",
                        suggestion="Import only the explicit symbols you need.",
                    )
                )
            else:
                bound_name = alias.asname or alias.name
                self._imported_names.setdefault(bound_name, node.lineno)
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Load):
            self._used_root_names.add(node.id)
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._inspect_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._inspect_function(node)

    def _inspect_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self._check_mutable_defaults(node)
        self._check_unreachable_statements(node.body)
        self._record_structural_hash(node)
        self._check_unused_locals(node)
        self.generic_visit(node)

    def _check_mutable_defaults(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> None:
        defaults = list(node.args.defaults) + [
            d for d in node.args.kw_defaults if d is not None
        ]
        for default in defaults:
            is_mutable_call = (
                isinstance(default, ast.Call)
                and isinstance(default.func, ast.Name)
                and default.func.id in {"list", "dict", "set"}
            )
            if isinstance(default, (ast.List, ast.Dict, ast.Set)) or is_mutable_call:
                self.findings.append(
                    AnalysisFinding(
                        source_tool=self._tool_name,
                        category=FindingCategory.BUG_RISK,
                        severity=SeverityLevel.HIGH,
                        line_number=default.lineno,
                        rule_id="AST-MUTABLE-DEFAULT",
                        message=(
                            f"Function '{node.name}' uses a mutable default argument, "
                            "which is shared across calls."
                        ),
                        suggestion="Default to None and initialize a fresh container inside the function.",
                    )
                )

    def _check_unreachable_statements(self, body: list[ast.stmt]) -> None:
        terminated = False
        for stmt in body:
            if terminated:
                self.findings.append(
                    AnalysisFinding(
                        source_tool=self._tool_name,
                        category=FindingCategory.BUG_RISK,
                        severity=SeverityLevel.MEDIUM,
                        line_number=stmt.lineno,
                        rule_id="AST-UNREACHABLE",
                        message="Unreachable statement detected after return/raise/break/continue.",
                        suggestion="Remove dead code or fix control-flow branching.",
                    )
                )
                break
            if isinstance(stmt, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
                terminated = True
            for child_attr in ("body", "orelse", "finalbody"):
                child_block = getattr(stmt, child_attr, None)
                if isinstance(child_block, list):
                    self._check_unreachable_statements(child_block)

    def _record_structural_hash(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> None:
        # Ignore trivial 1-statement stubs (e.g., `pass`) from duplication warnings.
        stmts = [
            stmt
            for stmt in node.body
            if not (
                isinstance(stmt, ast.Expr)
                and isinstance(stmt.value, ast.Constant)
                and isinstance(stmt.value.value, str)
            )
        ]
        if len(stmts) < 2:
            return
        dumped = "|".join(ast.dump(stmt, include_attributes=False) for stmt in stmts)
        digest = hashlib.sha256(dumped.encode("utf-8")).hexdigest()
        self._function_hashes[digest].append((node.name, node.lineno))

    def _check_unused_locals(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> None:
        assigned: dict[str, int] = {}
        loaded: set[str] = set()
        nonlocal_or_global: set[str] = set()

        for child in ast.walk(node):
            if child is not node and isinstance(
                child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
            ):
                continue
            if isinstance(child, (ast.Global, ast.Nonlocal)):
                nonlocal_or_global.update(child.names)
            elif isinstance(child, ast.Name):
                if isinstance(child.ctx, ast.Store):
                    assigned.setdefault(child.id, child.lineno)
                elif isinstance(child.ctx, ast.Load):
                    loaded.add(child.id)

        for var_name, lineno in assigned.items():
            if (
                var_name not in loaded
                and var_name not in nonlocal_or_global
                and not var_name.startswith("_")
            ):
                self.findings.append(
                    AnalysisFinding(
                        source_tool=self._tool_name,
                        category=FindingCategory.UNUSED_CODE,
                        severity=SeverityLevel.LOW,
                        line_number=lineno,
                        rule_id="AST-UNUSED-VAR",
                        message=(
                            f"Local variable '{var_name}' in '{node.name}' is assigned "
                            "but never read."
                        ),
                        suggestion=f"Use '{var_name}', remove it, or prefix with '_' if intentional.",
                    )
                )

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.type is None:
            self.findings.append(
                AnalysisFinding(
                    source_tool=self._tool_name,
                    category=FindingCategory.BUG_RISK,
                    severity=SeverityLevel.MEDIUM,
                    line_number=node.lineno,
                    rule_id="AST-BARE-EXCEPT",
                    message="Bare 'except:' catches SystemExit and KeyboardInterrupt.",
                    suggestion="Catch a specific exception class such as 'except Exception as exc:'.",
                )
            )
        self.generic_visit(node)

    def visit_Compare(self, node: ast.Compare) -> None:
        for op, comparator in zip(node.ops, node.comparators, strict=False):
            if (
                isinstance(op, (ast.Is, ast.IsNot))
                and isinstance(comparator, ast.Constant)
                and comparator.value not in (None, True, False)
            ):
                self.findings.append(
                    AnalysisFinding(
                        source_tool=self._tool_name,
                        category=FindingCategory.BUG_RISK,
                        severity=SeverityLevel.MEDIUM,
                        line_number=node.lineno,
                        rule_id="AST-IS-LITERAL",
                        message="Identity operator 'is'/'is not' used with a non-singleton literal.",
                        suggestion="Use '==' or '!=' for value equality comparison.",
                    )
                )
        self.generic_visit(node)

    def visit_Dict(self, node: ast.Dict) -> None:
        seen_keys: set[object] = set()
        for key in node.keys:
            if isinstance(key, ast.Constant) and isinstance(
                key.value, (str, int, float, bool, type(None))
            ):
                if key.value in seen_keys:
                    self.findings.append(
                        AnalysisFinding(
                            source_tool=self._tool_name,
                            category=FindingCategory.BUG_RISK,
                            severity=SeverityLevel.MEDIUM,
                            line_number=key.lineno,
                            rule_id="AST-DUP-DICT-KEY",
                            message=f"Duplicate dictionary literal key {key.value!r} overwrites earlier entry.",
                            suggestion="Remove or rename the duplicate dictionary key.",
                        )
                    )
                seen_keys.add(key.value)
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            val = node.value.value.strip()
            if val:
                for target in node.targets:
                    if isinstance(target, ast.Name) and any(
                        kw in target.id.lower() for kw in _SECRET_VAR_KEYWORDS
                    ):
                        self.findings.append(
                            AnalysisFinding(
                                source_tool=self._tool_name,
                                category=FindingCategory.SECURITY,
                                severity=SeverityLevel.HIGH,
                                line_number=node.lineno,
                                rule_id="AST-HARDCODED-SECRET",
                                message=f"Possible hardcoded secret assigned to '{target.id}'.",
                                suggestion="Load secrets from environment variables instead of source code.",
                            )
                        )
        self.generic_visit(node)

    def visit_For(self, node: ast.For) -> None:
        self._loop_depth += 1
        self.generic_visit(node)
        self._loop_depth -= 1

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        self._loop_depth += 1
        self.generic_visit(node)
        self._loop_depth -= 1

    def visit_While(self, node: ast.While) -> None:
        self._loop_depth += 1
        self.generic_visit(node)
        self._loop_depth -= 1

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        if (
            self._loop_depth > 0
            and isinstance(node.op, ast.Add)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            self.findings.append(
                AnalysisFinding(
                    source_tool=self._tool_name,
                    category=FindingCategory.PERFORMANCE,
                    severity=SeverityLevel.LOW,
                    line_number=node.lineno,
                    rule_id="AST-STR-CONCAT-LOOP",
                    message="String concatenation with '+=' inside a loop can degrade to O(n^2).",
                    suggestion="Collect fragments in a list and join once with ''.join(parts).",
                )
            )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        func_name = _extract_call_name(node.func)
        if func_name in {"eval", "exec"}:
            self.findings.append(
                AnalysisFinding(
                    source_tool=self._tool_name,
                    category=FindingCategory.SECURITY,
                    severity=SeverityLevel.CRITICAL,
                    line_number=node.lineno,
                    rule_id="AST-DANGEROUS-EXEC",
                    message=f"Dangerous dynamic code execution via '{func_name}()'.",
                    suggestion="Avoid eval()/exec(); use ast.literal_eval() or explicit parsing.",
                )
            )
        elif func_name in {"pickle.loads", "pickle.load"}:
            self.findings.append(
                AnalysisFinding(
                    source_tool=self._tool_name,
                    category=FindingCategory.SECURITY,
                    severity=SeverityLevel.HIGH,
                    line_number=node.lineno,
                    rule_id="AST-PICKLE-DESERIALIZE",
                    message=f"Unsafe deserialization via '{func_name}()' can execute arbitrary code.",
                    suggestion="Use JSON or another data-only serialization format for untrusted data.",
                )
            )
        elif func_name.startswith("subprocess.") and any(
            kw.arg == "shell"
            and isinstance(kw.value, ast.Constant)
            and kw.value.value is True
            for kw in node.keywords
        ):
            self.findings.append(
                AnalysisFinding(
                    source_tool=self._tool_name,
                    category=FindingCategory.SECURITY,
                    severity=SeverityLevel.HIGH,
                    line_number=node.lineno,
                    rule_id="AST-SUBPROCESS-SHELL",
                    message=f"'{func_name}(..., shell=True)' exposes command-injection risk.",
                    suggestion="Pass an argument list with shell=False.",
                )
            )
        self.generic_visit(node)


def _extract_call_name(func: ast.expr) -> str:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        return f"{func.value.id}.{func.attr}"
    return ""
