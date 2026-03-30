import os
import pandas as pd
from src.config import pro, DAILY_DIR

def update_daily_data(trade_date):
    """
    增量更新：获取单日的全市场股票数据，并追加写入到各自的 Parquet 文件中。
    在 Tushare 中，这是一次完美的按 trade_date 读取，只耗费 1 次接口调用。
    """
    print(f"正在拉取 {trade_date} 的全市场数据，请稍候...")
    
    try:
        df_daily = pro.daily(trade_date=trade_date)
    except Exception as e:
        print(f"拉取 {trade_date} 数据失败: {e}")
        return

    if df_daily.empty:
        print(f"{trade_date} 没有获取到任何数据（可能非交易日，或数据尚未落库更新）。")
        return

    # 转换日期格式作为索引
    df_daily['trade_date'] = pd.to_datetime(df_daily['trade_date'])
    df_daily.set_index('trade_date', inplace=True)

    print(f"成功获取 {len(df_daily)} 条记录。正在将数据追加到各个本地 Parquet 文件中...")
    updated_count = 0
    new_files_count = 0

    # 按 ts_code 拆分这 5000+ 行记录
    grouped = df_daily.groupby('ts_code')
    
    for ts_code, group in grouped:
        filepath = os.path.join(DAILY_DIR, f"{ts_code}.parquet")
        
        try:
            if os.path.exists(filepath):
                # 存在历史文件，进行读取与追加
                df_existing = pd.read_parquet(filepath)
                
                # 去重逻辑：如果该日期已经存在，则跳过
                if not group.index.intersection(df_existing.index).empty:
                    continue
                    
                df_combined = pd.concat([df_existing, group])
                # 以防万一，按照时间排序
                df_combined.sort_index(inplace=True)
                # 写回覆盖
                df_combined.to_parquet(filepath, engine='pyarrow')
                updated_count += 1
            else:
                # 文件不存在（比如刚上市的新股，历史没拉取到过），直接建立新文件
                group.sort_index().to_parquet(filepath, engine='pyarrow')
                new_files_count += 1
        except Exception as e:
            print(f"处理 {ts_code} 时出错: {e}")
            
    print(f"增量更新完成！成功追加更新了 {updated_count} 只股票，并发现了 {new_files_count} 只新股票。")
