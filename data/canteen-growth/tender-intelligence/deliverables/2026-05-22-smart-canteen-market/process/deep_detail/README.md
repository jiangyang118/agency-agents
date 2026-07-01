# 逐标深挖过程层

这里放逐标详情深挖的中间表。

- `local_public_smart_canteen_details.csv`：从本项目 `raw/daily` 已归档公开 HTML 正文抽取的强相关智慧食堂公告详情。
- `local_public_smart_canteen_items.csv`：从上述公告详情抽出的产品、软件、硬件、设备项，并按前厅/后厨/平台做初步归类。

当前不要把这里理解为乙方宝/千里马平台详情全量。千里马公开详情页在脚本请求下返回 `http_418/http_419`，所以当前可用的深挖结果来自项目内已归档公开正文。
