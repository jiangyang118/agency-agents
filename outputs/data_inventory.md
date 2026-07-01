# 项目数据盘点

## 优先检查路径

- `/Users/jack/code/099-github/agency-agents/final/智慧营养健康餐厅_招投标竞品产品统一分析总表.xlsx`：MISSING；发现交付目录同名路径
- `/Users/jack/code/099-github/agency-agents/final/只看这个.md`：MISSING；发现交付目录同名路径
- `/Users/jack/code/099-github/agency-agents/process/market_project_dashboard.csv`：MISSING；发现交付目录同名路径
- `/Users/jack/code/099-github/agency-agents/process/buyer_demand_summary.csv`：MISSING；发现交付目录同名路径
- `/Users/jack/code/099-github/agency-agents/process/competitor_signal_summary.csv`：MISSING；发现交付目录同名路径
- `/Users/jack/code/099-github/agency-agents/process/product_signal_summary.csv`：MISSING；发现交付目录同名路径
- `/Users/jack/code/099-github/agency-agents/process/unified_analysis`：MISSING；发现交付目录同名路径
- `/Users/jack/code/099-github/agency-agents/trace`：MISSING；发现交付目录同名路径
- `/Users/jack/code/099-github/agency-agents/智慧食堂招投标内容整理稿_for_chatgpt.md`：MISSING

## 核心数据文件

### market_dashboard
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/market_project_dashboard.csv`
- 规模：5017 行，26 列
- 字段：market_record_id, current_stage, all_stages, project_name, project_no, publish_date_first, publish_date_latest, province, city, district, buyer_name, buyer_contact, buyer_phone, winner_name, winner_contact, winner_phone, amount_yuan, keyword_tags, demand_tags, product_tags, competitor_match, source_ids, source_urls, record_count, review_status, next_action
- 重复行：0
- 空值最多字段：{'winner_phone': 5017, 'winner_contact': 5017, 'buyer_phone': 5017, 'buyer_contact': 5017, 'competitor_match': 4697, 'winner_name': 1560, 'product_tags': 721, 'buyer_name': 299, 'project_no': 296, 'demand_tags': 18, 'district': 14, 'city': 14, 'keyword_tags': 0, 'source_ids': 0, 'source_urls': 0}
- 备注：金额相关字段：amount_yuan；日期相关字段：publish_date_first, publish_date_latest

### buyer_summary
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/buyer_demand_summary.csv`
- 规模：3182 行，13 列
- 字段：buyer_name, province, city, district, project_count, latest_publish_date, stage_mix, keyword_tags, product_tags, contact, phone, sample_project, review_status
- 重复行：0
- 空值最多字段：{'contact': 3182, 'phone': 3182, 'product_tags': 497, 'city': 7, 'district': 7, 'buyer_name': 0, 'province': 0, 'project_count': 0, 'latest_publish_date': 0, 'stage_mix': 0, 'keyword_tags': 0, 'sample_project': 0, 'review_status': 0}
- 备注：日期相关字段：latest_publish_date

### competitor_summary
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/competitor_signal_summary.csv`
- 规模：17 行，12 列
- 字段：company_name, matched_alias, competitor_class, segment, priority, project_count, latest_publish_date, stage_mix, amount_total_yuan, sample_project, source_role, review_status
- 重复行：0
- 空值最多字段：{'company_name': 0, 'matched_alias': 0, 'competitor_class': 0, 'segment': 0, 'priority': 0, 'project_count': 0, 'latest_publish_date': 0, 'stage_mix': 0, 'amount_total_yuan': 0, 'sample_project': 0, 'source_role': 0, 'review_status': 0}
- 备注：金额相关字段：amount_total_yuan；日期相关字段：latest_publish_date

### product_summary
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/product_signal_summary.csv`
- 规模：9 行，6 列
- 字段：product_tag, project_count, latest_publish_date, stage_mix, amount_total_yuan, sample_project
- 重复行：0
- 空值最多字段：{'product_tag': 0, 'project_count': 0, 'latest_publish_date': 0, 'stage_mix': 0, 'amount_total_yuan': 0, 'sample_project': 0}
- 备注：金额相关字段：amount_total_yuan；日期相关字段：latest_publish_date

### unified_raw
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/unified_analysis/unified_tender_raw.csv`
- 规模：5017 行，34 列
- 字段：market_record_id, 发布日期, 阶段, 省, 市, 区县, 需求方, 需求方类型, 中标/供应商, 金额_万元, 项目名称, 市场标签, 需求标签, 产品标签, 智慧食堂相关性, 详情状态, 证据等级, 最佳证据层, 需求摘要, 参数摘要, 前厅软件, 前厅硬件, 后厨软件, 后厨硬件, 平台集成, AI/数据能力, 参数触发词, 硬件设备触发词, 软件模块触发词, 竞品/中标方, 源站/聚合链接, 原始候选链接, 附件路径, 追溯说明
- 重复行：0
- 空值最多字段：{'前厅硬件': 5017, '附件路径': 5014, 'AI/数据能力': 5013, '后厨硬件': 5012, '硬件设备触发词': 5012, '后厨软件': 5009, '平台集成': 4963, '需求摘要': 4963, '前厅软件': 4950, '软件模块触发词': 4892, '参数摘要': 4620, '参数触发词': 4620, '原始候选链接': 2970, '最佳证据层': 2762, '中标/供应商': 1560}
- 备注：金额相关字段：中标/供应商, 金额_万元, 竞品/中标方；日期相关字段：发布日期

### detail_items
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/bottom_up_deep_dive/product_item_signal_full.csv`
- 规模：429 行，6 列
- 字段：market_record_id, project_name, item_name, category_guess, evidence_tier, evidence_source
- 重复行：0
- 空值最多字段：{'evidence_source': 61, 'market_record_id': 0, 'project_name': 0, 'item_name': 0, 'category_guess': 0, 'evidence_tier': 0}

### detail_full
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/bottom_up_deep_dive/bottom_up_tender_detail_full.csv`
- 规模：5017 行，30 列
- 字段：market_record_id, project_name, buyer_name, current_stage, publish_date_latest, amount_yuan, smart_relevance_level, smart_relevance_reason, deep_dive_status, best_evidence_tier, evidence_source_count, fetched_source_count, attachment_count, requirements_summary, parameter_summary, front_hall_software, front_hall_hardware, back_kitchen_software, back_kitchen_hardware, platform_integration, ai_data_capability, parameter_terms, hardware_device_mentions, software_module_mentions, competitor_or_winner, evidence_snippets, source_urls, origin_urls, attachment_paths, trace_note
- 重复行：0
- 空值最多字段：{'front_hall_hardware': 5017, 'attachment_paths': 5014, 'ai_data_capability': 5013, 'back_kitchen_hardware': 5012, 'hardware_device_mentions': 5012, 'back_kitchen_software': 5009, 'platform_integration': 4963, 'requirements_summary': 4963, 'front_hall_software': 4950, 'software_module_mentions': 4892, 'parameter_terms': 4620, 'parameter_summary': 4620, 'evidence_snippets': 4588, 'origin_urls': 2970, 'best_evidence_tier': 2762}
- 备注：金额相关字段：amount_yuan；日期相关字段：publish_date_latest

### local_public_details
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/deep_detail/local_public_smart_canteen_details.csv`
- 规模：9 行，23 列
- 字段：local_detail_id, project_name, publish_date, province_city, source_name, source_file, source_url_hint, smart_relevance_level, smart_relevance_reason, procurement_items, requirements_summary, parameter_summary, front_hall_software, front_hall_hardware, back_kitchen_software, back_kitchen_hardware, platform_integration, ai_data_capability, parameter_terms, hardware_device_mentions, software_module_mentions, evidence_snippets, trace_note
- 重复行：0
- 空值最多字段：{'front_hall_software': 9, 'front_hall_hardware': 9, 'ai_data_capability': 8, 'publish_date': 7, 'province_city': 7, 'hardware_device_mentions': 7, 'procurement_items': 7, 'back_kitchen_hardware': 7, 'back_kitchen_software': 5, 'platform_integration': 5, 'software_module_mentions': 2, 'local_detail_id': 0, 'evidence_snippets': 0, 'parameter_terms': 0, 'parameter_summary': 0}
- 备注：日期相关字段：publish_date

### local_public_items
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/deep_detail/local_public_smart_canteen_items.csv`
- 规模：56 行，5 列
- 字段：local_detail_id, project_name, item_name, category_guess, source_file
- 重复行：0
- 空值最多字段：{'local_detail_id': 0, 'project_name': 0, 'item_name': 0, 'category_guess': 0, 'source_file': 0}

### haidian_items
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/school_food_safety_cases/haidian_items.csv`
- 规模：53 行，12 列
- 字段：source_sheet, seq, item_name, item_type, cluster, manufacturer, brand, model, unit_price_yuan, quantity, amount_yuan, key_parameters
- 重复行：0
- 空值最多字段：{'manufacturer': 34, 'unit_price_yuan': 34, 'brand': 5, 'model': 5, 'quantity': 5, 'amount_yuan': 5, 'source_sheet': 0, 'seq': 0, 'item_name': 0, 'item_type': 0, 'cluster': 0, 'key_parameters': 0}
- 备注：金额相关字段：amount_yuan

### haidian_software
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/school_food_safety_cases/haidian_software_requirements.csv`
- 规模：186 行，7 列
- 字段：source_sheet, row_no, section, module, cluster, requirement, bid_key_signal
- 重复行：0
- 空值最多字段：{'bid_key_signal': 104, 'source_sheet': 0, 'row_no': 0, 'section': 0, 'module': 0, 'cluster': 0, 'requirement': 0}

### haidian_bid_key_points
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/school_food_safety_cases/haidian_bid_key_points.csv`
- 规模：18 行，6 列
- 字段：source_sheet, row_no, factor, score, key_requirement, cluster
- 重复行：0
- 空值最多字段：{'factor': 6, 'score': 1, 'source_sheet': 0, 'row_no': 0, 'key_requirement': 0, 'cluster': 0}

### yangguang_projects
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/school_food_safety_cases/yangguang_projects.csv`
- 规模：8 行，7 列
- 字段：project, amount_wan, row_count, function_rows, top_clusters, top_modules, product_shape
- 重复行：0
- 空值最多字段：{'top_modules': 2, 'top_clusters': 1, 'project': 0, 'amount_wan': 0, 'row_count': 0, 'function_rows': 0, 'product_shape': 0}
- 备注：金额相关字段：amount_wan

### yangguang_functions
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/school_food_safety_cases/yangguang_function_pool.csv`
- 规模：859 行，6 列
- 字段：project, amount_wan, row_no, module, cluster, requirement_text
- 重复行：0
- 空值最多字段：{'module': 576, 'project': 0, 'amount_wan': 0, 'row_no': 0, 'cluster': 0, 'requirement_text': 0}
- 备注：金额相关字段：amount_wan

### case_clusters
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/school_food_safety_cases/product_clusters.csv`
- 规模：8 行，6 列
- 字段：cluster, haidian_item_count, haidian_software_rows, yangguang_function_rows, product_shape, example_terms
- 重复行：0
- 空值最多字段：{'cluster': 0, 'haidian_item_count': 0, 'haidian_software_rows': 0, 'yangguang_function_rows': 0, 'product_shape': 0, 'example_terms': 0}

### quality_coverage
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/trace/quality_and_coverage.csv`
- 规模：14 行，3 列
- 字段：metric, value, note
- 重复行：0
- 空值最多字段：{'metric': 0, 'value': 0, 'note': 0}

### source_manifest
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/trace/authorized_export_file_manifest.csv`
- 规模：5 行，13 列
- 字段：source_file, raw_archive_file, sha256, file_size_bytes, raw_rows, normalized_rows, stage_top, keyword_top, publish_date_min, publish_date_max, source_url_rows, trace_status, scope_note
- 重复行：0
- 空值最多字段：{'source_file': 0, 'raw_archive_file': 0, 'sha256': 0, 'file_size_bytes': 0, 'raw_rows': 0, 'normalized_rows': 0, 'stage_top': 0, 'keyword_top': 0, 'publish_date_min': 0, 'publish_date_max': 0, 'source_url_rows': 0, 'trace_status': 0, 'scope_note': 0}
- 备注：日期相关字段：publish_date_min, publish_date_max

### master_yifangbao
- 路径：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence/runs/master/smart_canteen_tender_master_yifangbao_fields.csv`
- 规模：3863 行，23 列
- 字段：关键词, 项目名称, 信息发布时间, 项目编号, 发布省份, 发布市级, 发布区级, 中标阶段, 中标金额（元）, 招标单位名称, 招标单位联系人, 招标单位联系人电话, 中标单位名称, 中标单位联系人, 中标单位联系人电话, 合同开始时间, 合同结束时间, 合同工期, 官网查看地址, 正文摘要, 公告内容, 包含附件, html内容
- 重复行：0
- 空值最多字段：{'html内容': 3863, '包含附件': 3863, '中标单位联系人电话': 3739, '中标单位联系人': 3739, '合同结束时间': 3452, '合同工期': 3165, '合同开始时间': 3138, '招标单位联系人': 1453, '招标单位联系人电话': 1453, '中标金额（元）': 980, '中标单位名称': 347, '招标单位名称': 227, '正文摘要': 30, '发布区级': 26, '发布市级': 26}
- 备注：金额相关字段：中标阶段, 中标金额（元）, 中标单位名称, 中标单位联系人, 中标单位联系人电话；日期相关字段：信息发布时间, 合同开始时间, 合同结束时间
