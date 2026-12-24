from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import yfinance as yf
import streamlit.components.v1 as components

APP_DIR = Path(__file__).resolve().parent
DEFAULT_UNIVERSE = Path(os.getenv("MASTER_UNIVERSE_PATH", str(APP_DIR / "top150_atv20_selected.csv")))
CACHE_TTL = 900
DOWNLOAD_PERIOD = "2y"
WATCHLIST_FILE = APP_DIR / "master_analisa_watchlist.json"

st.set_page_config(page_title="MASTER ANALISA SAHAM", page_icon="📈", layout="wide")

NAVY = "#0B1F33"
PANEL = "#102B45"
GREEN = "#16A36A"
RED = "#D94B55"
GOLD = "#E3B341"

st.markdown("""
<style>
.stApp {background:#F2F5F9;}
section[data-testid="stSidebar"] {background:#0B1F33;}
section[data-testid="stSidebar"] * {color:#EAF2F8 !important;font-size:15px;}
.hero {background:linear-gradient(115deg,#071A2C,#123A5A);padding:28px 32px;border-radius:15px;color:white;margin-bottom:16px;}
.hero h1 {font-size:36px;margin:0;color:white;font-weight:850;}
.hero p {margin:8px 0 0;color:#D2E1ED;font-size:14px;letter-spacing:1px;}
.kpi {background:#FFFFFF;border:1px solid #C9D5E1;border-radius:13px;padding:18px 20px;min-height:112px;box-shadow:0 2px 7px rgba(10,35,55,.06);}
.kpi-label {font-size:14px;color:#40566B;text-transform:uppercase;letter-spacing:.55px;font-weight:750;}
.kpi-value {font-size:32px;font-weight:850;color:#102B45;margin-top:7px;}
.small-muted {font-size:13px;color:#536779;}
div.stButton > button[kind="primary"] {background:#0D8059;border:0;font-weight:850;font-size:16px;min-height:52px;}
div[data-testid="stDataFrame"] {background:white;border:1px solid #CCD7E2;border-radius:10px;}
.stApp, .stMarkdown, .stText, label, p, li {font-size:16px;}
div[data-testid="stDataFrame"] * {font-size:14px !important;}
div[data-testid="stMetricValue"] {font-size:30px !important;}
div[data-testid="stMetricLabel"] {font-size:14px !important;font-weight:700 !important;}
div[data-testid="stSelectbox"] label, div[data-testid="stRadio"] label {font-size:15px !important;font-weight:700 !important;}
div[data-testid="stAlert"] {font-size:15px !important;}
/* V1.7 responsive trading-terminal layer */
.block-container {padding-top:1.35rem;padding-bottom:5rem;max-width:1600px;}
.hero {box-shadow:0 10px 28px rgba(7,26,44,.12);}
[data-testid="stMetric"] {background:#fff;border:1px solid #DCE4EC;border-radius:12px;padding:12px 14px;}
[data-testid="stTabs"] button {font-weight:750;}
[data-testid="stDataFrame"] {overflow:hidden;}
button, [role="button"] {border-radius:10px !important;}
@media (max-width: 900px) {
  .block-container {padding-left:1rem;padding-right:1rem;padding-top:.7rem;}
  .hero {padding:20px 18px;border-radius:12px;}
  .hero h1 {font-size:clamp(23px,6vw,32px);line-height:1.15;}
  .hero p {font-size:11px;line-height:1.45;letter-spacing:.5px;}
  [data-testid="stMetric"] {padding:9px 10px;}
  div[data-testid="stMetricValue"] {font-size:22px !important;}
  div[data-testid="stMetricLabel"] {font-size:12px !important;}
  div[data-testid="stDataFrame"] {font-size:12px !important;}
  iframe {max-width:100% !important;}
  [data-testid="stPlotlyChart"] {overflow-x:auto;}
}
@media (max-width: 600px) {
  .block-container {padding-left:.65rem;padding-right:.65rem;}
  .hero {padding:17px 14px;margin-bottom:12px;}
  .hero h1 {font-size:23px;}
  .hero p {font-size:10px;}
  div.stButton > button {min-height:46px;font-size:14px;}
  [data-testid="stHorizontalBlock"] {gap:.55rem;}
  [data-testid="stDataFrame"] [role="grid"] {font-size:11px !important;}
  [data-testid="stSidebar"] {min-width: min(85vw, 330px);}
}

</style>
""", unsafe_allow_html=True)

def find_universe_path() -> Path | None:
    candidates = [
        APP_DIR / "top150_atv20_selected.csv",
        Path.cwd() / "top150_atv20_selected.csv",
        DEFAULT_UNIVERSE,
        Path(r"C:\MASTER_ANALYSIS_IDX\top150_atv20_selected.csv"),
    ]
    for p in candidates:
        if p.exists():
            return p
    return None

def load_universe() -> tuple[list[str], str]:
    p = find_universe_path()
    if p is None:
        return [], ""
    u = pd.read_csv(p)
    col = "symbol" if "symbol" in u.columns else ("ticker" if "ticker" in u.columns else None)
    if col is None:
        raise ValueError("Universe CSV wajib memiliki kolom symbol atau ticker.")
    raw = u[col].dropna().astype(str).str.strip().str.upper()
    symbols = []
    for x in raw:
        x = x.replace(".JK", "")
        if x and x not in symbols:
            symbols.append(x)
    return symbols[:150], str(p)

def clean_yf_frame(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        # yfinance may return (Price, Ticker) or (Ticker, Price)
        if ticker in df.columns.get_level_values(-1):
            df = df.xs(ticker, axis=1, level=-1)
        elif ticker in df.columns.get_level_values(0):
            df = df.xs(ticker, axis=1, level=0)
        else:
            return pd.DataFrame()
    df = df.copy()
    df.columns = [str(c).lower().replace(" ", "_") for c in df.columns]
    aliases = {"adj_close": "adjclose"}
    df = df.rename(columns=aliases)
    required = ["open", "high", "low", "close", "volume"]
    if not all(c in df.columns for c in required):
        return pd.DataFrame()
    # auto_adjust=True means OHLC are adjusted consistently.
    out = df[required].copy()
    out.index = pd.to_datetime(out.index).tz_localize(None) if getattr(df.index, "tz", None) is not None else pd.to_datetime(out.index)
    out = out[~out.index.duplicated(keep="last")].sort_index()
    for c in required:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out.dropna(subset=["open", "high", "low", "close"])

@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def download_market_batch(tickers: tuple[str, ...], period: str = DOWNLOAD_PERIOD) -> pd.DataFrame:
    """Cached Yahoo Finance batch. A cached batch is reused on repeat scans."""
    return yf.download(
        tickers=list(tickers), period=period, interval="1d",
        auto_adjust=True, group_by="ticker", threads=True,
        progress=False, timeout=20
    )

def download_market_data(symbols: tuple[str, ...], period: str = DOWNLOAD_PERIOD, on_batch=None):
    """Download the universe in moderate parallel batches and report progress."""
    result, failures = {}, []
    tickers = [f"{s}.JK" for s in symbols]
    batch_size = 30
    batches = [tickers[i:i + batch_size] for i in range(0, len(tickers), batch_size)]
    for batch_no, batch in enumerate(batches, start=1):
        try:
            raw = download_market_batch(tuple(batch), period)
            for ticker in batch:
                frame = clean_yf_frame(raw, ticker)
                symbol = ticker.replace(".JK", "")
                if len(frame) >= 60:
                    result[symbol] = frame
                else:
                    failures.append(symbol)
        except Exception:
            failures.extend([t.replace(".JK", "") for t in batch])
        if on_batch:
            on_batch(batch_no, len(batches), len(result), len(set(failures)))
    return result, sorted(set(failures))

def wilder_rma(series: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's RMA: SMA seed followed by recursive alpha=1/period smoothing."""
    values = pd.to_numeric(series, errors="coerce")
    out = pd.Series(np.nan, index=values.index, dtype=float)
    valid = values.dropna()
    if len(valid) < period:
        return out
    seed_pos = values.index.get_indexer([valid.index[period - 1]])[0]
    prev = float(valid.iloc[:period].mean())
    out.iloc[seed_pos] = prev
    for pos in range(seed_pos + 1, len(values)):
        value = values.iloc[pos]
        if pd.isna(value):
            continue
        prev = prev + (float(value) - prev) / period
        out.iloc[pos] = prev
    return out

@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def download_ihsg_context(period: str = "3mo") -> pd.DataFrame:
    """Download Yahoo Finance IHSG proxy (^JKSE); context only, not official IDX feed."""
    try:
        raw = yf.download("^JKSE", period=period, interval="1d", auto_adjust=True,
                          progress=False, threads=False, timeout=20)
        if raw is None or raw.empty:
            return pd.DataFrame()
        if isinstance(raw.columns, pd.MultiIndex):
            raw.columns = raw.columns.get_level_values(0)
        raw.columns = [str(c).lower().replace(" ", "_") for c in raw.columns]
        needed = [c for c in ["open", "high", "low", "close", "volume"] if c in raw.columns]
        out = raw[needed].copy()
        out.index = pd.to_datetime(out.index)
        if getattr(out.index, "tz", None) is not None:
            out.index = out.index.tz_localize(None)
        return out.dropna(subset=["close"]).sort_index()
    except Exception:
        return pd.DataFrame()

def build_market_breadth(daily_df: pd.DataFrame, frames: dict) -> tuple[pd.DataFrame, dict]:
    rows = []
    for symbol, frame in frames.items():
        if frame is None or len(frame) < 2:
            continue
        prev_close = float(frame["close"].iloc[-2])
        last_close = float(frame["close"].iloc[-1])
        if not np.isfinite(prev_close) or prev_close == 0:
            continue
        change_pct = (last_close / prev_close - 1) * 100
        rows.append({"symbol": symbol, "close": last_close, "change_pct": change_pct})
    breadth = pd.DataFrame(rows)
    if breadth.empty:
        return breadth, {"advancers": 0, "decliners": 0, "unchanged": 0, "coverage": 0}
    stats = {
        "advancers": int((breadth.change_pct > 0).sum()),
        "decliners": int((breadth.change_pct < 0).sum()),
        "unchanged": int((breadth.change_pct == 0).sum()),
        "coverage": int(len(breadth)),
    }
    return breadth.sort_values("change_pct", ascending=False), stats

def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = wilder_rma(gain, period)
    avg_loss = wilder_rma(loss, period)
    rs = avg_gain / avg_loss.replace(0, np.nan)
    out = 100 - (100 / (1 + rs))
    out = out.mask((avg_loss == 0) & (avg_gain > 0), 100.0)
    out = out.mask((avg_gain == 0) & (avg_loss > 0), 0.0)
    out = out.mask((avg_gain == 0) & (avg_loss == 0), 50.0)
    return out

def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    x = df.copy()
    c = x["close"]
    x["ma20"] = c.rolling(20, min_periods=20).mean()
    x["ma50"] = c.rolling(50, min_periods=50).mean()
    x["ma200"] = c.rolling(200, min_periods=200).mean()
    x["rsi14"] = rsi(c)
    ema12 = c.ewm(span=12, adjust=False, min_periods=12).mean()
    ema26 = c.ewm(span=26, adjust=False, min_periods=26).mean()
    x["macd"] = ema12 - ema26
    x["macd_signal"] = x["macd"].ewm(span=9, adjust=False, min_periods=9).mean()
    x["macd_hist"] = x["macd"] - x["macd_signal"]
    x["bb_mid"] = c.rolling(20, min_periods=20).mean()
    sd = c.rolling(20, min_periods=20).std()
    x["bb_upper"] = x["bb_mid"] + 2 * sd
    x["bb_lower"] = x["bb_mid"] - 2 * sd
    prev = c.shift(1)
    tr = pd.concat([
        x["high"] - x["low"],
        (x["high"] - prev).abs(),
        (x["low"] - prev).abs()
    ], axis=1).max(axis=1)
    x["atr14"] = wilder_rma(tr, 14)
    x["vol_ma20"] = x["volume"].rolling(20, min_periods=20).mean()
    x["volume_ratio"] = x["volume"] / x["vol_ma20"]
    return x

def weekly_levels(df: pd.DataFrame) -> dict:
    # Only completed Friday-ended weekly bars are used.
    w = df[["open", "high", "low", "close", "volume"]].resample("W-FRI").agg({
        "open": "first", "high": "max", "low": "min",
        "close": "last", "volume": "sum"
    }).dropna(subset=["open", "high", "low", "close"])
    if len(w) and w.index[-1].date() > df.index[-1].date():
        w = w.iloc[:-1]
    elif len(w) and w.index[-1].date() == df.index[-1].date() and df.index[-1].weekday() != 4:
        w = w.iloc[:-1]
    if len(w) < 20:
        return {"weekly_status": "INSUFFICIENT_WEEKLY_HISTORY"}
    prev = w["close"].shift(1)
    tr = pd.concat([(w.high-w.low), (w.high-prev).abs(), (w.low-prev).abs()], axis=1).max(axis=1)
    atr = wilder_rma(tr, 14)
    w["atr14"] = atr

    # Confirmed pivots: 2 left / 2 right. Only pivots with two right bars are available.
    lows, highs = [], []
    for i in range(2, len(w)-2):
        low_window = w["low"].iloc[i-2:i+3]
        high_window = w["high"].iloc[i-2:i+3]
        if w["low"].iloc[i] == low_window.min() and (w["low"].iloc[i] < low_window.drop(w.index[i]).min()):
            lows.append((i, float(w["low"].iloc[i])))
        if w["high"].iloc[i] == high_window.max() and (w["high"].iloc[i] > high_window.drop(w.index[i]).max()):
            highs.append((i, float(w["high"].iloc[i])))

    last = w.iloc[-1]
    close = float(last["close"])
    a = float(last["atr14"]) if pd.notna(last["atr14"]) else np.nan
    if not np.isfinite(a) or a <= 0:
        return {"weekly_status": "ATR_NOT_READY"}
    entry = close - 0.25 * a
    atr_stop = entry - 1.0 * a
    valid_lows = [(i, p) for i, p in lows if p < entry]
    structure_stop = np.nan
    if valid_lows:
        i_low, p_low = valid_lows[-1]
        structure_stop = p_low - 0.10 * a
    valid_stops = [v for v in [atr_stop, structure_stop] if np.isfinite(v) and 0 < v < entry]
    stop = max(valid_stops) if valid_stops else np.nan
    valid_highs = [(i, p) for i, p in highs if p > close]
    target = np.nan
    pivot_age = np.nan
    if valid_highs:
        i_high, target = min(valid_highs, key=lambda z: z[1])
        pivot_age = len(w)-1-i_high
    risk_pct = ((entry-stop)/entry*100) if np.isfinite(stop) and entry > 0 else np.nan
    target_atr = ((target-close)/a) if np.isfinite(target) else np.nan
    rr = ((target-entry)/(entry-stop)) if np.isfinite(target) and np.isfinite(stop) and entry > stop else np.nan
    eligible = (
        np.isfinite(risk_pct) and risk_pct <= 10
        and np.isfinite(target_atr) and target_atr <= 4
        and np.isfinite(pivot_age) and pivot_age <= 26
        and np.isfinite(rr) and rr >= 2
    )
    # TP1 is an explicitly provisional 2R waypoint; TP2 is the confirmed structure target.
    tp1 = entry + 2 * (entry-stop) if np.isfinite(stop) else np.nan
    return {
        "weekly_status": "READY", "weekly_close": close, "weekly_atr14": a,
        "entry_point": entry, "stop_loss": stop, "tp1_2r_provisional": tp1,
        "tp2_structure": target, "risk_pct": risk_pct, "target_distance_atr": target_atr,
        "pivot_age_weeks": pivot_age, "risk_reward": rr, "hybrid_eligible": bool(eligible),
        "last_completed_week": str(w.index[-1].date()),
        "atr_stop": atr_stop, "structure_stop": structure_stop
    }

def analyse_one(symbol: str, raw: pd.DataFrame) -> dict:
    x = add_indicators(raw)
    last = x.iloc[-1]
    level = weekly_levels(x)
    close = float(last.close)
    ma20, ma50, ma200 = last.ma20, last.ma50, last.ma200
    hist, rv = last.macd_hist, last.rsi14
    tech_ok = pd.notna(ma50) and pd.notna(hist) and close > ma50 and hist > 0
    # Trend label uses the same MA20/MA50/MA200 classification as Daily Trading,
    # so both scanner tables are directly comparable. The weekly setup engine
    # and its pivot/ATR/risk calculations remain separate and unchanged.
    if pd.notna(ma20) and pd.notna(ma50) and pd.notna(ma200):
        if close > ma20 > ma50 > ma200:
            trend = "BULLISH"
        elif close < ma20 < ma50 < ma200:
            trend = "BEARISH"
        else:
            trend = "SIDEWAYS"
    else:
        trend = "INSUFFICIENT MA DATA"
    if level.get("weekly_status") != "READY":
        signal = "INSUFFICIENT DATA"
    elif level.get("hybrid_eligible"):
        signal = "WEEKLY SETUP ELIGIBLE"
    elif tech_ok:
        signal = "WATCHLIST"
    else:
        signal = "WAIT"
    score = 0
    score += 25 if pd.notna(ma20) and close > ma20 else 0
    score += 20 if pd.notna(ma50) and close > ma50 else 0
    score += 15 if pd.notna(ma200) and close > ma200 else 0
    score += 15 if pd.notna(hist) and hist > 0 else 0
    score += 10 if pd.notna(rv) and 50 <= rv <= 70 else 0
    score += 10 if pd.notna(last.volume_ratio) and last.volume_ratio >= 1 else 0
    score += 5 if trend == "BULLISH" else 0
    return {
        "symbol": symbol, "ticker": f"{symbol}.JK", "date": x.index[-1].date().isoformat(),
        "close": close, "ma20": ma20, "ma50": ma50, "ma200": ma200,
        "rsi14": rv, "macd": last.macd, "macd_signal": last.macd_signal,
        "macd_hist": hist, "volume": last.volume, "vol_ma20": last.vol_ma20,
        "volume_ratio": last.volume_ratio, "bb_upper": last.bb_upper,
        "bb_mid": last.bb_mid, "bb_lower": last.bb_lower, "atr14": last.atr14,
        "trend": trend, "technical_score": score, "signal": signal,
        **level, "_frame": x
    }


def analyse_daily_one(symbol: str, raw: pd.DataFrame) -> dict:
    """Daily Trading scanner: separate EOD setup logic, not the weekly swing engine."""
    x = add_indicators(raw)
    last = x.iloc[-1]
    prev = x.iloc[-2] if len(x) > 1 else last
    close = float(last.close)
    ma20, ma50, ma200 = last.ma20, last.ma50, last.ma200
    rv, hist = last.rsi14, last.macd_hist
    vol_ratio = last.volume_ratio
    atr = last.atr14

    # EOD screening conditions. These are watchlist flags, not intraday executions.
    trend_ok = pd.notna(ma20) and pd.notna(ma50) and close > ma20 > ma50
    if pd.notna(ma20) and pd.notna(ma50) and pd.notna(ma200):
        if close > ma20 > ma50 > ma200:
            daily_trend = "BULLISH"
        elif close < ma20 < ma50 < ma200:
            daily_trend = "BEARISH"
        else:
            daily_trend = "SIDEWAYS"
    else:
        daily_trend = "INSUFFICIENT MA DATA"
    momentum_ok = pd.notna(rv) and 50 <= rv <= 70 and pd.notna(hist) and hist > 0
    volume_ok = pd.notna(vol_ratio) and vol_ratio >= 1.2
    breakout_watch = pd.notna(prev.high) and close >= float(prev.high)
    score = (
        30 * int(trend_ok) + 25 * int(momentum_ok) +
        20 * int(volume_ok) + 15 * int(breakout_watch) +
        10 * int(pd.notna(ma200) and close > ma200)
    )

    if not (pd.notna(atr) and atr > 0):
        signal = "INSUFFICIENT DATA"
    elif trend_ok and momentum_ok and volume_ok and breakout_watch:
        signal = "DAILY SETUP — CONFIRM INTRADAY"
    elif score >= 60:
        signal = "DAILY WATCHLIST"
    else:
        signal = "WAIT"

    # Indicative planning levels only. Entry is prior-day high + 0.10 ATR.
    # Actual entry requires live price/volume confirmation during the session.
    entry = float(prev.high) + 0.10 * float(atr) if pd.notna(atr) and pd.notna(prev.high) else np.nan
    stop = entry - 1.0 * float(atr) if np.isfinite(entry) and pd.notna(atr) else np.nan
    risk = entry - stop if np.isfinite(entry) and np.isfinite(stop) else np.nan
    tp1 = entry + 1.5 * risk if np.isfinite(risk) else np.nan
    tp2 = entry + 2.0 * risk if np.isfinite(risk) else np.nan

    return {
        "symbol": symbol, "ticker": f"{symbol}.JK",
        "date": x.index[-1].date().isoformat(), "close": close,
        "ma20": ma20, "ma50": ma50, "ma200": ma200,
        "rsi14": rv, "macd": last.macd, "macd_signal": last.macd_signal,
        "macd_hist": hist, "volume": last.volume, "vol_ma20": last.vol_ma20,
        "volume_ratio": vol_ratio, "atr14": atr,
        "daily_trend": daily_trend,
        "daily_trend_ok": bool(trend_ok), "daily_momentum_ok": bool(momentum_ok),
        "daily_volume_ok": bool(volume_ok), "daily_breakout_watch": bool(breakout_watch),
        "daily_score": int(score), "daily_signal": signal,
        "daily_entry": entry, "daily_stop_loss": stop,
        "daily_tp1_1_5r": tp1, "daily_tp2_2r": tp2,
        "_frame": x
    }

def load_watchlists() -> dict:
    """Load persistent local watchlists; tolerate missing or malformed files."""
    default = {"daily": [], "weekly": []}
    try:
        if WATCHLIST_FILE.exists():
            payload = json.loads(WATCHLIST_FILE.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                for key in default:
                    items = payload.get(key, [])
                    default[key] = items if isinstance(items, list) else []
    except Exception:
        pass
    return default

def save_watchlists(payload: dict) -> None:
    """Persist watchlist metadata next to the app; no price data is stored."""
    WATCHLIST_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

def watchlist_snapshot(strategy: str, symbol: str, daily_df: pd.DataFrame, weekly_df: pd.DataFrame) -> dict:
    source = daily_df if strategy == "daily" else weekly_df
    match = source[source.symbol.eq(symbol)] if source is not None and not source.empty else pd.DataFrame()
    if match.empty:
        return {"symbol": symbol, "last_price": np.nan}
    row = match.iloc[0]
    if strategy == "daily":
        return {"symbol": symbol, "last_price": row.get("close"), "trend": row.get("daily_trend"),
                "signal": row.get("daily_signal"), "entry": row.get("daily_entry"),
                "stop": row.get("daily_stop_loss"), "tp1": row.get("daily_tp1_1_5r"),
                "tp2": row.get("daily_tp2_2r"), "scan_date": row.get("date")}
    return {"symbol": symbol, "last_price": row.get("close"), "trend": row.get("trend"),
            "signal": row.get("signal"), "entry": row.get("entry_point"),
            "stop": row.get("stop_loss"), "tp1": row.get("tp1_2r_provisional"),
            "tp2": row.get("tp2_structure"), "risk_pct": row.get("risk_pct"),
            "risk_reward": row.get("risk_reward"), "scan_date": row.get("date")}

def monitor_state(item: dict, snapshot: dict) -> str:
    """Flag observable price-level events from the latest EOD close."""
    price = snapshot.get("last_price")
    stop, tp2 = snapshot.get("stop"), snapshot.get("tp2")
    try:
        if pd.notna(price) and pd.notna(stop) and float(price) <= float(stop):
            return "INVALID · CLOSE ≤ SL"
        if pd.notna(price) and pd.notna(tp2) and float(price) >= float(tp2):
            return "TARGET REACHED"
    except (TypeError, ValueError):
        pass
    return item.get("status", "WATCH")

def money(v):
    return "—" if pd.isna(v) else f"Rp {v:,.0f}"


def daily_rank_reason(row) -> str:
    reasons = []
    if bool(row.get("daily_trend_ok", False)):
        reasons.append("Trend: Close > MA20 > MA50")
    if bool(row.get("daily_momentum_ok", False)):
        reasons.append("Momentum: RSI 50–70 + MACD positif")
    if bool(row.get("daily_volume_ok", False)):
        reasons.append("Volume ≥1,2× rata-rata")
    if bool(row.get("daily_breakout_watch", False)):
        reasons.append("Uji/tembus high sebelumnya")
    if pd.notna(row.get("ma200")) and row.get("close", 0) > row.get("ma200", np.inf):
        reasons.append("Harga di atas MA200")
    return "; ".join(reasons) if reasons else "Belum memenuhi konfirmasi utama"


def weekly_rank_reason(row) -> str:
    reasons = []
    close = row.get("close", np.nan)
    for key, label in [("ma20", "MA20"), ("ma50", "MA50"), ("ma200", "MA200")]:
        value = row.get(key, np.nan)
        if pd.notna(value) and pd.notna(close) and close > value:
            reasons.append(f"Harga > {label}")
    if pd.notna(row.get("macd_hist")) and row.get("macd_hist") > 0:
        reasons.append("MACD histogram positif")
    if pd.notna(row.get("rsi14")) and 50 <= row.get("rsi14") <= 70:
        reasons.append("RSI dalam zona 50–70")
    if pd.notna(row.get("volume_ratio")) and row.get("volume_ratio") >= 1:
        reasons.append("Volume ≥ rata-rata")
    if row.get("hybrid_eligible", False):
        reasons.append("Lolos filter risiko & target Weekly")
    return "; ".join(reasons) if reasons else "Belum memenuhi konfirmasi teknikal utama"


def ranking_display(df: pd.DataFrame, strategy: str, limit: int | None = None) -> pd.DataFrame:
    """Compact, explainable ranking view; does not change scanner scores or signals."""
    if df is None or df.empty:
        return pd.DataFrame()
    view = df.head(limit).copy() if limit else df.copy()
    if strategy == "daily":
        cols = ["rank", "symbol", "close", "daily_trend", "daily_signal", "daily_score",
                "daily_entry", "daily_stop_loss", "daily_tp1_1_5r", "daily_tp2_2r", "rank_reason"]
    else:
        cols = ["rank", "symbol", "close", "trend", "signal", "technical_score",
                "entry_point", "stop_loss", "tp1_2r_provisional", "tp2_structure",
                "risk_pct", "risk_reward", "rank_reason"]
    return view[[c for c in cols if c in view.columns]]

def make_chart(df: pd.DataFrame, symbol: str, display_period: str = "6mo"):
    # Display window is user-selectable; indicator calculations retain the full
    # downloaded history so MA200 remains available even on a 1-month chart.
    month_map = {"1mo": 1, "3mo": 3, "6mo": 6, "1y": 12, "2y": 24, "5y": 60}
    months = month_map.get(display_period, 6)
    cutoff = df.index.max() - pd.DateOffset(months=months)
    d = df.loc[df.index >= cutoff].copy()
    if d.empty:
        d = df.tail(30)
    fig = make_subplots(rows=4, cols=1, shared_xaxes=True,
                        vertical_spacing=0.025, row_heights=[0.52,0.16,0.16,0.16],
                        subplot_titles=("Price • MA20/50/200 • Bollinger Bands","Volume","RSI 14","MACD"))
    fig.add_trace(go.Candlestick(x=d.index, open=d.open, high=d.high, low=d.low, close=d.close, name="Price"), row=1,col=1)
    for col, name, color in [("ma20","MA20","#E3B341"),("ma50","MA50","#2F80ED"),("ma200","MA200","#8E5CC2"),
                             ("bb_upper","BB Upper","#93A4B5"),("bb_mid","BB Mid","#B3C0CC"),("bb_lower","BB Lower","#93A4B5")]:
        fig.add_trace(go.Scatter(x=d.index,y=d[col],name=name,line=dict(width=1,color=color)),row=1,col=1)
    fig.add_trace(go.Bar(x=d.index,y=d.volume,name="Volume",marker_color="#7894AA"),row=2,col=1)
    fig.add_trace(go.Scatter(x=d.index,y=d.rsi14,name="RSI",line=dict(color="#8E5CC2",width=1.5)),row=3,col=1)
    fig.add_hline(y=70,line_dash="dot",line_color="#D94B55",row=3,col=1)
    fig.add_hline(y=30,line_dash="dot",line_color="#16A36A",row=3,col=1)
    fig.add_trace(go.Bar(x=d.index,y=d.macd_hist,name="MACD Histogram",marker_color="#7894AA"),row=4,col=1)
    fig.add_trace(go.Scatter(x=d.index,y=d.macd,name="MACD",line=dict(color="#2F80ED",width=1.3)),row=4,col=1)
    fig.add_trace(go.Scatter(x=d.index,y=d.macd_signal,name="Signal",line=dict(color="#E3B341",width=1.3)),row=4,col=1)
    fig.update_layout(height=850,template="plotly_white",margin=dict(l=10,r=10,t=50,b=10),
                      legend=dict(orientation="h",y=1.02),xaxis_rangeslider_visible=False)
    fig.update_xaxes(showgrid=False)
    return fig

def tradingview(symbol: str):
    # TradingView symbol format for Indonesian equities.
    tv_symbol = f"IDX:{symbol}"
    html = f"""
    <div class="tradingview-widget-container" style="height:600px;width:100%">
      <div id="tv_chart" style="height:600px;width:100%"></div>
      <script type="text/javascript" src="https://s3.tradingview.com/tv.js"></script>
      <script type="text/javascript">
      new TradingView.widget({{
        "autosize": true, "symbol": "{tv_symbol}", "interval": "D",
        "timezone": "Asia/Jakarta", "theme": "light", "style": "1",
        "locale": "id", "enable_publishing": false, "allow_symbol_change": true,
        "container_id": "tv_chart", "studies": [
          "STD;Bollinger_Bands", "STD;Volume", "STD;RSI", "STD;MACD"
        ]
      }});
      </script>
    </div>"""
    components.html(html, height=610, scrolling=False)

st.markdown('<div class="hero"><h1>MASTER ANALISA SAHAM</h1><p>PROFESSIONAL TRADING TERMINAL · DAILY & WEEKLY · RESPONSIVE WEB APP</p></div>', unsafe_allow_html=True)

with st.sidebar:
    st.markdown("## MASTER ANALISA SAHAM")
    st.caption("AUTO SCANNER · STREAMLIT")
    universe, universe_path = [], ""
    try:
        universe, universe_path = load_universe()
    except Exception as e:
        st.error(str(e))
    st.write(f"Universe tersedia: **{len(universe)} / 150**")
    period = st.selectbox(
        "Rentang historis grafik",
        ["1mo", "3mo", "6mo", "1y", "2y", "5y"],
        index=2,
        format_func=lambda x: {"1mo":"1 Bulan","3mo":"3 Bulan","6mo":"6 Bulan","1y":"1 Tahun","2y":"2 Tahun","5y":"5 Tahun"}[x]
    )
    view = st.radio(
        "Pilih dashboard",
        ["Overview", "Market Overview", "Top Ranking", "Daily Trading", "Weekly Swing", "Dual Watchlist", "Stock Detail", "Methodology & Data"],
        index=0
    )
    scan_now_sidebar = st.button("🔄 SCAN NOW", type="primary", use_container_width=True,
                                  disabled=len(universe) == 0, key="scan_now_sidebar")
    st.caption("Di HP, tombol SCAN NOW juga tersedia di halaman utama. Data Yahoo Finance memakai cache 15 menit.")
    st.divider()
    st.caption("DRY RUN / READ ONLY · Tidak mengirim order.")

# Keep the primary scan action in the main page so it remains visible on phones,
# where Streamlit's sidebar is collapsed by default.
scan_now_main = st.button("🔄 SCAN NOW", type="primary", use_container_width=True,
                          disabled=len(universe) == 0, key="scan_now_main")
if universe:
    st.caption(f"Siap memindai {len(universe)} saham. Proses ditampilkan per batch agar tidak terlihat macet.")
else:
    st.error("Universe saham belum ditemukan. Pastikan file top150_atv20_selected.csv ada di root repository GitHub.")
scan_now = bool(scan_now_sidebar or scan_now_main)

if "scan_results" not in st.session_state:
    st.session_state.scan_results = None
    st.session_state.daily_results = None
    st.session_state.scan_frames = {}
    st.session_state.scan_failures = []
    st.session_state.scan_time = None
    st.session_state.ihsg_data = pd.DataFrame()

if scan_now:
    fetch_period = "5y" if period == "5y" else "2y"
    progress_bar = st.progress(0, text="Menyiapkan pemindaian...")
    with st.status(f"Memindai {len(universe)} saham dari Yahoo Finance...", expanded=True) as scan_status:
        def update_download_progress(batch_no, total_batches, downloaded, failed):
            pct = int(batch_no / max(total_batches, 1) * 70)
            progress_bar.progress(pct, text=f"Unduh data: batch {batch_no}/{total_batches} · {downloaded} saham tersedia · {failed} gagal/kurang data")
            scan_status.update(label=f"Mengunduh data pasar · batch {batch_no}/{total_batches}", state="running")

        data, failures = download_market_data(tuple(universe), fetch_period, on_batch=update_download_progress)
        progress_bar.progress(75, text=f"Unduhan selesai: {len(data)} saham memiliki data memadai. Mengambil konteks IHSG...")
        ihsg_data = download_ihsg_context("3mo")
        weekly_rows, daily_rows, frames = [], [], {}
        total_symbols = max(len(data), 1)
        for idx, (sym, frame) in enumerate(data.items(), start=1):
            try:
                weekly = analyse_one(sym, frame)
                daily = analyse_daily_one(sym, frame)
                frames[sym] = weekly.pop("_frame")
                daily.pop("_frame")
                weekly_rows.append(weekly)
                daily_rows.append(daily)
            except Exception:
                failures.append(sym)
            if idx == total_symbols or idx % 10 == 0:
                pct = 75 + int(idx / total_symbols * 25)
                progress_bar.progress(min(pct, 100), text=f"Menghitung indikator dan sinyal: {idx}/{len(data)} saham")
        weekly_df = pd.DataFrame(weekly_rows)
        daily_df = pd.DataFrame(daily_rows)
        if not weekly_df.empty:
            weekly_df = weekly_df.sort_values(["hybrid_eligible","technical_score"], ascending=[False,False]).reset_index(drop=True)
            weekly_df.insert(0,"rank",range(1,len(weekly_df)+1))
        if not daily_df.empty:
            daily_df = daily_df.sort_values(["daily_score","volume_ratio"], ascending=[False,False]).reset_index(drop=True)
            daily_df.insert(0,"rank",range(1,len(daily_df)+1))
            daily_df["rank_reason"] = daily_df.apply(daily_rank_reason, axis=1)
        if not weekly_df.empty:
            weekly_df["rank_reason"] = weekly_df.apply(weekly_rank_reason, axis=1)
        st.session_state.scan_results = weekly_df
        st.session_state.daily_results = daily_df
        st.session_state.scan_frames = frames
        st.session_state.scan_failures = sorted(set(failures))
        st.session_state.scan_time = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
        st.session_state.ihsg_data = ihsg_data
        progress_bar.progress(100, text="Pemindaian selesai.")
        scan_status.update(label=f"Scan selesai · {len(weekly_df)} saham berhasil dianalisis", state="complete")
    st.success(f"Scan selesai: {len(st.session_state.scan_results)} saham berhasil dianalisis; {len(st.session_state.scan_failures)} gagal/kurang data.")

results = st.session_state.scan_results
daily_results = st.session_state.daily_results
if results is None or daily_results is None:
    st.info("Tekan **SCAN NOW** pada halaman utama atau sidebar untuk mengambil data terbaru. Universe dibaca dari top150_atv20_selected.csv.")
    st.markdown("#### Cakupan analisis")
    cols = st.columns(4)
    for c, label, value in zip(cols,["Universe","Sumber","Refresh cache","Mode"],["Top 150","Yahoo Finance","15 menit","Read only"]):
        c.markdown(f'<div class="kpi"><div class="kpi-label">{label}</div><div class="kpi-value" style="font-size:20px">{value}</div></div>',unsafe_allow_html=True)
    st.stop()

if results.empty:
    st.error("Tidak ada saham yang berhasil dianalisis. Periksa koneksi internet, ticker, atau pembatasan Yahoo Finance.")
    st.stop()

eligible_n = int(results.get("hybrid_eligible", pd.Series(dtype=bool)).fillna(False).sum())
watch_n = int(results.signal.eq("WATCHLIST").sum())
daily_setup_n = int(daily_results.daily_signal.str.startswith("DAILY SETUP", na=False).sum())
daily_watch_n = int(daily_results.daily_signal.eq("DAILY WATCHLIST").sum())
latest_date = max(results.date.max(), daily_results.date.max())
st.caption(f"Universe: {len(universe)} · Scan terakhir: {st.session_state.scan_time} · Sumber: Yahoo Finance (bukan feed resmi BEI).")

if view == "Overview":
    st.subheader("Overview · Daily Trading & Weekly Swing")
    a, b = st.columns(2)
    with a:
        st.markdown("### Daily Trading")
        st.markdown(f'<div class="kpi"><div class="kpi-label">Setup perlu konfirmasi intraday</div><div class="kpi-value">{daily_setup_n}</div></div>', unsafe_allow_html=True)
        st.metric("Daily Watchlist", daily_watch_n)
        st.markdown("#### Top 3 Daily Trading")
        st.dataframe(ranking_display(daily_results, "daily", 3), use_container_width=True, hide_index=True)
        st.caption("Top 3 diambil dari ranking Daily Trading; entry indikatif tetap memerlukan konfirmasi intraday.")
    with b:
        st.markdown("### Weekly Swing")
        st.markdown(f'<div class="kpi"><div class="kpi-label">Weekly setup eligible</div><div class="kpi-value">{eligible_n}</div></div>', unsafe_allow_html=True)
        st.metric("Weekly Watchlist", watch_n)
        st.markdown("#### Top 3 Weekly Swing")
        st.dataframe(ranking_display(results, "weekly", 3), use_container_width=True, hide_index=True)
        st.caption("Top 3 diambil dari ranking Weekly Swing; status eligible tetap mengikuti filter risiko dan target.")
    st.info("Kedua scanner memakai data unduhan yang sama, tetapi perhitungan sinyal, ranking, level Entry/SL/TP, dan tabel hasilnya terpisah.")
    st.caption(f"Tanggal data terakhir: {latest_date} · Saham berhasil dianalisis: {len(results)} · Gagal/kurang data: {len(st.session_state.scan_failures)}")

elif view == "Market Overview":
    st.subheader("MARKET OVERVIEW · IHSG & MARKET BREADTH")
    st.caption("Ringkasan kondisi pasar berdasarkan IHSG proxy Yahoo Finance dan perubahan harian saham dalam universe Top 150 yang berhasil dianalisis.")
    breadth_df, breadth_stats = build_market_breadth(daily_results, st.session_state.scan_frames)
    idx = st.session_state.get("ihsg_data", pd.DataFrame())
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Saham naik", breadth_stats["advancers"])
    k2.metric("Saham turun", breadth_stats["decliners"])
    k3.metric("Tidak berubah", breadth_stats["unchanged"])
    k4.metric("Cakupan universe", f'{breadth_stats["coverage"]} / {len(universe)}')

    if not idx.empty and len(idx) >= 2:
        idx_close = float(idx.close.iloc[-1])
        idx_prev = float(idx.close.iloc[-2])
        idx_change = (idx_close / idx_prev - 1) * 100 if idx_prev else np.nan
        m1, m2, m3 = st.columns(3)
        m1.metric("IHSG · penutupan terakhir", f"{idx_close:,.2f}")
        m2.metric("Perubahan harian IHSG", f"{idx_change:+.2f}%" if pd.notna(idx_change) else "—",
                  delta=f"{idx_change:+.2f}%" if pd.notna(idx_change) else None)
        m3.metric("Tanggal data IHSG", idx.index[-1].date().isoformat())
        idx_plot = idx.tail(60).copy()
        fig_idx = go.Figure()
        fig_idx.add_trace(go.Scatter(x=idx_plot.index, y=idx_plot.close, mode="lines", name="IHSG", line=dict(width=2)))
        fig_idx.update_layout(height=300, template="plotly_white", margin=dict(l=10,r=10,t=25,b=10),
                              title="IHSG · 60 sesi terakhir", yaxis_title="Indeks")
        st.plotly_chart(fig_idx, use_container_width=True)
    else:
        st.warning("Data IHSG dari Yahoo Finance belum tersedia. Breadth saham Top 150 tetap dapat digunakan.")

    st.markdown("### Market breadth · Top 150")
    adv, dec = st.columns(2)
    with adv:
        st.markdown("#### Top advancers")
        st.dataframe(breadth_df.head(10).rename(columns={"symbol":"Saham", "close":"Close", "change_pct":"Perubahan %"}),
                     use_container_width=True, hide_index=True)
    with dec:
        st.markdown("#### Top decliners")
        st.dataframe(breadth_df.tail(10).sort_values("change_pct").rename(columns={"symbol":"Saham", "close":"Close", "change_pct":"Perubahan %"}),
                     use_container_width=True, hide_index=True)

    st.markdown("### Distribusi tren · Daily Trading")
    trend_counts = daily_results.daily_trend.fillna("UNKNOWN").value_counts().rename_axis("Trend").reset_index(name="Jumlah saham")
    t1, t2 = st.columns([1, 1])
    with t1:
        st.dataframe(trend_counts, use_container_width=True, hide_index=True)
    with t2:
        fig_trend = go.Figure(data=[go.Pie(labels=trend_counts["Trend"], values=trend_counts["Jumlah saham"], hole=.55)])
        fig_trend.update_layout(height=280, template="plotly_white", margin=dict(l=10,r=10,t=20,b=10), showlegend=True)
        st.plotly_chart(fig_trend, use_container_width=True)

    st.markdown("### Status strategi · dipisahkan")
    s1, s2 = st.columns(2)
    with s1:
        st.markdown("#### Daily Trading")
        daily_counts = daily_results.daily_signal.value_counts().rename_axis("Sinyal").reset_index(name="Jumlah")
        st.dataframe(daily_counts, use_container_width=True, hide_index=True)
    with s2:
        st.markdown("#### Weekly Swing")
        weekly_counts = results.signal.value_counts().rename_axis("Sinyal").reset_index(name="Jumlah")
        st.dataframe(weekly_counts, use_container_width=True, hide_index=True)

    st.info("Market breadth dihitung hanya dari saham Top 150 yang berhasil diunduh, bukan seluruh saham BEI. IHSG berasal dari Yahoo Finance (^JKSE), bukan feed resmi BEI. Distribusi tren yang ditampilkan adalah klasifikasi MA harian; status Weekly Swing tetap ditampilkan terpisah dan tidak dicampur dengan Daily Trading.")

elif view == "Top Ranking":
    st.subheader("TOP RANKING · DAILY TRADING & WEEKLY SWING")
    st.caption("Ranking dipisahkan per strategi. Skor Daily dan Weekly tidak dibandingkan satu sama lain.")
    tab_daily, tab_weekly = st.tabs(["DAILY TRADING", "WEEKLY SWING"])
    with tab_daily:
        st.markdown("### Top 3 Daily Trading")
        st.dataframe(ranking_display(daily_results, "daily", 3), use_container_width=True, hide_index=True)
        st.markdown("### Top 10 Daily Trading")
        st.dataframe(ranking_display(daily_results, "daily", 10), use_container_width=True, hide_index=True)
        st.download_button("Unduh Top 10 Daily CSV", ranking_display(daily_results, "daily", 10).to_csv(index=False).encode("utf-8-sig"),
                           "top10_daily_trading.csv", "text/csv")
        st.info("Urutan Daily: skor setup tertinggi, lalu volume relatif. Skor adalah ukuran kesesuaian aturan screener, bukan probabilitas profit.")
    with tab_weekly:
        st.markdown("### Top 3 Weekly Swing")
        st.dataframe(ranking_display(results, "weekly", 3), use_container_width=True, hide_index=True)
        st.markdown("### Top 10 Weekly Swing")
        st.dataframe(ranking_display(results, "weekly", 10), use_container_width=True, hide_index=True)
        st.download_button("Unduh Top 10 Weekly CSV", ranking_display(results, "weekly", 10).to_csv(index=False).encode("utf-8-sig"),
                           "top10_weekly_swing.csv", "text/csv")
        st.info("Urutan Weekly: setup eligible didahulukan, kemudian technical score. Kandidat tidak eligible tetap terlihat agar watchlist tidak menyembunyikan kondisi pasar.")

elif view == "Daily Trading":
    st.subheader("DAILY TRADING · EOD SCREENER")
    st.warning("Sinyal berasal dari candle harian Yahoo Finance. Entry indikatif perlu konfirmasi harga, spread, dan volume intraday sebelum keputusan transaksi.")
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Universe dianalisis", len(daily_results))
    c2.metric("Setup konfirmasi intraday", daily_setup_n)
    c3.metric("Watchlist", daily_watch_n)
    c4.metric("Tanggal data", daily_results.date.max())
    daily_table = daily_results[[
        "rank","symbol","date","close","daily_trend","daily_signal","daily_score",
        "ma20","ma50","ma200","rsi14","macd_hist","volume","volume_ratio",
        "daily_entry","daily_stop_loss","daily_tp1_1_5r","daily_tp2_2r","rank_reason"
    ]].copy()
    st.dataframe(daily_table, use_container_width=True, hide_index=True)
    st.download_button("Unduh hasil Daily Trading CSV", daily_table.to_csv(index=False).encode("utf-8-sig"),
                       "master_daily_trading_scan.csv", "text/csv")
    st.markdown("#### Kriteria pemeringkatan Daily Trading")
    st.write("Trend harga di atas MA20 dan MA50; momentum RSI 50–70 dan MACD histogram positif; volume minimal 1,2× rata-rata 20 hari; serta penutupan menguji/menembus high hari sebelumnya.")
    st.caption("Entry = high hari sebelumnya + 0,10 ATR; SL = 1 ATR; TP1 = 1,5R; TP2 = 2R. Ini level rencana awal, belum tervalidasi sebagai strategi profit.")

elif view == "Weekly Swing":
    st.subheader("WEEKLY SWING · STRATEGI TERPISAH")
    st.warning("Weekly Swing tetap menggunakan metodologi yang sudah disepakati: pivot mingguan terkonfirmasi, ATR mingguan, hybrid stop, risk maksimum 10%, target maksimum 4 ATR, pivot maksimum 26 minggu.")
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Universe dianalisis", len(results))
    c2.metric("Setup eligible", eligible_n)
    c3.metric("Watchlist", watch_n)
    c4.metric("Tanggal data", results.date.max())
    only_eligible = st.toggle("Tampilkan hanya Weekly Setup Eligible", value=False)
    table = results[results.hybrid_eligible.fillna(False)] if only_eligible else results
    weekly_cols = ["rank","symbol","date","close","trend","signal","technical_score","ma20","ma50","ma200",
                   "rsi14","macd_hist","volume_ratio","entry_point","stop_loss","tp1_2r_provisional",
                   "tp2_structure","risk_pct","risk_reward","rank_reason"]
    weekly_table = table[[c for c in weekly_cols if c in table.columns]]
    st.dataframe(weekly_table, use_container_width=True, hide_index=True)
    st.download_button("Unduh hasil Weekly Swing CSV", weekly_table.to_csv(index=False).encode("utf-8-sig"),
                       "master_weekly_swing_scan.csv", "text/csv")

elif view == "Dual Watchlist":
    st.subheader("DUAL WATCHLIST · PEMANTAUAN TERPISAH")
    st.caption("Watchlist disimpan lokal pada file master_analisa_watchlist.json di folder aplikasi. Harga dan level mengikuti hasil scan terakhir.")
    saved = load_watchlists()
    add_daily, add_weekly = st.tabs(["TAMBAH DAILY", "TAMBAH WEEKLY"])
    with add_daily:
        daily_symbols = sorted(daily_results.symbol.astype(str).unique().tolist())
        with st.form("add_daily_watch_form"):
            d_symbol = st.selectbox("Pilih saham Daily Trading", daily_symbols, key="watch_daily_symbol")
            d_status = st.selectbox("Status pemantauan", ["READY", "WATCH", "WAIT"], index=1, key="watch_daily_status")
            d_note = st.text_input("Catatan (opsional)", key="watch_daily_note")
            d_submit = st.form_submit_button("＋ Tambahkan ke Daily Watchlist", use_container_width=True)
        if d_submit:
            if not any(x.get("symbol") == d_symbol for x in saved["daily"]):
                saved["daily"].append({"symbol": d_symbol, "status": d_status, "note": d_note, "added_at": datetime.now().isoformat(timespec="seconds")})
                save_watchlists(saved)
                st.success(f"{d_symbol} ditambahkan ke Daily Watchlist.")
                st.rerun()
            else:
                st.warning(f"{d_symbol} sudah ada di Daily Watchlist.")
    with add_weekly:
        weekly_symbols = sorted(results.symbol.astype(str).unique().tolist())
        with st.form("add_weekly_watch_form"):
            w_symbol = st.selectbox("Pilih saham Weekly Swing", weekly_symbols, key="watch_weekly_symbol")
            w_status = st.selectbox("Status pemantauan", ["READY", "WATCH", "WAIT"], index=1, key="watch_weekly_status")
            w_note = st.text_input("Catatan (opsional)", key="watch_weekly_note")
            w_submit = st.form_submit_button("＋ Tambahkan ke Weekly Watchlist", use_container_width=True)
        if w_submit:
            if not any(x.get("symbol") == w_symbol for x in saved["weekly"]):
                saved["weekly"].append({"symbol": w_symbol, "status": w_status, "note": w_note, "added_at": datetime.now().isoformat(timespec="seconds")})
                save_watchlists(saved)
                st.success(f"{w_symbol} ditambahkan ke Weekly Watchlist.")
                st.rerun()
            else:
                st.warning(f"{w_symbol} sudah ada di Weekly Watchlist.")

    tab_d, tab_w = st.tabs([f"DAILY ({len(saved['daily'])})", f"WEEKLY ({len(saved['weekly'])})"])
    for tab, key, source, strat in [(tab_d, "daily", daily_results, "daily"), (tab_w, "weekly", results, "weekly")]:
        with tab:
            items = saved[key]
            if not items:
                st.info("Watchlist masih kosong. Tambahkan saham menggunakan formulir di atas.")
                continue
            display_rows = []
            for item in items:
                snap = watchlist_snapshot(strat, item.get("symbol", ""), daily_results, results)
                state = monitor_state(item, snap)
                display_rows.append({
                    "Saham": item.get("symbol"), "Status": state, "Tren": snap.get("trend", "—"),
                    "Sinyal scanner": snap.get("signal", "—"), "Harga terakhir": snap.get("last_price"),
                    "Entry": snap.get("entry"), "Stop Loss": snap.get("stop"),
                    "TP1": snap.get("tp1"), "TP2": snap.get("tp2"),
                    "Risk %": snap.get("risk_pct", np.nan), "R/R": snap.get("risk_reward", np.nan),
                    "Tanggal scan": snap.get("scan_date", "—"), "Catatan": item.get("note", "")
                })
            st.dataframe(pd.DataFrame(display_rows), use_container_width=True, hide_index=True)
            st.caption("INVALID dan TARGET REACHED merupakan flag berdasarkan harga penutupan EOD terakhir, bukan notifikasi intraday atau bukti transaksi terjadi.")
            with st.form(f"remove_{key}_watch_form"):
                remove_options = [x.get("symbol", "") for x in items]
                remove_symbol = st.selectbox("Pilih saham untuk dikeluarkan", remove_options, key=f"remove_{key}_symbol")
                remove_submit = st.form_submit_button("Hapus dari watchlist")
            if remove_submit:
                saved[key] = [x for x in saved[key] if x.get("symbol") != remove_symbol]
                save_watchlists(saved)
                st.success(f"{remove_symbol} dihapus dari {key.title()} Watchlist.")
                st.rerun()

elif view == "Stock Detail":
    symbols_ready = sorted(st.session_state.scan_frames)
    sym = st.selectbox("Pilih saham",symbols_ready)
    row = results[results.symbol.eq(sym)].iloc[0]
    st.subheader(f"{sym} · {row.signal}")
    cols = st.columns(5)
    for c,(lab,val) in zip(cols,[("Close",money(row.close)),("MA20",money(row.ma20)),("MA50",money(row.ma50)),("MA200",money(row.ma200)),("RSI14",f"{row.rsi14:.1f}" if pd.notna(row.rsi14) else "—")]):
        c.markdown(f'<div class="kpi"><div class="kpi-label">{lab}</div><div class="kpi-value" style="font-size:18px">{val}</div></div>',unsafe_allow_html=True)
    cols = st.columns(5)
    for c,(lab,val) in zip(cols,[("Entry",money(row.entry_point)),("Stop Loss",money(row.stop_loss)),("TP1 · provisional 2R",money(row.tp1_2r_provisional)),("TP2 · structure",money(row.tp2_structure)),("Risk",f"{row.risk_pct:.2f}%" if pd.notna(row.risk_pct) else "—")]):
        c.markdown(f'<div class="kpi"><div class="kpi-label">{lab}</div><div class="kpi-value" style="font-size:16px">{val}</div></div>',unsafe_allow_html=True)
    st.plotly_chart(make_chart(st.session_state.scan_frames[sym], sym, period), use_container_width=True)
    st.markdown("#### TradingView")
    tradingview(sym)

else:
    st.subheader("Methodology, controls & data limitations")
    st.markdown("""
**Platform**
- Satu aplikasi dengan Overview, Market Overview, Daily Trading, Weekly Swing, Top Ranking, dan Dual Watchlist.
- Daily Trading dan Weekly Swing memiliki mesin sinyal, ranking, level risiko, tabel, dan ekspor CSV yang terpisah.
- Halaman Top Ranking menampilkan Top 3 dan Top 10 untuk setiap strategi, disertai alasan pemeringkatan.
- Market Overview menampilkan IHSG proxy Yahoo Finance, breadth Top 150, distribusi tren harian, serta distribusi sinyal Daily dan Weekly secara terpisah.
- Dual Watchlist menyimpan daftar Daily dan Weekly secara lokal, terpisah, dengan status manual dan pemantauan level berbasis harga EOD terakhir.
- Ranking tidak mengubah skor atau aturan sinyal asli; skor bukan probabilitas profit.
- Data unduhan Yahoo Finance yang sama dipakai sebagai input; tidak ada pencampuran hasil strategi.

**Daily Trading**
- Screening berbasis candle harian EOD: trend MA20/MA50, RSI, MACD histogram, volume relatif, dan high hari sebelumnya.
- Entry indikatif = high hari sebelumnya + 0,10 ATR; SL = 1 ATR; TP1 = 1,5R; TP2 = 2R.
- Semua level Daily Trading masih merupakan aturan awal untuk pengujian dan memerlukan konfirmasi intraday; bukan sinyal order otomatis.

**Data engine**
- Yahoo Finance via `yfinance`, interval harian, histori 1–5 tahun.
- Batch download, cache 15 menit, dan pencatatan ticker yang gagal.
- Pilihan rentang tampilan grafik: 1 bulan, 3 bulan, 6 bulan, 1 tahun, 2 tahun, dan 5 tahun.
- Untuk menjaga MA200 tetap dapat dihitung, aplikasi tetap mengunduh minimal 2 tahun data di belakang layar; rentang pilihan mengatur tampilan grafik.
- Tidak memakai CSV EOD untuk proses scan; CSV hanya menyimpan daftar 150 ticker.

**Indikator**
- MA20, MA50, MA200, RSI14 (Wilder), MACD(12,26,9), Bollinger Bands(20,2), Volume, ATR14 (Wilder dengan seed SMA14).
- Grafik internal Plotly dan widget TradingView terpisah.

**Weekly Swing risk framework**
- Weekly bar W-FRI; minggu berjalan tidak dipakai sebelum selesai.
- Pivot 2-left / 2-right; hanya pivot yang sudah terkonfirmasi.
- Entry indikatif = completed weekly close − 0.25 × weekly ATR14.
- ATR stop = entry − 1.0 × ATR14.
- Structure stop = confirmed pivot low − 0.10 × ATR14.
- Hybrid stop = nilai stop valid yang lebih ketat.
- Eligibility: risk ≤10%, target ≤4 ATR, pivot age ≤26 minggu, gross R/R ≥2.

**Catatan TP**
- TP1 ditampilkan sebagai waypoint 2R sementara, bukan parameter TP yang telah disetujui atau tervalidasi.
- TP2 memakai confirmed structure target.
- Level adalah rencana indikatif; bukan order, fill, atau rekomendasi beli.

**Batasan**
- Yahoo Finance bukan feed resmi BEI; data dapat terlambat, berubah, dibatasi, atau gagal.
- Harga yfinance disesuaikan (`auto_adjust=True`) untuk konsistensi indikator dan level teknikal.
- Kegagalan sebagian ticker tidak menghentikan hasil ticker lain.
- Aplikasi ini belum mengirim order dan belum menulis ke PostgreSQL.
- Backtest sebelumnya menunjukkan hasil OOS yang belum memadai; jangan menganggap setup eligible sebagai bukti profitabilitas.
""")
    if st.session_state.scan_failures:
        st.warning("Ticker gagal/kurang data: " + ", ".join(st.session_state.scan_failures))
    st.caption(f"Universe file: {universe_path}")
