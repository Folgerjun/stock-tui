"""终端展示模块：使用 plotext 绘制 K 线/成交量图，使用 rich 展示基本面信息表格。"""
from __future__ import annotations

import pandas as pd
import plotext as plt
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .data import StockSnapshot

console = Console()


def render_snapshot(snap: StockSnapshot) -> None:
    """以表格形式展示市盈率、市净率、成交量等基本信息。"""
    color = "red" if snap.change_pct >= 0 else "green"  # A股习惯：红涨绿跌
    title = f"{snap.name} ({snap.code})  最新价: [{color}]{snap.price:.2f}[/{color}]  " \
            f"涨跌幅: [{color}]{snap.change_pct:+.2f}%[/{color}]"

    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column(style="bold cyan", no_wrap=True)
    table.add_column()
    table.add_column(style="bold cyan", no_wrap=True)
    table.add_column()

    def fmt_cap(v: float) -> str:
        if v != v:  # NaN
            return "-"
        if v >= 1e8:
            return f"{v / 1e8:.2f}亿"
        return f"{v / 1e4:.2f}万"

    table.add_row("今开", f"{snap.open:.2f}", "昨收", f"{snap.prev_close:.2f}")
    table.add_row("最高", f"{snap.high:.2f}", "最低", f"{snap.low:.2f}")
    table.add_row("市盈率(动)", f"{snap.pe_ttm:.2f}", "市净率", f"{snap.pb:.2f}")
    table.add_row("成交量(股)", f"{snap.volume:,.0f}", "成交额", f"{snap.amount / 1e4:,.0f}万")
    table.add_row("换手率", f"{snap.turnover_rate:.2f}%", "涨跌额", f"{snap.change_amt:+.2f}")
    table.add_row("总市值", fmt_cap(snap.total_market_cap), "流通市值", fmt_cap(snap.circ_market_cap))

    console.print(Panel(table, title=title, expand=False))


def render_kline(df: pd.DataFrame, code: str, name: str = "") -> None:
    """在终端绘制 K 线图（蜡烛图）与成交量柱状图。"""
    dates = df["date"].dt.strftime("%d/%m/%Y").tolist()
    candle_data = {
        "date": dates,
        "open": df["open"].tolist(),
        "close": df["close"].tolist(),
        "high": df["high"].tolist(),
        "low": df["low"].tolist(),
    }

    plt.figure.clear()
    plt.figure.plot_size(100, 40)
    plt.figure.subplots(2, 1)

    # K 线子图
    ax1 = plt.figure.subplot(1, 1)
    ax1.date().activate()
    ax1.draw(ax1.candlestick(candle_data))
    ax1.title(f"{name} ({code}) 日K线")

    # 成交量子图
    ax2 = plt.figure.subplot(2, 1)
    ax2.date().activate()
    volume = df["volume"].tolist()
    markers = [
        plt.marker("full", "red") if c >= o else plt.marker("full", "green")
        for o, c in zip(df["open"], df["close"])
    ]
    ax2.draw(ax2.bar(dates, volume, marker=markers))
    ax2.title("成交量（股）")

    plt.figure.show()
