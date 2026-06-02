import os
import json
import shutil
import pandas as pd
import requests
from tqdm.auto import tqdm
from datetime import datetime
from pathlib import Path
from threading import Lock
from concurrent.futures import ThreadPoolExecutor, as_completed

# 本地部署的 tdx-api 地址
BASE_URL = "http://localhost:8080"

# 分钟周期别名 -> /api/kline 接口实际 type 值（务必用 minuteN 命名，详见顶部说明）
PERIOD_TYPES = {
    "1": "minute1", 
    "5": "minute5", 
    "15": "minute15", 
    "30": "minute30",
    "60": "hour",
    "minute1": "minute1", 
    "minute5": "minute5", 
    "minute15": "minute15", 
    "minute30": "minute30",
    "minute60": "hour",
    "hour": "hour",
}

"""
API 接口获取，需要本地开启tdx-api docker 服务
"""

def _api_get(path, **params):
    """调用 tdx-api 并校验统一返回结构 {code, message, data}，code 非 0 视为错误。"""
    r = requests.get(f"{BASE_URL}{path}", params=params, timeout=30)
    r.raise_for_status()
    js = r.json()
    if js.get("code") != 0:
        raise RuntimeError(js.get("message", "API error"))
    return js["data"]


def get_codes(exchange="all"):
    """获取全部 A 股代码（exchange 可选 sh / sz / bj / all）。"""
    return [c["code"] for c in _api_get("/api/codes", exchange=exchange)["codes"]]


def fetch_kline(code, period="1", start_date=None):
    """拉取单只股票的分钟K线，返回换算好单位的 DataFrame。

    /api/kline 单次即返回该周期全部可用历史，无需翻页；start_date 仅用于客户端裁剪。
    """
    ktype = PERIOD_TYPES[str(period)]
    rows = _api_get("/api/kline", code=code, type=ktype)["List"]
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    for col in ["Open", "High", "Low", "Close", "Last"]:
        df[col] = df[col] / 1000.0        # 价格：分 -> 元
    df["Amount"] = df["Amount"] / 1000.0  # 成交额：分 -> 元（成交量 Volume 单位为手）
    df["Time"] = pd.to_datetime(df["Time"])
    df = df.rename(columns={
        "Time": "datetime", "Open": "open", "High": "high", "Low": "low",
        "Close": "close", "Last": "preclose", "Volume": "volume", "Amount": "amount",
    })
    df.insert(0, "code", code)
    df = df[["code", "datetime", "open", "high", "low", "close", "preclose", "volume", "amount"]]
    if start_date:  # 只保留起始日期(含)之后的数据
        df = df[df["datetime"].dt.tz_localize(None) >= pd.Timestamp(start_date)]
    return df.reset_index(drop=True)

def _manifest_path(out_dir, period):
    return Path(out_dir) / PERIOD_TYPES[str(period)] / "_manifest.json"

def _load_manifest(p):
    return json.loads(p.read_text()) if p.exists() else {}

def _save_manifest(p, m):
    p.write_text(json.dumps(m, ensure_ascii=False))


def pull_minute_kline(codes=None, period="1", start_date=None, out_dir="data/minute",
                      workers=4, retry_failed=True, flush_every=50):
    """批量拉取分钟K线，按「一只股票一个 parquet」落地，支持断点续传。

    codes        : 股票代码列表；None=全部 A 股
    period       : 分钟周期，可填 "1" / "5" / "15" / "30" / "60"
    start_date   : 起始日期 YYYY-MM-DD，仅保留该日(含)之后的数据；None=全部历史
    out_dir      : 输出根目录，文件落到 out_dir/<type>/<code>.parquet
    workers      : 并发线程数（I/O 密集，适当并发即可）
    retry_failed : True 重试上次失败的代码；False 只补未处理的
    flush_every  : 每完成多少只刷新一次进度清单（中断后可续传）

    逐只处理、即时写盘，内存只占单只股票数据，可安全跑全市场。返回该周期的状态汇总。
    """
    save_dir = Path(out_dir) / PERIOD_TYPES[str(period)]
    save_dir.mkdir(parents=True, exist_ok=True)
    mpath = save_dir / "_manifest.json"
    manifest = _load_manifest(mpath)
    lock = Lock()

    if codes is None:
        codes = get_codes()

    # 断点续传：已成功的跳过；失败的按 retry_failed 决定是否重试
    def _skip(c):
        st = manifest.get(c, {}).get("status")
        return st == "done" or (st == "failed" and not retry_failed)
    todo = [c for c in codes if not _skip(c)]
    print(f"待处理 {len(todo)}/{len(codes)} 只（已完成 {len(codes) - len(todo)}）")

    def work(code):
        try:
            df = fetch_kline(code, period, start_date)
            df.to_parquet(save_dir / f"{code}.parquet", index=False)
            return code, "done", len(df), None
        except Exception as e:
            return code, "failed", 0, str(e)

    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(work, c): c for c in todo}
        for fut in tqdm(as_completed(futs), total=len(futs), desc=PERIOD_TYPES[str(period)]):
            code, status, rows, err = fut.result()
            with lock:
                manifest[code] = {"status": status, "rows": rows, "error": err,
                                  "updated": datetime.now().isoformat(timespec="seconds")}
                done += 1
                if done % flush_every == 0:
                    _save_manifest(mpath, manifest)
    _save_manifest(mpath, manifest)
    return pull_status(out_dir, period)

def pull_status(out_dir="data/minute", period="1"):
    """查询拉取进度：完成 / 失败数量、累计行数，并给出失败示例。随时可调用（读磁盘清单）。"""
    m = _load_manifest(_manifest_path(out_dir, period))
    done = [c for c, v in m.items() if v["status"] == "done"]
    failed = {c: v["error"] for c, v in m.items() if v["status"] == "failed"}
    rows = sum(v.get("rows", 0) for v in m.values() if v["status"] == "done")
    print(f"[{PERIOD_TYPES[str(period)]}] 完成 {len(done)}，失败 {len(failed)}，累计 {rows} 行")
    if failed:
        print("失败示例:", list(failed.items())[:5])
    return {"done": len(done), "failed": failed, "rows": rows}


def retry_failed_codes(out_dir="data/minute", period="1", start_date=None, **kw):
    """只重试进度清单里失败的代码。"""
    m = _load_manifest(_manifest_path(out_dir, period))
    failed = [c for c, v in m.items() if v["status"] == "failed"]
    if not failed:
        print("没有失败的代码")
        return None
    return pull_minute_kline(failed, period, start_date, out_dir, retry_failed=True, **kw)


def pull_minute_robust(codes=None, period="1", start_date=None, out_dir="data/minute",
                       max_rounds=3, **kw):
    """稳健拉取：先全量拉取，再自动重试失败代码，直到无失败或达到 max_rounds 轮。

    解决「分钟线拉取很慢、单次容易有零星失败」的问题：底层逐只断点续传，
    本函数在其上循环重试失败项，返回最终状态汇总（合并仍由 minute_data 负责）。
    """
    status = pull_minute_kline(codes, period, start_date, out_dir, **kw)
    for r in range(1, max_rounds + 1):
        if not status["failed"]:
            break
        print(f"第 {r}/{max_rounds} 次重试失败代码（剩余 {len(status['failed'])} 只）...")
        retried = retry_failed_codes(out_dir, period, start_date, **kw)
        if retried is None:
            break
        status = retried
    if status["failed"]:
        print(f"仍有 {len(status['failed'])} 只拉取失败，请检查 tdx-api 服务后重跑。")
    return status


def load_kline(out_dir="data/minute", period="1", codes=None):
    """读回已落地的 parquet 并合并为一个 DataFrame（codes=None 读全部）。"""
    save_dir = Path(out_dir) / PERIOD_TYPES[str(period)]
    files = ([save_dir / f"{c}.parquet" for c in codes] if codes
             else sorted(save_dir.glob("*.parquet")))
    parts = [pd.read_parquet(f) for f in files if Path(f).exists()]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()

"""
获取数据以及数据处理
"""
def write_parquet(df, path):
    df.to_parquet(path, index=False)
    print(f"数据已保存到 {path}")
    
def read_parquet(path, columns=None):
    df = pd.read_parquet(path, columns=columns)
    return df

def map_code_by_sample(
    df: pd.DataFrame,
    keep_unmatched: bool = True,
) -> pd.DataFrame:

    sample_df = read_parquet("data/day/stock_basic.parquet", columns=["symbol", "code"])
    
    result = df.copy()
    # 统一原始 code 格式，避免 1 / 000001 / '000001' 匹配不上
    result["code"] = result["code"].astype(str).str.zfill(6)
    mapping_raw = sample_df["symbol"].astype(str).str.zfill(6)
    mapping_target = sample_df["code"].astype(str)
    code_map = dict(zip(mapping_raw, mapping_target))
    mapped_code = result["code"].map(code_map)

    if keep_unmatched:
        result["code"] = mapped_code.fillna(result["code"])
    else:
        result["code"] = mapped_code
    return result

def merge_trade_minute(out_dir="data/minute", period="1", codes=None):
    df = load_kline("data/minute", period=period)
    
    df = df.rename(columns={
        "datetime": "trade_time",
        "volume": "vol",
        "preclose": "pre_close",
    })
    
    df["trade_time"] = df["trade_time"].dt.tz_localize(None)
    df["trade_time"] = df["trade_time"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df["date"] = pd.to_datetime(df["trade_time"]).dt.strftime("%Y%m%d")
    df["change"] = df["close"] - df["pre_close"]
    df["pct_chg"] = df["change"] / df["pre_close"] * 100
    df["vol"] *= 100
    
    float32_cols = [
        "close",
        "open",
        "high",
        "low",
        "vol",
        "amount",
        "pre_close",
        "change",
        "pct_chg",
    ]
    df[float32_cols] = df[float32_cols].astype("float32")
    
    target_cols = [
        "code",
        "trade_time",
        "close",
        "open",
        "high",
        "low",
        "vol",
        "amount",
        "date",
        "pre_close",
        "change",
        "pct_chg",
    ]
    df = df[target_cols]
    
    df = map_code_by_sample(df)
    return df

def minute_data(period, trade_date, codes=None):
    """合并某周期全部单票分钟线，落地到 minute_file/<trade_date>/<type>.parquet。"""
    df = merge_trade_minute(period=period, codes=codes)
    out_dir = Path(os.getenv("minute_file")) / str(trade_date)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_parquet(df, out_dir / f"{PERIOD_TYPES[str(period)]}.parquet")


def cleanup_minute_tmp(period, out_dir="data/minute"):
    """删除某周期下每只股票的临时 parquet 与进度清单，只保留 renew 下的合并文件。"""
    save_dir = Path(out_dir) / PERIOD_TYPES[str(period)]
    if not save_dir.exists():
        return
    n = len(list(save_dir.glob("*.parquet")))
    shutil.rmtree(save_dir)
    print(f"已清理临时文件：{save_dir}（{n} 个单票文件）")