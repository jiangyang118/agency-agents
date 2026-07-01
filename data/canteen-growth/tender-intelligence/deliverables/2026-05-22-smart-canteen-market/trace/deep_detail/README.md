# 逐标深挖追溯层

这里用于验证逐标详情深挖的边界和来源。

- `local_public_detail_manifest.json`：本地公开 HTML 正文深挖的运行清单、输入目录、输出文件和行数。
- `qianlima_public_detail_blocked_manifest.json`：千里马公开详情页验证批次的运行清单；该批次显示详情页请求被 `http_418/http_419` 拦截。

验证原则：只有 `source_file` 指向的本地原文 HTML 或可打开的源站 URL 才能作为需求/参数证据；被拦截页面不能作为已下载详情。
