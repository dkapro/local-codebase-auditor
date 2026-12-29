# tests/sample_bug.py
def calculate_average(numbers: list[float]) -> float:
    """Return the arithmetic mean of a list of numbers."""
    return sum(numbers) / len(numbers)


def greet_user(name: str) -> str:
    """Return a greeting message."""
    return f"Hello, {name}!"