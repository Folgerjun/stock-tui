"""数据获取模块：基于 AKShare（免费、无需 API Key）获取 A 股 K 线、成交量、市盈率等信息。"""
from __future__ import annotations

import datetime as _dt
import contextlib
import io
import os
import time
from dataclasses import dataclass
from typing import Callable, TypeVar

import akshare as ak
import pandas as pd
import requests

# 数据源（东方财富/雪球/腾讯）均为国内站点，无需经过（可能不稳定的）代理直连即可访问；
# 显式绕过系统代理可避免因代理波动导致的 ProxyError/连接被重置问题。
os.environ.setdefault("NO_PROXY", "eastmoney.com,xueqiu.com,legulegu.com,qq.com")

_T = TypeVar("_T")


class StockDataError(Exception):
    """获取股票数据失败时抛出。"""


def _retry(fn: Callable[[], _T], attempts: int = 10, delay: float = 2.5) -> _T:
    """对偶发的网络连接问题进行重试（国内接口有时会瞬时断连）。

    仅对网络层异常（requests.RequestException）重试；股票代码不存在等
    确定性错误（如 NotImplementedError/KeyError）会立即抛出，不做无意义重试。
    """
    last_exc: Exception | None = None
    for i in range(attempts):
        try:
            return fn()
        except requests.RequestException as exc:
            last_exc = exc
            if i < attempts - 1:
                time.sleep(delay)
    assert last_exc is not None
    raise last_exc


@dataclass
class StockSnapshot:
    """股票基本面快照：最新价、涨跌幅、市盈率、市净率、成交量等。"""

    code: str
    name: str
    price: float
    change_pct: float
    change_amt: float
    volume: float          # 手
    amount: float           # 成交额（元）
    turnover_rate: float     # 换手率 %
    pe_ttm: float            # 市盈率-动态
    pb: float                # 市净率
    total_market_cap: float  # 总市值
    circ_market_cap: float   # 流通市值
    high: float
    low: float
    open: float
    prev_close: float


def _normalize_code(code: str) -> str:
    """去除交易所前缀（sh/sz/bj），仅保留数字代码，供 AKShare 接口使用。"""
    code = code.strip().lower()
    for prefix in ("sh", "sz", "bj"):
        if code.startswith(prefix):
            return code[len(prefix):]
    return code


def _to_xueqiu_symbol(code: str) -> str:
    """将纯数字代码转换为雪球接口所需的带交易所前缀格式，如 600519 -> SH600519。"""
    code = _normalize_code(code)
    if code.startswith(("6", "9")):
        exch = "SH"
    elif code.startswith(("4", "8")):
        exch = "BJ"
    else:
        exch = "SZ"
    return f"{exch}{code}"


def fetch_snapshot(code: str) -> StockSnapshot:
    """获取单只股票的实时快照信息（价格、涨跌幅、市盈率、市净率、成交量等）。

    使用雪球单股接口（仅一次请求），避免拉取全市场快照导致的接口不稳定/被限流问题。
    """
    symbol = _normalize_code(code)
    xq_symbol = _to_xueqiu_symbol(code)
    try:
        df = _retry(lambda: ak.stock_individual_spot_xq(symbol=xq_symbol))
    except requests.RequestException as exc:
        raise StockDataError(f"获取行情快照失败，网络连接不稳定：{exc}") from exc
    except Exception as exc:  # noqa: BLE001
        raise StockDataError(f"未找到股票代码 {code}，请确认代码是否正确（如 600519 / 000001）。") from exc

    if df is None or df.empty:
        raise StockDataError(f"未找到股票代码 {code}，请确认代码是否正确（如 600519 / 000001）。")

    info = dict(zip(df["item"], df["value"]))

    def _f(key: str) -> float:
        val = info.get(key)
        try:
            return float(val)
        except (TypeError, ValueError):
            return float("nan")

    return StockSnapshot(
        code=symbol,
        name=str(info.get("名称", "")),
        price=_f("现价"),
        change_pct=_f("涨幅"),
        change_amt=_f("涨跌"),
        volume=_f("成交量"),
        amount=_f("成交额"),
        turnover_rate=_f("周转率"),
        pe_ttm=_f("市盈率(TTM)"),
        pb=_f("市净率"),
        total_market_cap=_f("资产净值/总市值"),
        circ_market_cap=_f("流通值"),
        high=_f("最高"),
        low=_f("最低"),
        open=_f("今开"),
        prev_close=_f("昨收"),
    )


def fetch_kline(code: str, days: int = 120, adjust: str = "qfq") -> pd.DataFrame:
    """获取最近 N 天的日 K 线数据（开高低收、成交量、成交额）。

    使用腾讯行情接口（stock_zh_a_hist_tx），相比东方财富接口在本环境下网络连接更稳定。
    """
    symbol = _to_xueqiu_symbol(code).lower()  # 腾讯接口同样需要 sh/sz 前缀，如 sh600519
    end_date = _dt.date.today()
    # 多取一些自然日以覆盖非交易日
    start_date = end_date - _dt.timedelta(days=int(days * 1.8) + 10)
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            df = _retry(lambda: ak.stock_zh_a_hist_tx(
                symbol=symbol,
                start_date=start_date.strftime("%Y%m%d"),
                end_date=end_date.strftime("%Y%m%d"),
                adjust=adjust,
            ))
    except requests.RequestException as exc:
        raise StockDataError(f"获取K线数据失败，网络连接不稳定：{exc}") from exc
    except Exception as exc:  # noqa: BLE001
        raise StockDataError(f"未找到股票代码 {code} 的K线数据，请确认代码是否正确：{exc}") from exc

    if df is None or df.empty:
        raise StockDataError(f"未获取到股票代码 {code} 的K线数据，请确认代码是否正确。")

    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").tail(days).reset_index(drop=True)
    return df
