from src.normalization import parse_amount


def test_amount_normalization_units():
    assert parse_amount("12.5万元", "yuan") == 125000
    assert parse_amount("300000元", "yuan") == 300000
    assert parse_amount("1.2亿元", "yuan") == 120000000
    assert parse_amount("8", "wan") == 80000
