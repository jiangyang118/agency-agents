from src.tagging import supplier_group


def test_competitor_alias():
    aliases = {"正元智慧": {"type": "智慧校园/一卡通厂商", "aliases": ["正元智慧"]}}
    group, ctype = supplier_group("浙江正元智慧科技股份有限公司", aliases)
    assert group == "正元智慧"
    assert ctype == "智慧校园/一卡通厂商"
