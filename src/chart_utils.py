from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from .config import CHART_DIR, OUTPUT_DIR, TABLE_DIR
from .io_utils import ensure_dirs, read_csv, write_markdown


def _setup_font() -> None:
    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "Arial Unicode MS", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False


def bar(df: pd.DataFrame, x: str, y: str, title: str, path: Path, top: int = 15) -> None:
    _setup_font()
    data = df.sort_values(y, ascending=False).head(top)
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(data[x].astype(str), data[y])
    ax.invert_yaxis()
    ax.set_title(title)
    ax.set_xlabel(y)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def line(df: pd.DataFrame, x: str, y: str, title: str, path: Path) -> None:
    _setup_font()
    data = df.dropna(subset=[x]).sort_values(x)
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(data[x].astype(str), data[y], marker="o")
    ax.set_title(title)
    ax.tick_params(axis="x", rotation=45)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def generate_charts() -> None:
    ensure_dirs(CHART_DIR)
    stage = read_csv(TABLE_DIR / "market_stage_summary.csv")
    trend = read_csv(TABLE_DIR / "market_time_trend.csv")
    province = read_csv(TABLE_DIR / "province_summary.csv")
    buyer = read_csv(TABLE_DIR / "buyer_type_summary.csv")
    product = read_csv(TABLE_DIR / "product_module_summary.csv")
    comp = read_csv(TABLE_DIR / "competitor_summary.csv")
    bucket = read_csv(TABLE_DIR / "amount_bucket_summary.csv")
    opp = read_csv(OUTPUT_DIR / "sales_opportunity_list.csv")
    if not stage.empty:
        bar(stage, "stage", "project_count", "项目阶段分布", CHART_DIR / "01_stage_distribution.png", 20)
    if not trend.empty:
        line(trend, "month", "project_count", "年度/月度项目数量趋势", CHART_DIR / "02_time_project_count.png")
        line(trend, "month", "winning_total_yuan", "年度/月度中标金额趋势", CHART_DIR / "03_time_amount.png")
    if not province.empty:
        bar(province, "province", "strong_medium_count", "省份项目分布TOP15", CHART_DIR / "04_province_top15.png")
    if not buyer.empty:
        bar(buyer, "scene_type", "project_count", "需求方类型分布", CHART_DIR / "05_buyer_scene.png")
    if not product.empty:
        bar(product, "module", "project_count", "产品模块频次", CHART_DIR / "06_product_modules.png")
    if not comp.empty:
        bar(comp, "competitor_group", "project_count", "竞品项目数TOP15", CHART_DIR / "07_competitor_count.png")
        if "amount_total_yuan" in comp:
            bar(comp, "competitor_group", "amount_total_yuan", "竞品金额信号TOP15", CHART_DIR / "08_competitor_amount.png")
    product_cross = read_csv(TABLE_DIR / "product_scene_cross.csv")
    region_scene = _region_scene_cross()
    if not product_cross.empty:
        product_cross.to_csv(TABLE_DIR / "scene_product_heat_table.csv", index=False, encoding="utf-8-sig")
        heatmap(product_cross, "scene_type", "场景 × 产品模块交叉热力表", CHART_DIR / "09_scene_product_heatmap.png")
    if not region_scene.empty:
        region_scene.to_csv(TABLE_DIR / "region_scene_cross.csv", index=False, encoding="utf-8-sig")
        heatmap(region_scene.head(20), "province", "区域 × 场景交叉热力表", CHART_DIR / "10_region_scene_heatmap.png")
    if not bucket.empty:
        bar(bucket, "amount_bucket", "project_count", "金额分档分布", CHART_DIR / "11_amount_bucket.png", 10)
    if not opp.empty:
        opp_summary = opp.groupby("priority").size().reset_index(name="project_count")
        bar(opp_summary, "priority", "project_count", "销售机会优先级分布", CHART_DIR / "12_opportunity_priority.png", 10)
    generate_dashboard()


def _region_scene_cross() -> pd.DataFrame:
    df = read_csv(OUTPUT_DIR / "unified_smart_canteen_tender.csv")
    if df.empty:
        return pd.DataFrame()
    sm = df[df["relevance_level"].isin(["strong", "medium"])]
    return pd.pivot_table(sm, index="province", columns="scene_type", values="record_id", aggfunc="count", fill_value=0).reset_index()


def heatmap(df: pd.DataFrame, index_col: str, title: str, path: Path) -> None:
    _setup_font()
    if df.empty or index_col not in df.columns:
        return
    data = df.set_index(index_col)
    data = data.apply(pd.to_numeric, errors="coerce").fillna(0)
    if data.empty:
        return
    fig_w = max(9, min(16, 1.2 * len(data.columns)))
    fig_h = max(5, min(14, 0.45 * len(data.index)))
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    im = ax.imshow(data.values, aspect="auto", cmap="YlGnBu")
    ax.set_title(title)
    ax.set_xticks(range(len(data.columns)))
    ax.set_xticklabels(data.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(data.index)))
    ax.set_yticklabels(data.index)
    fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def generate_dashboard() -> None:
    images = sorted(CHART_DIR.glob("*.png"))
    cards = "\n".join([f'<section><h2>{p.stem}</h2><img src="charts/{p.name}" alt="{p.stem}"></section>' for p in images])
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>智慧食堂招投标分析看板</title>
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif; margin: 0; background: #f7f7f5; color: #222; }}
header {{ padding: 28px 40px; background: #17324d; color: white; }}
main {{ max-width: 1180px; margin: 0 auto; padding: 24px; display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 18px; }}
section {{ background: white; border: 1px solid #e6e6e0; border-radius: 8px; padding: 16px; }}
h1 {{ margin: 0 0 8px; font-size: 28px; }}
h2 {{ font-size: 16px; margin: 0 0 12px; }}
img {{ width: 100%; height: auto; display: block; }}
a {{ color: #17324d; }}
</style>
</head>
<body>
<header>
<h1>智慧食堂招投标分析看板</h1>
<p>静态可复跑看板；数据表在 outputs/tables，图表在 outputs/charts。</p>
</header>
<main>
{cards}
</main>
</body>
</html>"""
    (OUTPUT_DIR / "dashboard.html").write_text(html, encoding="utf-8")
    md = "# 看板摘要\n\n" + "\n".join([f"- ![{p.stem}](charts/{p.name})" for p in images])
    write_markdown(md, OUTPUT_DIR / "dashboard_summary.md")
