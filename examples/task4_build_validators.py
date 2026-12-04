def build_validators():
    return [lambda step=step: step ** 2 for step in range(5)]


if __name__ == "__main__":
    validators = build_validators()
    assert len(validators) == 5
    assert validators[1]() == 1
    assert validators[3]() == 9
    assert [validate() for validate in validators] == [0, 1, 4, 9, 16]
    assert build_validators()[1]() == 1
    print("All validator checks passed.")
