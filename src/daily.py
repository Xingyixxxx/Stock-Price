import tushare as ts
import pandas as pd
import numpy as np
import os
 

# 基础函数
def write_parquet(df, path):
    df.to_parquet(path, index=False)
    print(f"数据已保存到 {path}")
 
def merge_daily_data(df1, df2):
    df = pd.merge(
        df1,
        df2,
        on=["ts_code", "trade_date"],
        how="left"
    )
    df = df.rename(columns={"ts_code": "code", "trade_date": "date"})
    df["pct_chg"] /= 100
    df["vol"] *= 100
    df["amount"] *= 1000
    df["vwap"] = df["amount"] / df["vol"]
    return df

def merge_trade_day(df):
    df = df[df["exchange"] == "SSE"]
    df = df[df["is_open"] == 1]
    df = df[["cal_date"]].rename(columns={"cal_date": "date"})
    return df

def merge_stock_basic(df):
    df = df.rename(columns={"ts_code": "code"})
    return df

def merge_stock_indicator(df):
    df = df.rename(columns={"ts_code": "code", "trade_date": "date"})
    df = (df.sort_values("code").reset_index(drop=True))
    df["turnover_rate"] /= 100
    df["turnover_rate_f"] /= 100
    df["total_share"] *= 10000
    df["float_share"] *= 10000
    df["free_share"] *= 10000
    df["total_mv"] *= 10000
    df["circ_mv"] *= 10000
    df["log_mv"] = df["total_mv"].apply(lambda x: np.log(x) if x > 0 else np.nan)
    df["log_cmv"] = df["circ_mv"].apply(lambda x: np.log(x) if x > 0 else np.nan)
    return df

# 更新表函数
def daily_data(trade_date):
    pro = ts.pro_api()
    df_day = pro.daily(trade_date=trade_date)
    df_adj = pro.adj_factor(ts_code='', trade_date=trade_date)
    df_dailay = merge_daily_data(df_day, df_adj)
    write_parquet(df_dailay, f"{os.getenv('day_file')}/{trade_date}.parquet")

def trade_calendar(start_date, end_date):
    pro = ts.pro_api()
    df = pro.trade_cal(start_date=start_date, end_date=end_date)
    df = merge_trade_day(df)
    write_parquet(df, f"{os.getenv('calendar_path')}")
    
def stock_basic():
    pro = ts.pro_api()
    df = pro.stock_basic(fields='ts_code,symbol,name,area,industry,fullname,enname,cnspell,market,exchange,curr_type,list_status,list_date,delist_date,is_hs,act_name,act_ent_type')
    stock_basic = merge_stock_basic(df)
    write_parquet(stock_basic, f"{os.getenv('stock_basic_path')}")

def stock_indicator(trade_date):
    pro = ts.pro_api()
    df = pro.daily_basic(trade_date=trade_date)
    stock_indicator = merge_stock_indicator(df)
    write_parquet(stock_indicator, f"{os.getenv('stock_indicator_path')}/{trade_date}.parquet")
