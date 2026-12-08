from coppermind.usage import ZERO, Usage


def test_usages_add_up():
    assert Usage(100, 10) + Usage(50, 5) == Usage(150, 15)


def test_total_is_prompt_plus_completion():
    assert Usage(100, 10).total == 110


def test_zero_changes_nothing():
    assert ZERO + Usage(7, 3) == Usage(7, 3)
