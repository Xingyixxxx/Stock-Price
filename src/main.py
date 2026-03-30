import argparse
import sys
import os
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.fetcher import init_historical_data
from src.updater import update_daily_data

def main():
    parser = argparse.ArgumentParser(description="A股行情数据获取工具")
    parser.add_argument('action', choices=['init', 'update'], help="选择你要执行的操作: init (初始化全部历史记录) 或 update (每日增量更新)")
    parser.add_argument('--date', type=str, help="增量更新的指定日期（格式：YYYYMMDD）。若不填，则默认使用今天的日期。")
    
    args = parser.parse_args()
    
    if args.action == 'init':
        print("开始初始化全市场日线行情数据（2000年至今），启用自动重传保镖机制...")
        max_retries = 999
        for attempt in range(1, max_retries + 1):
            # init_historical_data 现已能够返回尚未下载成功的股票数量
            missing_count = init_historical_data(start_date='20000101')
            if missing_count == 0:
                print("\n✅ 所有 5000+ 支股票数据均已100%下载完毕（无一遗漏）！")
                break
            else:
                print(f"\n⚠️ 第 {attempt} 轮扫描结束。由于网络或接口限制，仍有 {missing_count} 支股票下载失败。")
                print("程序将在 3 秒后自动开启下一轮死循环重试，直到所有历史文件集齐为止...")
                time.sleep(3)
        
    elif args.action == 'update':
        # 如果未提供日期，则使用当前日期
        target_date = args.date if args.date else datetime.now().strftime("%Y%m%d")
        print(f"开始检测并增量更新 {target_date} 的全市场日线数据...")
        update_daily_data(trade_date=target_date)

if __name__ == "__main__":
    main()
