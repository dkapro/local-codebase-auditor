import shutil
import tempfile
import time
from pathlib import Path

from agents.graph import build_graph
from agents.state import AgentState

# 7 realistic Python bugs covering different categories
EVAL_CASES = [
    {
        "id": "zero_div",
        "category": "Edge case",
        "issue": "Division by zero crashes calculate_average when an empty list is passed.",
        "source": (
            "def calculate_average(numbers: list[float]) -> float:\n"
            "    return sum(numbers) / len(numbers)\n"
        ),
        "test": (
            "from target import calculate_average\n\n"
            "def test_non_empty():\n"
            "    assert calculate_average([10, 20, 30]) == 20.0\n\n"
            "def test_empty():\n"
            "    assert calculate_average([]) in (0, 0.0, None)\n"
        ),
    },
    {
        "id": "off_by_one",
        "category": "Loop / index",
        "issue": "sum_range(n) should return the sum of integers from 1 to n inclusive, but it misses n.",
        "source": (
            "def sum_range(n: int) -> int:\n"
            "    total = 0\n"
            "    for i in range(1, n):\n"
            "        total += i\n"
            "    return total\n"
        ),
        "test": (
            "from target import sum_range\n\n"
            "def test_sum_range():\n"
            "    assert sum_range(5) == 15\n"
            "    assert sum_range(1) == 1\n"
            "    assert sum_range(0) == 0\n"
        ),
    },
    {
        "id": "mutable_default",
        "category": "Python gotcha",
        "issue": "append_item shares state across calls because of a mutable default list argument.",
        "source": (
            "def append_item(item, bucket=[]):\n"
            "    bucket.append(item)\n"
            "    return bucket\n"
        ),
        "test": (
            "from target import append_item\n\n"
            "def test_isolation():\n"
            "    a = append_item(1)\n"
            "    b = append_item(2)\n"
            "    assert a == [1]\n"
            "    assert b == [2]\n"
        ),
    },
    {
        "id": "class_method",
        "category": "Class method (AST indent)",
        "issue": "Counter.decrement should not let count go below 0.",
        "source": (
            "class Counter:\n"
            "    def __init__(self, start: int = 0):\n"
            "        self.count = start\n\n"
            "    def decrement(self) -> int:\n"
            "        self.count -= 1\n"
            "        return self.count\n"
        ),
        "test": (
            "from target import Counter\n\n"
            "def test_floor_zero():\n"
            "    c = Counter(1)\n"
            "    assert c.decrement() == 0\n"
            "    assert c.decrement() == 0\n"
        ),
    },
    {
        "id": "decorator_method",
        "category": "Decorator preservation",
        "issue": "MathUtils.safe_div crashes with ZeroDivisionError when b is 0; it should return 0.0.",
        "source": (
            "class MathUtils:\n"
            "    @staticmethod\n"
            "    def safe_div(a: float, b: float) -> float:\n"
            "        return a / b\n"
        ),
        "test": (
            "from target import MathUtils\n\n"
            "def test_safe_div():\n"
            "    assert MathUtils.safe_div(10, 2) == 5.0\n"
            "    assert MathUtils.safe_div(10, 0) == 0.0\n"
        ),
    },
    {
        "id": "key_error",
        "category": "Dict access",
        "issue": "get_port raises KeyError when 'port' is missing; default to 8080.",
        "source": (
            "def get_port(config: dict) -> int:\n"
            "    return config['port']\n"
        ),
        "test": (
            "from target import get_port\n\n"
            "def test_get_port():\n"
            "    assert get_port({'port': 3000}) == 3000\n"
            "    assert get_port({}) == 8080\n"
        ),
    },
    {
        "id": "palindrome_case",
        "category": "String logic",
        "issue": "is_palindrome fails on mixed-case strings and spaces (e.g. 'Race Car').",
        "source": (
            "def is_palindrome(text: str) -> bool:\n"
            "    return text == text[::-1]\n"
        ),
        "test": (
            "from target import is_palindrome\n\n"
            "def test_is_palindrome():\n"
            "    assert is_palindrome('madam') is True\n"
            "    assert is_palindrome('Race Car') is True\n"
            "    assert is_palindrome('hello') is False\n"
        ),
    },
]


def main() -> None:
    graph = build_graph()
    results = []

    print(f"Running {len(EVAL_CASES)} evaluation cases...\n")

    for case in EVAL_CASES:
        tmp_dir = Path(tempfile.mkdtemp(prefix=f"eval_{case['id']}_", dir="."))
        try:
            target_path = tmp_dir / "target.py"
            test_path = tmp_dir / "test_target.py"
            target_path.write_text(case["source"], encoding="utf-8")
            test_path.write_text(case["test"], encoding="utf-8")

            # Use relative POSIX paths so Docker sandbox resolves them cleanly
            rel_target = target_path.resolve().relative_to(Path.cwd().resolve()).as_posix()
            rel_test = test_path.resolve().relative_to(Path.cwd().resolve()).as_posix()

            state = AgentState(
                target_file=rel_target,
                test_file=rel_test,
                issue_description=case["issue"],
            )

            t0 = time.perf_counter()
            out = graph.invoke(state)
            elapsed = time.perf_counter() - t0

            results.append({
                "id": case["id"],
                "category": case["category"],
                "status": out["test_status"].upper(),
                "attempts": out["attempts"],
                "time_s": round(elapsed, 1),
            })
            print(f"  [{out['test_status'].upper():6}] {case['id']:18} | attempts={out['attempts']} | {elapsed:.1f}s")
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    passed = sum(1 for r in results if r["status"] == "PASSED")
    print("\n--- Copy this table into README.md ---\n")
    print("| Case | Category | Status | Attempts | Time (s) |")
    print("| :--- | :--- | :---: | :---: | :---: |")
    for r in results:
        print(f"| `{r['id']}` | {r['category']} | **{r['status']}** | {r['attempts']} | {r['time_s']} |")
    print(f"\n**Pass rate:** {passed}/{len(results)} ({passed / len(results) * 100:.0f}%)")


if __name__ == "__main__":
    main()