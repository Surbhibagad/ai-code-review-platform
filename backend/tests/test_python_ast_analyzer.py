"""Unit tests for the deterministic Python AST analyzer."""

from app.analyzers.python_ast_analyzer import PythonASTAnalyzer
from app.schemas.analysis import FindingCategory, SeverityLevel


def test_ast_analyzer_detects_syntax_error() -> None:
    analyzer = PythonASTAnalyzer()
    result = analyzer.analyze("def broken(:\n    pass\n", "broken.py")

    assert result.syntax_valid is False
    assert result.tool_status.executed is True
    assert len(result.findings) == 1
    assert result.findings[0].category == FindingCategory.SYNTAX
    assert result.findings[0].severity == SeverityLevel.CRITICAL
    assert result.findings[0].line_number == 1


def test_ast_analyzer_detects_unused_imports_and_locals() -> None:
    code = (
        "import os\n"
        "from math import sqrt\n\n"
        "def compute(x: int) -> int:\n"
        "    unused_tmp = x * 2\n"
        "    return x + 1\n"
    )
    result = PythonASTAnalyzer().analyze(code, "sample.py")

    rule_ids = {f.rule_id for f in result.findings}
    assert result.syntax_valid is True
    assert "AST-UNUSED-IMPORT" in rule_ids
    assert "AST-UNUSED-VAR" in rule_ids
    unused_msgs = [f.message for f in result.findings if f.rule_id == "AST-UNUSED-IMPORT"]
    assert any("os" in msg for msg in unused_msgs)
    assert any("sqrt" in msg for msg in unused_msgs)


def test_ast_analyzer_detects_bug_risks_and_duplication() -> None:
    code = (
        "def append_bad(val, items=[]):\n"
        "    items.append(val)\n"
        "    return items\n"
        "    x = 1\n\n"
        "def dup_one(a, b):\n"
        "    total = a + b\n"
        "    return total * 2\n\n"
        "def dup_two(a, b):\n"
        "    total = a + b\n"
        "    return total * 2\n\n"
        "def risky(v):\n"
        "    d = {'k': 1, 'k': 2}\n"
        "    try:\n"
        "        return v is 5\n"
        "    except:\n"
        "        return d['k']\n"
    )
    result = PythonASTAnalyzer().analyze(code, "bugs.py")
    rule_ids = {f.rule_id for f in result.findings}

    assert "AST-MUTABLE-DEFAULT" in rule_ids
    assert "AST-UNREACHABLE" in rule_ids
    assert "AST-DUPLICATE-FUNC" in rule_ids
    assert "AST-DUP-DICT-KEY" in rule_ids
    assert "AST-IS-LITERAL" in rule_ids
    assert "AST-BARE-EXCEPT" in rule_ids


def test_ast_analyzer_detects_security_and_performance_patterns() -> None:
    code = (
        "import pickle\n"
        "import subprocess\n\n"
        "api_key = 'hardcoded-secret-value'\n\n"
        "def run_stuff(raw, items):\n"
        "    eval(raw)\n"
        "    pickle.loads(raw)\n"
        "    subprocess.run(raw, shell=True)\n"
        "    out = ''\n"
        "    for item in items:\n"
        "        out += ','\n"
        "    return out\n"
    )
    result = PythonASTAnalyzer().analyze(code, "sec.py")
    rule_ids = {f.rule_id for f in result.findings}

    assert "AST-HARDCODED-SECRET" in rule_ids
    assert "AST-DANGEROUS-EXEC" in rule_ids
    assert "AST-PICKLE-DESERIALIZE" in rule_ids
    assert "AST-SUBPROCESS-SHELL" in rule_ids
    assert "AST-STR-CONCAT-LOOP" in rule_ids
