# 智慧食堂市场资讯简报 PPT 图文交付固定要求

本文档沉淀用户对智慧食堂市场资讯简报的长期要求。后续运行 `CPT 智慧食堂每周市场资讯简报` 自动化时，即使用户不再重复说明，也必须默认执行。

## 适用范围

- 智慧食堂 / 团餐数字化 / 食堂运营 / 智慧餐饮设备 / 校园与企事业单位后勤领域的周报、月报、专题简报。
- 输出形态为 Markdown、HTML、PDF、预览图或可用于 PPT 的咨询简报页面。
- 业务目标仍服务 RMB 3M 月销售目标中的“商机、渠道、成交、客单价”。

## 默认交付形态

每次简报交付不应停留在纯 Markdown 或只带“配图建议”的 PDF。默认交付应包括：

1. 完整 Markdown 正文。
2. 来源清单 Markdown。
3. 康比特风格 HTML。
4. 康比特风格 PDF。
5. 预览图。
6. 每页配图资产，命名为 `page-01.png`、`page-02.png` 等。
7. 如果图片生成暂时受阻，必须落盘 `image_jobs.jsonl` 和 `image_prompts.md`，并明确阻塞原因。

## 每页配图要求

- 正文每页已有【配图建议】时，必须基于该建议生成真实图片，不要只把建议文字保留在页面上。
- 图片生成模型固定优先使用 `gpt-image-2`。
- 本地默认 CLI：
  `/Users/jack/.codex/skills/.system/imagegen/scripts/image_gen.py`
- 批量任务建议生成到：
  `cpt-cartteen-marketing/output/weekly/imagegen_<YYYYMMDD-YYYYMMDD>/image_jobs.jsonl`
- 图片资产建议生成到：
  `cpt-cartteen-marketing/output/weekly/imagegen_<YYYYMMDD-YYYYMMDD>/assets/`
- 图片文件名必须稳定，便于渲染器读取：
  `page-01.png` 至 `page-XX.png`。

如果 `OPENAI_API_KEY` 缺失或 API 调用失败：

- 不要伪造图片生成结果。
- 先生成 dry-run 请求、提示词清单和占位图文版 PDF。
- 最终回复明确说明“当前版本不是最终 AI 配图版”，并给出补跑命令所需文件。
- 图文渲染器默认不得在缺少 `page-*.png` 时生成最终 PDF；只有明确生成“占位预览版”时，才允许使用 `--allow-placeholders`。
- 文件名必须区分最终版与占位版，缺图版本不得命名为“最终版”或让用户误以为图片已配置完成。

## 康比特风格约束

简报视觉应符合“康比特市场中心咨询简报”风格：

- 白底。
- 浅灰信息卡。
- 主色使用康比特橙 `#FF5011`。
- 文字主色使用深灰 `#111827`。
- 背景辅助色使用浅灰 `#F3F4F6`。
- 页面克制、专业、企业内部高层汇报感。
- 图像可采用真实纪实感与干净信息图结合。
- 不要卡通化。
- 不要夸张未来科幻风。
- 不要水印。
- 不要在 AI 图片里生成可读文字、Logo 或品牌名。
- 图片应留出可被 PPT 裁切的干净空间，避免主体被文字区域遮挡。

## 图文整合要求

- 每页图片要嵌入 PDF/HTML 页面，不要作为独立散图交付后就结束。
- 页面右侧或视觉区应展示对应图片，左侧保留标题、事实、重点、趋势/启示等结构化内容。
- 若已生成图片资产，应使用：
  `cpt-cartteen-marketing/scripts/render_weekly_with_images.cjs`
- 渲染命令形态：

```bash
node cpt-cartteen-marketing/scripts/render_weekly_with_images.cjs \
  <input.md> \
  <output-base> \
  <image-assets-dir>
```

缺图时，该脚本会默认失败。仅在需要内部检查版式时使用：

```bash
node cpt-cartteen-marketing/scripts/render_weekly_with_images.cjs \
  <input.md> \
  <output-base> \
  <image-assets-dir> \
  --allow-placeholders
```

## 验收标准

每次交付前至少验证：

- PDF 页数与 Markdown 页数一致。
- PDF 文件存在且可打开。
- HTML 文件存在。
- 预览图存在。
- 图片资产数量与页数一致，除非明确记录 API 阻塞。
- 来源清单存在。
- 剔除/无法核验信息有记录。
- 目标 weekly 目录中存在最终版本。

## 用户偏好沉淀

用户已明确要求：以后这类 PPT 不再重复说明上述要求。后续自动化应默认生成“康比特风格 + gpt-image-2 每页配图 + 图文整合 PDF”的版本。
