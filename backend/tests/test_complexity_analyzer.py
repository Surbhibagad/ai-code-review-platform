"""Unit tests for Radon and AST heuristic complexity analysis."""

from app.analyzers.complexity_analyzer import PythonComplexityAnalyzer
from app.schemas.analysis import FindingCategory


def test_complexity_analyzer_handles_loops_and_recursion() -> None:
    code = (
        "def constant_fn(x):\n"
        "    return x + 1\n\n"
        "def quadratic_fn(nums):\n"
        "    total = 0\n"
        "    for i in nums:\n"
        "        for j in nums:\n"
        "            total += i + j\n"
        "    return total\n\n"
        "def cubic_fn(n):\n"
        "    c = 0\n"
        "    for i in range(n):\n"
        "        for j in range(n):\n"
        "            for k in range(n):\n"
        "                c += 1\n"
        "    return c\n\n"
        "def fib(n):\n"
        "    if n <= 1:\n"
        "        return n\n"
        "    return fib(n - 1) + fib(n - 2)\n"
    )
    result = PythonComplexityAnalyzer().analyze(code)
    by_name = {fn.name: fn for fn in result.summary.functions}

    assert result.tool_status.executed is True
    assert result.summary.total_functions == 4
    assert by_name["constant_fn"].estimated_time_complexity.startswith("O(1)")
    assert by_name["quadratic_fn"].max_loop_depth == 2
    assert by_name["quadratic_fn"].estimated_time_complexity.startswith("O(n^2)")
    assert by_name["cubic_fn"].max_loop_depth == 3
    assert by_name["cubic_fn"].estimated_time_complexity.startswith("O(n^3)")
    assert by_name["fib"].has_recursion is True
    assert by_name["fib"].recursive_call_count == 2
    assert "O(2^n)" in by_name["fib"].estimated_time_complexity
    assert by_name["fib"].is_heuristic is True
    assert any(f.rule_id == "COMPLEXITY-NESTED-LOOPS" for f in result.findings)


def test_complexity_analyzer_flags_high_cyclomatic_complexity() -> None:
    branches = "\n".join(f"    if x == {i}:\n        return {i}" for i in range(12))
    code = f"def many_branches(x):\n{branches}\n    return -1\n"

    result = PythonComplexityAnalyzer().analyze(code)

    assert result.summary.max_cyclomatic_complexity >= 12
    assert any(
        f.category == FindingCategory.COMPLEXITY and f.rule_id == "COMPLEXITY-CC"
        for f in result.findings
    )


def test_complexity_analyzer_skips_on_syntax_error() -> None:
    result = PythonComplexityAnalyzer().analyze("def bad(:\n  pass\n")

    assert result.tool_status.executed is False
    assert result.summary.total_functions == 0
    assert result.findings == []
