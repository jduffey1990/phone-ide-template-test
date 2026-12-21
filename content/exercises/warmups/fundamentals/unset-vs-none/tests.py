def test_omitted_keeps():
    """Leaving nickname out keeps the old one"""
    assert update_profile({"nickname": "Bo"}) == {"nickname": "Bo"}


def test_value_sets():
    """Passing a value sets it"""
    assert update_profile({"nickname": "Bo"}, nickname="Al") == {"nickname": "Al"}


def test_none_clears():
    """Passing None explicitly clears it"""
    assert update_profile({"nickname": "Bo"}, nickname=None) == {"nickname": None}


def test_copy():
    """The original profile is untouched"""
    p = {"nickname": "Bo"}
    update_profile(p, nickname="Al")
    assert p == {"nickname": "Bo"}
