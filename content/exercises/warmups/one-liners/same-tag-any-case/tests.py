def test_plain_ascii():
    """Ordinary letters match across case"""
    assert same_tag("Python", "PYTHON") == True


def test_sharp_s():
    """German sharp s matches its uppercase spelling SS"""
    assert same_tag("straße", "STRASSE") == True


def test_different_words():
    """Different words still differ"""
    assert same_tag("café", "cafe") == False


def test_greek_final_sigma():
    """Greek final sigma matches the ordinary sigma"""
    assert same_tag("ΟΔΟΣ", "οδος") == True
