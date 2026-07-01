from src.tagging import infer_scene


def test_scene_tagging_school():
    rules = {"学校/教育局": ["学校", "教育局"], "金融/银行": ["银行"], "其他": []}
    assert infer_scene("北京市海淀区教育局智慧食堂项目", rules) == "学校/教育局"
    assert infer_scene("中国银行员工餐厅结算项目", rules) == "金融/银行"
