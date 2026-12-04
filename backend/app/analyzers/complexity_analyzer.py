"""Cyclomatic and heuristic algorithmic complexity analyzer for Python code."""

import ast
from dataclasses import dataclass

from radon.complexity import cc_rank, cc_visit
from radon.metrics import mi_visit

from app.schemas.analysis import (
    AnalysisFinding,
    ComplexitySummary,
    FindingCategory,
    FunctionComplexity,
    SeverityLevel,
    ToolExecutionStatus,
)

_HIGH_COMPLEXITY_THRESHOLD = 10


@dataclass(slots=True)
class ComplexityAnalysisResult:
    """Combined complexity summary, tool status, and complexity-related findings."""

    summary: ComplexitySummary
    tool_status: ToolExecutionStatus
    findings: list[AnalysisFinding]


class PythonComplexityAnalyzer:
    """Computes Radon cyclomatic complexity and AST-based Big-O heuristics."""

    tool_name = "complexity"

    def analyze(self, source_code: str) -> ComplexityAnalysisResult:
        """Analyze function-level complexity; returns empty summary on syntax errors."""
        try:
            tree = ast.parse(source_code)
        except SyntaxError:
            return ComplexityAnalysisResult(
                summary=ComplexitySummary(
                    total_functions=0,
                    max_cyclomatic_complexity=0,
                    average_cyclomatic_complexity=0.0,
                    maintainability_index=None,
                    functions=[],
                ),
                tool_status=ToolExecutionStatus(
                    tool_name=self.tool_name,
                    available=True,
                    executed=False,
                    findings_count=0,
                    note="Skipped complexity analysis due to Python syntax error.",
                ),
                findings=[],
            )

        cc_blocks = cc_visit(source_code)
        cc_map: dict[tuple[str, int], int] = {
            (block.name, block.lineno): int(block.complexity) for block in cc_blocks
        }
        try:
            maintainability = round(float(mi_visit(source_code, multi=True)), 2)
        except (ValueError, SyntaxError, ZeroDivisionError):
            maintainability = None

        functions: list[FunctionComplexity] = []
        findings: list[AnalysisFinding] = []

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            cyclomatic = cc_map.get((node.name, node.lineno), 1)
            rank = cc_rank(cyclomatic)
            loop_depth = _max_loop_depth(node)
            recursive_calls = _count_direct_recursive_calls(node)
            has_recursion = recursive_calls > 0
            inefficient = _detect_inefficient_patterns(node, loop_depth)

            est_time, est_space, assumptions = _estimate_big_o(
                loop_depth=loop_depth,
                recursive_calls=recursive_calls,
                node=node,
            )

            end_line = getattr(node, "end_lineno", node.lineno) or node.lineno
            functions.append(
                FunctionComplexity(
                    name=node.name,
                    line_number=node.lineno,
                    end_line_number=end_line,
                    cyclomatic_complexity=cyclomatic,
                    complexity_rank=rank,
                    max_loop_depth=loop_depth,
                    has_recursion=has_recursion,
                    recursive_call_count=recursive_calls,
                    estimated_time_complexity=est_time,
                    estimated_space_complexity=est_space,
                    is_heuristic=True,
                    assumptions=assumptions,
                    inefficient_patterns=inefficient,
                )
            )

            if cyclomatic >= _HIGH_COMPLEXITY_THRESHOLD:
                findings.append(
                    AnalysisFinding(
                        source_tool=self.tool_name,
                        category=FindingCategory.COMPLEXITY,
                        severity=(
                            SeverityLevel.HIGH
                            if cyclomatic >= 15
                            else SeverityLevel.MEDIUM
                        ),
                        line_number=node.lineno,
                        rule_id="COMPLEXITY-CC",
                        message=(
                            f"Function '{node.name}' has high cyclomatic complexity "
                            f"({cyclomatic}, rank {rank})."
                        ),
                        suggestion="Decompose branching logic into smaller, single-purpose helper functions.",
                    )
                )

            if loop_depth >= 3:
                findings.append(
                    AnalysisFinding(
                        source_tool=self._tool_name_safe(),
                        category=FindingCategory.PERFORMANCE,
                        severity=SeverityLevel.MEDIUM,
                        line_number=node.lineno,
                        rule_id="COMPLEXITY-NESTED-LOOPS",
                        message=(
                            f"Function '{node.name}' contains {loop_depth} nested loops "
                            f"(heuristic estimate: {est_time})."
                        ),
                        suggestion="Consider hash-map indexing, sorting, or sliding-window techniques to reduce nesting.",
                    )
                )

        functions.sort(key=lambda fn: fn.line_number)
        max_cc = max((fn.cyclomatic_complexity for fn in functions), default=0)
        avg_cc = (
            round(sum(fn.cyclomatic_complexity for fn in functions) / len(functions), 2)
            if functions
            else 0.0
        )

        return ComplexityAnalysisResult(
            summary=ComplexitySummary(
                total_functions=len(functions),
                max_cyclomatic_complexity=max_cc,
                average_cyclomatic_complexity=avg_cc,
                maintainability_index=maintainability,
                functions=functions,
            ),
            tool_status=ToolExecutionStatus(
                tool_name=self.tool_name,
                available=True,
                executed=True,
                findings_count=len(findings),
            ),
            findings=findings,
        )

    def _tool_name_safe(self) -> str:
        return self.tool_name


def _max_loop_depth(node: ast.AST, current_depth: int = 0) -> int:
    max_depth = current_depth
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(child, (ast.For, ast.AsyncFor, ast.While)):
            max_depth = max(max_depth, _max_loop_depth(child, current_depth + 1))
        else:
            max_depth = max(max_depth, _max_loop_depth(child, current_depth))
    return max_depth


def _count_direct_recursive_calls(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    count = 0
    for child in ast.walk(node):
        if child is not node and isinstance(
            child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        ):
            continue
        if (
            isinstance(child, ast.Call)
            and isinstance(child.func, ast.Name)
            and child.func.id == node.name
        ):
            count += 1
    return count


def _detect_inefficient_patterns(
    node: ast.FunctionDef | ast.AsyncFunctionDef, loop_depth: int
) -> list[str]:
    patterns: list[str] = []
    if loop_depth >= 2:
        patterns.append(f"Nested loop structure (depth {loop_depth})")

    for child in ast.walk(node):
        if (
            isinstance(child, ast.Call)
            and isinstance(child.func, ast.Name)
            and child.func.id == "sorted"
            and loop_depth >= 1
        ):
            patterns.append("Sorting called inside function with loop structure")
            break
    return patterns


def _estimate_big_o(
    *,
    loop_depth: int,
    recursive_calls: int,
    node: ast.FunctionDef | ast.AsyncFunctionDef,
) -> tuple[str, str, list[str]]:
    assumptions = [
        "Assumes loop bounds scale linearly with input size n unless constant-bounded.",
        "Does not trace hidden complexity inside external/helper function calls.",
    ]

    has_sort = any(
        isinstance(child, ast.Call)
        and (
            (isinstance(child.func, ast.Name) and child.func.id == "sorted")
            or (isinstance(child.func, ast.Attribute) and child.func.attr == "sort")
        )
        for child in ast.walk(node)
    )
    allocates_2d_or_collection = any(
        isinstance(child, (ast.ListComp, ast.SetComp, ast.DictComp, ast.List, ast.Dict, ast.Set))
        for child in ast.walk(node)
    )

    if recursive_calls >= 2:
        time_est = "O(2^n) (heuristic branching recursion)"
        space_est = "O(n) call stack (heuristic)"
        assumptions.append(
            "Multiple direct recursive calls detected; exponential unless memoized or divide-and-conquer."
        )
    elif recursive_calls == 1:
        time_est = "O(n) / O(log n) (heuristic single recursion)"
        space_est = "O(n) / O(log n) call stack (heuristic)"
        assumptions.append(
            "Single recursive call detected; O(log n) if input halves per step, O(n) if linear."
        )
    elif loop_depth == 0:
        time_est = "O(n log n) (heuristic due to sort)" if has_sort else "O(1) (heuristic)"
        space_est = "O(n) (heuristic)" if allocates_2d_or_collection else "O(1) (heuristic)"
    elif loop_depth == 1:
        time_est = "O(n log n) (heuristic)" if has_sort else "O(n) (heuristic)"
        space_est = "O(n) (heuristic)" if allocates_2d_or_collection else "O(1) (heuristic)"
    elif loop_depth == 2:
        time_est = "O(n^2) (heuristic)"
        space_est = "O(n) (heuristic)" if allocates_2d_or_collection else "O(1) (heuristic)"
    else:
        time_est = f"O(n^{loop_depth}) (heuristic)"
        space_est = "O(n) (heuristic)" if allocates_2d_or_collection else "O(1) (heuristic)"

    return time_est, space_est, assumptions
