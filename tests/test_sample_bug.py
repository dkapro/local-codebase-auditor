from tests.sample_bug import calculate_average


def test_calculate_average_normal():
    assert calculate_average([2.0, 4.0, 6.0]) == 4.0


def test_calculate_average_empty():
    result = calculate_average([])
    assert result is None or result == 0.0