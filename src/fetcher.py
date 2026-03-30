import os
import time
import pandas as pd
from tqdm import tqdm
from src.config import pro, DAILY_DIR

def get_active_stocks():
    """获取所有目前上市的活跃 A 股公司股票代码"""
    df = pro.stock_basic(list_status='L')
    return df['ts_code'].tolist()

def init_historical_data(start_date='20000101', end_date=None):
    """
    初始化历史日线数据：获取自 start_date 至今的所有日线数据
    """
    stocks = get_active_stocks()
    print(f"总计获取到 {len(stocks)} 只活跃股票，正在与本地数据比对...")
    
    # 提前挑出还没有访问过（即本地没有对应 parquet 文件）的公司
    missing_stocks = []
    for ts_code in stocks:
        filepath = os.path.join(DAILY_DIR, f"{ts_code}.parquet")
        if not os.path.exists(filepath):
            missing_stocks.append(ts_code)
            
    if not missing_stocks:
        print("所有活跃股票的历史数据均已下载完毕！")
        return 0
        
    print(f"发现 {len(missing_stocks)} 只股票尚未获取。现在开始针对这些公司进行访问...")

    # 使用 tqdm 显示下载进度条
    for ts_code in tqdm(missing_stocks, desc="Downloading Historical Data"):
        filepath = os.path.join(DAILY_DIR, f"{ts_code}.parquet")
            
        try:
            # 获取历史数据
            df = pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
            
            if not df.empty:
                # 转换日期格式并设置为索引，这对于后续使用 pandas.resample 非常重要
                df['trade_date'] = pd.to_datetime(df['trade_date'])
                df.set_index('trade_date', inplace=True)
                df.sort_index(inplace=True)
                
                # 保存为高度压缩的 Parquet 文件
                df.to_parquet(filepath, engine='pyarrow')
            
            # Tushare 接口有限流策略（例如每分钟50次）
            # 60秒 / 50次 = 1.2秒/次。我们设置为 1.3 秒以确保绝对安全。
            # 如果你的代理解除了频率限制，你可以将这里改回 0.1 甚至更低。
            time.sleep(0.5) 
            
        except Exception as e:
            print(f"\n获取 {ts_code} 数据时发生错误: {e}")

    # 循环结束后，再次核对还剩下多少未下载的
    still_missing = 0
    for ts_code in stocks:
        if not os.path.exists(os.path.join(DAILY_DIR, f"{ts_code}.parquet")):
            still_missing += 1
    return still_missing
