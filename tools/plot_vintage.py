#!/usr/bin/env python3
"""从静态池披露表复现 Vintage 图（模块④真实案例层）。

用法：
    python3 tools/plot_vintage.py <静态池.xlsx> --product B1 --out topics/credit-risk/figures

背景：部分披露表的 sheet 尺寸标记写成 <dimension ref="A1"/>，
openpyxl 会据此判定为空表。本脚本先试常规读取，识别为空时回退到
直接解析 sheet XML，保证数据能被完整读出。
"""
from __future__ import annotations

import argparse
import html
import re
import sys
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib import colors as mcolors
from matplotlib.colors import LinearSegmentedColormap

# 与全站配色一致的哑光光谱：冷蓝 → 中性灰 → 暖红
MUTED_SPECTRUM = LinearSegmentedColormap.from_list(
    "muted_spectrum", ["#4A7A96", "#8FA9B5", "#E8E4DC", "#D9A08C", "#B5483C"]
)

plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "Arial Unicode MS", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

INK = "#2B2622"
INK_SOFT = "#5B5147"
FAINT = "#8C8177"
GRID = "#EFE7DA"


def read_sheet(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    """返回 (表头, 行字典列表)。兼容尺寸标记损坏的工作簿。"""
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.worksheets[0]
        rows = [r for r in ws.iter_rows(values_only=True)]
        wb.close()
        if len(rows) > 1:
            header = [str(c).strip() if c is not None else "" for c in rows[0]]
            body = [{header[i]: ("" if v is None else str(v))
                     for i, v in enumerate(r) if i < len(header)}
                    for r in rows[1:] if any(c is not None for c in r)]
            return header, body
    except Exception:
        pass
    return read_sheet_xml(path)


def read_sheet_xml(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    """直接解析 xl/worksheets/sheet1.xml，绕过错误的 dimension 标记。"""
    with zipfile.ZipFile(path) as z:
        sheet = z.read("xl/worksheets/sheet1.xml").decode("utf-8", "ignore")
    rows = re.findall(r"<row[^>]*>(.*?)</row>", sheet, re.S)
    parsed = []
    for raw in rows:
        cells = {}
        for m in re.finditer(r'<c r="([A-Z]+)\d+"[^>]*>(.*?)</c>', raw, re.S):
            col, inner = m.group(1), m.group(2)
            t = re.search(r"<t[^>]*>(.*?)</t>", inner, re.S)
            v = re.search(r"<v>(.*?)</v>", inner, re.S)
            cells[col] = html.unescape(t.group(1)) if t else (v.group(1) if v else "")
        parsed.append(cells)
    if not parsed:
        return [], []
    header_cells = parsed[0]
    order = sorted(header_cells, key=lambda c: (len(c), c))
    header = [header_cells.get(c, "") for c in order]
    body = []
    for cells in parsed[1:]:
        body.append({header[i]: cells.get(c, "") for i, c in enumerate(order)})
    return header, body


def to_float(s: str) -> float:
    try:
        return float(s)
    except (TypeError, ValueError):
        return 0.0


def build_series(body, batch_col, period_col, rate_col):
    out: dict[str, list[tuple[int, float]]] = {}
    for r in body:
        b = r.get(batch_col, "").strip()
        if not b:
            continue
        mob = int(to_float(r.get(period_col, "0"))) - 1
        out.setdefault(b, []).append((mob, to_float(r.get(rate_col, "0")) * 100))
    return {b: sorted(v) for b, v in out.items()}


def style_axes(ax):
    ax.set_facecolor("white")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#D8CFC2")
    ax.grid(True, color=GRID, linewidth=0.9)
    ax.set_axisbelow(True)
    ax.tick_params(colors=FAINT, labelsize=10.5)


def plot_curve(series, product, out: Path, xmax: float = 27):
    picks = [
        ("2021-01", "2021-01（冷启动参照）", "#9A9A9A", "--", 2.0),
        ("2023-11", "2023-11（历史最优）", "#2E7D5B", "-", 2.2),
        ("2023-07", "2023-07（阶段性峰值·收敛更晚）", "#C8912F", "-", 2.2),
        ("2025-04", "2025-04（近期偏高）", "#B03A2E", "-", 2.2),
        ("2026-04", f"2026-04（最新批次）", "#6A4C93", ":", 2.2),
    ]
    fig, ax = plt.subplots(figsize=(11, 7), dpi=160)
    for key, label, color, ls, lw in picks:
        pts = series.get(key)
        if not pts:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        ax.plot(xs, ys, ls, color=color, linewidth=lw, marker="o", markersize=3.2, label=label)
    style_axes(ax)
    ax.set_xlabel("账龄 MOB（放款后月数）", color=INK_SOFT, fontsize=12)
    ax.set_ylabel("累计 M1+违约率（%）", color=INK_SOFT, fontsize=12)
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)
    ax.legend(loc="upper left", frameon=True, facecolor="white", edgecolor="#E4DCCF", fontsize=10.5)
    ax.set_xlim(0, xmax)
    fig.suptitle(f"消费贷产品{product} · Vintage曲线（按MOB对齐）\n真实静态池数据，节选关键月份批次",
                 color=INK, fontsize=15.5, y=0.975, linespacing=1.7)
    fig.text(0.99, 0.015, f"数据来源：消费贷产品{product}静态池披露文件（2026-06-30，产品名已脱敏）",
             ha="right", fontsize=9, color=FAINT)
    fig.tight_layout(rect=(0, 0.03, 1, 0.90))
    path = out / f"fig04-vintage-curve-{product}.png"
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def plot_spectrum(series, product, out: Path, xmax: float = 30):
    batches = sorted(series)
    n = len(batches)
    cmap = MUTED_SPECTRUM
    norm = mcolors.Normalize(vmin=0, vmax=max(n - 1, 1))
    fig, ax = plt.subplots(figsize=(12, 7.5), dpi=160)
    recent = set(batches[-12:])
    for i, b in enumerate(batches):
        pts = series[b]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        thick = b in recent
        ax.plot(xs, ys, color=cmap(norm(i)), linewidth=2.2 if thick else 1.0,
                alpha=0.95 if thick else 0.7, zorder=3 if thick else 2)
    style_axes(ax)
    ax.set_xlabel("账龄 MOB（放款后月数）", color=INK_SOFT, fontsize=12)
    ax.set_ylabel("累计 M1+违约率（%）", color=INK_SOFT, fontsize=12)
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)
    sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    cbar = fig.colorbar(sm, ax=ax, pad=0.02, fraction=0.035)
    ticks = [0, n // 4, n // 2, (3 * n) // 4, n - 1]
    cbar.set_ticks(ticks)
    cbar.set_ticklabels([batches[t] for t in ticks])
    cbar.ax.tick_params(colors=FAINT, labelsize=10)
    cbar.outline.set_visible(False)
    cbar.set_label("放款批次（Vintage）", color=INK_SOFT, fontsize=11)
    ax.set_xlim(0, xmax)
    fig.suptitle(f"消费贷产品{product} · Vintage曲线光谱图（全部{n}个放款批次，{batches[0]} ~ {batches[-1]}）\n"
                 "颜色由冷转暖 = 放款时间由早到晚；粗线 = 最近12个月批次",
                 color=INK, fontsize=14.5, y=0.975, linespacing=1.7)
    fig.text(0.99, 0.015, f"数据来源：消费贷产品{product}静态池披露文件（2026-06-30，产品名已脱敏）",
             ha="right", fontsize=9, color=FAINT)
    fig.tight_layout(rect=(0, 0.03, 1, 0.90))
    path = out / f"fig04-vintage-spectrum-{product}.png"
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("--product", default="B1")
    ap.add_argument("--out", type=Path, default=Path("topics/credit-risk/figures"))
    ap.add_argument("--batch-col", default="放款时间")
    ap.add_argument("--period-col", default="期数")
    ap.add_argument("--rate-col", default="M1+违约率")
    args = ap.parse_args()

    header, body = read_sheet(args.source)
    if not body:
        print(f"读取失败：{args.source} 没有数据行", file=sys.stderr)
        return 1
    missing = [c for c in (args.batch_col, args.period_col, args.rate_col) if c not in header]
    if missing:
        print(f"缺少列：{missing}\n实际表头：{header}", file=sys.stderr)
        return 1

    series = build_series(body, args.batch_col, args.period_col, args.rate_col)
    args.out.mkdir(parents=True, exist_ok=True)
    p1 = plot_curve(series, args.product, args.out)
    p2 = plot_spectrum(series, args.product, args.out)
    print(f"批次 {len(series)}｜范围 {min(series)} ~ {max(series)}｜行 {len(body)}")
    print(p1)
    print(p2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
