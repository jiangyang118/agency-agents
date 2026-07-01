from src.tagging import tag_by_keywords


def test_product_tagging_multi_hit():
    rules = {"营养健康": ["营养", "带量菜谱"], "食安监管": ["食安", "留样"]}
    tags = tag_by_keywords("学生营养分析、带量菜谱、留样管理", rules)
    assert "营养健康" in tags
    assert "食安监管" in tags
