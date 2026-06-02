"""每日数据更新入口。

- 日度数据：来自 Tushare（见 src/daily.py）
- 分钟线数据：来自本地 tdx-api 服务（见 src/tdx_api.py）

按照「函数定义放在 src/*.py，调用逻辑全部集中在 main.py」的约定组织。
"""

import os
import sys
from pathlib import Path
from datetime import datetime

import pandas as pd
from dotenv import load_dotenv
import tushare as ts

# 让 src 下的模块可被直接 import（避免把 src 做成包、少建文件）
sys.path.insert(0, str(Path(__file__).parent / "src"))
import daily      # noqa: E402  日度数据相关函数（Tushare）
import tdx_api    # noqa: E402  分钟线相关函数（本地 tdx-api）


# ==================== 配置区（按需修改） ====================
TODAY = datetime.now().strftime("%Y%m%d")
START_DATE = TODAY              # 起始交易日 YYYYMMDD
END_DATE = TODAY               # 结束交易日 YYYYMMDD（单日更新时与 START_DATE 相同）

# 需要更新的分钟周期；分钟线很慢，按需增减。可选 "1" "5" "15" "30" "60"
MINUTE_PERIODS = ["30", "60"]
MINUTE_WORKERS = 8             # 拉取分钟线的并发线程数
MINUTE_OUT_DIR = "data/minute"  # 单票临时文件的落地根目录
# ==========================================================


def _ensure_dirs():
    """确保日度数据的输出目录存在（函数本身不建目录）。"""
    for key in ("day_file", "stock_indicator_path"):
        path = os.getenv(key)
        if path:
            Path(path).mkdir(parents=True, exist_ok=True)


def _trading_days(start_date, end_date):
    """更新交易日历并返回区间内的交易日列表（YYYYMMDD，升序）。"""
    daily.trade_calendar(start_date, end_date)
    cal = pd.read_parquet(os.getenv("calendar_path"))
    days = sorted(cal["date"].astype(str))
    return [d for d in days if start_date <= d <= end_date]


def update_daily(start_date, end_date):
    """日度数据更新：交易日历、股票列表、日线行情、每日指标。"""
    print(f"\n===== 日度数据更新 {start_date} ~ {end_date} =====")
    daily.stock_basic()  # 基础表：每次跑刷新一次即可（分钟线代码映射也依赖它）
    days = _trading_days(start_date, end_date)
    if not days:
        print("区间内没有交易日，跳过日度更新。")
        return
    for d in days:
        print(f"-- {d} 日线行情 / 每日指标")
        daily.daily_data(d)
        daily.stock_indicator(d)


def update_minute(trade_date, periods, workers, out_dir):
    """分钟线更新：稳健拉取 -> 合并到 renew/<date> -> 清理单票临时文件。"""
    print(f"\n===== 分钟线更新 {trade_date} =====")
    start = f"{trade_date[:4]}-{trade_date[4:6]}-{trade_date[6:]}"  # YYYY-MM-DD
    for period in periods:
        print(f"-- 周期 {period}")
        status = tdx_api.pull_minute_robust(
            period=period, start_date=start, out_dir=out_dir, workers=workers,
        )
        if status["done"] == 0:
            print(f"周期 {period} 无成功数据，跳过合并与清理。")
            continue
        tdx_api.minute_data(period=period, trade_date=trade_date)   # 合并落地
        tdx_api.cleanup_minute_tmp(period=period, out_dir=out_dir)  # 清理临时文件


def main():
    load_dotenv()
    ts.set_token(os.getenv("TUSHARE_TOKEN"))
    _ensure_dirs()

    update_daily(START_DATE, END_DATE)
    update_minute(END_DATE, MINUTE_PERIODS, MINUTE_WORKERS, MINUTE_OUT_DIR)

    print("\n全部更新完成。")


if __name__ == "__main__":
    main()
