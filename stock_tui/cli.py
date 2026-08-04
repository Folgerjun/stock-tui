"""命令行入口：stock-tui 组件。"""
from __future__ import annotations

import argparse
import sys

from rich.console import Console

from .data import StockDataError, fetch_kline, fetch_snapshot, resolve_code
from .display import render_kline, render_snapshot

console = Console()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stock-tui",
        description="在终端查看 A 股 K 线图、市盈率、成交量等基本信息（数据来源：东方财富，via AKShare）。",
    )
    parser.add_argument(
        "code",
        help="股票代码（如 600519、000001，可带 sh/sz 前缀）或股票中文名称（如 贵州茅台、茅台）",
    )
    parser.add_argument("-d", "--days", type=int, default=90, help="展示最近 N 个交易日的K线，默认 90")
    parser.add_argument(
        "--adjust",
        choices=["qfq", "hfq", ""],
        default="qfq",
        help="复权方式：qfq前复权(默认)、hfq后复权、留空为不复权",
    )
    parser.add_argument("--no-chart", action="store_true", help="仅显示基本信息表格，不绘制K线图")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with console.status(f"[bold green]正在获取 {args.code} 的行情数据..."):
            code = resolve_code(args.code)
            snap = fetch_snapshot(code)
            df = None
            if not args.no_chart:
                df = fetch_kline(code, days=args.days, adjust=args.adjust)
    except StockDataError as exc:
        console.print(f"[bold red]错误：[/bold red]{exc}")
        return 1
    except KeyboardInterrupt:
        return 130

    render_snapshot(snap)
    if df is not None:
        render_kline(df, code=snap.code, name=snap.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
