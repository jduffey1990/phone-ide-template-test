def test_shouts():
    """Capitals and an exclamation mark"""
    assert shout("hi") == "HI!"


def test_empty():
    """An empty string still gets the mark"""
    assert shout("") == "!"
