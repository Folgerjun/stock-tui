from __future__ import annotations

import unittest
from unittest.mock import patch

from stock_tui import cli
from stock_tui.data import StockDataError, StockSnapshot, resolve_code


class ResolveCodeTests(unittest.TestCase):
    @patch(
        "stock_tui.data._load_name_map",
        return_value={"600519": "贵州茅台", "000001": "平安银行", "000002": "万 科Ａ"},
    )
    def test_resolves_exact_and_partial_chinese_names(self, _load_name_map) -> None:
        self.assertEqual(resolve_code("贵州茅台"), "600519")
        self.assertEqual(resolve_code("茅台"), "600519")

    @patch(
        "stock_tui.data._load_name_map",
        return_value={"000002": "万 科Ａ"},
    )
    def test_normalizes_full_width_characters(self, _load_name_map) -> None:
        self.assertEqual(resolve_code("万 科A"), "000002")

    def test_rejects_empty_query(self) -> None:
        with self.assertRaisesRegex(StockDataError, "不能为空"):
            resolve_code("  ")


class CliTests(unittest.TestCase):
    @patch("stock_tui.cli.render_snapshot")
    @patch("stock_tui.cli.fetch_snapshot")
    @patch("stock_tui.cli.resolve_code", return_value="600519")
    def test_installed_entrypoint_accepts_chinese_name(
        self,
        mock_resolve_code,
        mock_fetch_snapshot,
        _render_snapshot,
    ) -> None:
        mock_fetch_snapshot.return_value = StockSnapshot(
            code="600519",
            name="贵州茅台",
            price=1,
            change_pct=0,
            change_amt=0,
            volume=0,
            amount=0,
            turnover_rate=0,
            pe_ttm=0,
            pb=0,
            total_market_cap=0,
            circ_market_cap=0,
            high=1,
            low=1,
            open=1,
            prev_close=1,
        )

        self.assertEqual(cli.main(["贵州茅台", "--no-chart"]), 0)
        mock_resolve_code.assert_called_once_with("贵州茅台")
        mock_fetch_snapshot.assert_called_once_with("600519")


if __name__ == "__main__":
    unittest.main()
