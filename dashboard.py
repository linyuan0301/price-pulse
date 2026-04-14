# pip install rich yfinance

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import yfinance as yf
from rich.console import Console
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.progress import BarColumn, Progress, TextColumn
from rich.table import Table
from rich.text import Text

PORTFOLIO_FILE = Path(__file__).parent / "portfolio.json"
REFRESH_INTERVAL = 30  # seconds

COLORS = [
    "bright_cyan",
    "bright_magenta",
    "bright_yellow",
    "bright_blue",
    "bright_green",
    "bright_red",
    "cyan",
    "magenta",
    "yellow",
    "blue",
]


def load_portfolio() -> dict[str, float]:
    if not PORTFOLIO_FILE.exists():
        default = {"AAPL": 10, "TSLA": 5, "NVDA": 8}
        PORTFOLIO_FILE.write_text(json.dumps(default, indent=2))
        Console().print(
            f"[yellow]Created sample portfolio at {PORTFOLIO_FILE}[/yellow]"
        )
    with open(PORTFOLIO_FILE) as f:
        return json.load(f)


def fetch_prices(tickers: list[str]) -> dict[str, dict]:
    results = {}
    for ticker in tickers:
        try:
            t = yf.Ticker(ticker)
            hist = t.history(period="2d")
            if hist.empty or len(hist) < 1:
                results[ticker] = {"price": None, "prev_close": None}
                continue
            current_price = float(hist["Close"].iloc[-1])
            prev_close = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else None
            results[ticker] = {"price": current_price, "prev_close": prev_close}
        except Exception:
            results[ticker] = {"price": None, "prev_close": None}
    return results


def build_table(portfolio: dict[str, float], prices: dict[str, dict]) -> Table:
    table = Table(
        title=None,
        show_header=True,
        header_style="bold white on dark_blue",
        border_style="grey50",
        expand=True,
    )
    table.add_column("Ticker", style="bold", width=12)
    table.add_column("Shares", justify="right", width=10)
    table.add_column("Price", justify="right", width=14)
    table.add_column("Market Value", justify="right", width=16)
    table.add_column("Day Change %", justify="right", width=14)

    total_value = 0.0

    for ticker, shares in portfolio.items():
        data = prices.get(ticker, {})
        price = data.get("price")
        prev_close = data.get("prev_close")

        if price is not None:
            market_value = price * shares
            total_value += market_value
            price_str = f"${price:,.2f}"
            value_str = f"${market_value:,.2f}"
        else:
            price_str = "[grey50]N/A[/grey50]"
            value_str = "[grey50]N/A[/grey50]"

        if price is not None and prev_close is not None and prev_close != 0:
            pct = (price - prev_close) / prev_close * 100
            sign = "+" if pct >= 0 else ""
            color = "bright_green" if pct >= 0 else "bright_red"
            pct_str = f"[{color}]{sign}{pct:.2f}%[/{color}]"
        else:
            pct_str = "[grey50]N/A[/grey50]"

        table.add_row(
            ticker,
            f"{shares:g}",
            price_str,
            value_str,
            pct_str,
        )

    # Total row
    table.add_section()
    table.add_row(
        "[bold white]TOTAL[/bold white]",
        "",
        "",
        f"[bold bright_white]${total_value:,.2f}[/bold bright_white]",
        "",
    )

    return table, total_value


def build_allocation_panel(
    portfolio: dict[str, float], prices: dict[str, dict], total_value: float
) -> Panel:
    if total_value == 0:
        return Panel("[grey50]No data available[/grey50]", title="Portfolio Allocation")

    BAR_WIDTH = 50
    lines = []

    for i, (ticker, shares) in enumerate(portfolio.items()):
        data = prices.get(ticker, {})
        price = data.get("price")
        if price is None:
            continue

        value = price * shares
        pct = value / total_value * 100
        filled = int(round(pct / 100 * BAR_WIDTH))
        color = COLORS[i % len(COLORS)]

        bar = Text()
        bar.append(f"{'█' * filled}", style=color)
        bar.append(f"{'░' * (BAR_WIDTH - filled)}", style="grey23")

        label = Text()
        label.append(f"{ticker:<8}", style=f"bold {color}")
        label.append(f" {pct:5.1f}%  ")
        label.append_text(bar)
        label.append(f"  ${value:>10,.0f}")
        lines.append(label)

    content = Text("\n").join(lines)
    return Panel(content, title="[bold]Portfolio Allocation[/bold]", border_style="grey50")


def build_layout(
    portfolio: dict[str, float], prices: dict[str, dict], last_refresh: datetime
) -> Layout:
    table, total_value = build_table(portfolio, prices)
    alloc_panel = build_allocation_panel(portfolio, prices, total_value)

    refresh_str = last_refresh.strftime("%Y-%m-%d %H:%M:%S")
    header = Panel(
        f"[bold bright_white]Price Pulse[/bold bright_white]  "
        f"[grey50]Last updated: {refresh_str}  |  Auto-refresh every {REFRESH_INTERVAL}s  |  Ctrl+C to exit[/grey50]",
        style="on grey11",
        border_style="grey30",
    )

    layout = Layout()
    layout.split_column(
        Layout(header, size=3),
        Layout(Panel(table, border_style="grey30"), size=len(portfolio) + 6),
        Layout(alloc_panel),
    )
    return layout


def main():
    console = Console()
    portfolio = load_portfolio()
    tickers = list(portfolio.keys())

    console.print("[grey50]Fetching initial prices...[/grey50]")
    prices = fetch_prices(tickers)
    last_refresh = datetime.now()
    next_refresh = time.time() + REFRESH_INTERVAL

    try:
        with Live(
            build_layout(portfolio, prices, last_refresh),
            console=console,
            refresh_per_second=1,
            screen=True,
        ) as live:
            while True:
                now = time.time()
                if now >= next_refresh:
                    prices = fetch_prices(tickers)
                    last_refresh = datetime.now()
                    next_refresh = now + REFRESH_INTERVAL

                live.update(build_layout(portfolio, prices, last_refresh))
                time.sleep(1)

    except KeyboardInterrupt:
        console.print("\n[bold bright_green]Goodbye[/bold bright_green]")


if __name__ == "__main__":
    main()
