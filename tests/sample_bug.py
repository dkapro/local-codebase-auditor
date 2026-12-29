# tests/sample_bug.py
def calculate_average(numbers: list[float]) -> float:
    """Return the arithmetic mean of a list of numbers."""
    if not numbers:
        return 0.0  # Return 0.0 for an empty list
    return sum(numbers) / len(numbers)  # Ensure this line is only executed if numbers is not empty  # Ensure this line is only executed if numbers is not empty


def greet_user(name: str) -> str:
    """Return a greeting message."""
    return f"Hello, {name}!"