# Stock-Price — A股行情数据每日更新工具

基于 [Tushare Pro](https://tushare.pro) + [oficcejo/tdx-api](https://github.com/oficcejo/tdx-api.git) 进行开发。 服务的 A 股数据每日自动更新工具。日线数据来自 Tushare，分钟线数据来自本地通达信 API，全部以 Parquet 格式存储。

该项目几乎重新构建，如果需要原本项目版本请前往 [main v1.0 分支]。

购买 Tushare 2000积分会员的性价比较高，但是分钟线的用户等级较高，对于穷学生还是过于奢侈了。因此借鉴其他大佬的分钟数据接口，构建了稳定的分钟数据获取功能。

该项目适用于已有大量历史数据，准备每天增量更新的用户，或者需要补齐历史数据的用户。该项目可以运行在单独的服务器中，然后数据库服务器按需读取 Parquet 文件，或者直接在本地使用。

---
## 注意
- **数据来源**：日线数据来自 Tushare Pro，分钟线数据来自本地 tdx-api 服务（通达信数据接口）。请确保你有合法的 Tushare Pro 账号和本地 tdx-api 的 docker 环境。
- **数据结构**：Tushare 的分钟数据结构与 tdx-api 不完全一致，tdx-api 的数据没有单独盘前数据，且分时数据与tushare也有一些差别，所以请按需合并。
- **数据质量**：虽然做了稳健的拉取和自动重试机制，但仍建议定期检查数据完整性，尤其是分钟线数据。建议保存一段时间的历史数据以防止意外丢失。
- **数据限制**：分钟数据的可请求日期范围较小，请尽量每天增量更新，避免一次性请求过多历史数据导致接口限制或数据缺失。

---

## 功能特性

- **日度数据**：交易日历、股票基础信息、全市场日线行情、每日指标（换手率、市值等）
- **分钟线数据**：1 / 5 / 15 / 30 / 60 分钟 K 线，支持多周期并行更新
- **稳健拉取**：分钟线拉取支持断点续传 + 自动重试失败代码，零星网络抖动不影响最终完整性
- **自动清理**：合并完成后自动删除单票临时文件，只保留每日合并后的按周期文件
- **高效存储**：Parquet 格式，Pandas 可直接读取，压缩率高

---

## 项目结构

```
Stock-Price/
├── src/
│   ├── daily.py        # 日度数据函数（Tushare）
│   └── tdx_api.py      # 分钟线数据函数（本地 tdx-api）
├── data/
│   ├── day/
│   │   ├── 1d_price/           # 日线行情（按交易日，每日一个 parquet）
│   │   ├── 1d_feature/
│   │   │   └── stock_indicator/ # 每日指标（换手率、市值等）
│   │   ├── calendar.parquet    # 交易日历
│   │   └── stock_basic.parquet # 股票基础信息
│   └── minute/
│       ├── <周期>/             # 单票临时文件（处理后自动清理）
│       └── renew/
│           └── <日期>/         # 合并后的分钟线（按日期 + 周期归档）
│               ├── minute1.parquet
│               ├── minute5.parquet
│               └── ...
├── main.py             # 入口文件（所有调用逻辑）
├── .env.example        # 环境变量模板
└── pyproject.toml      # 项目依赖（uv 管理）
```

> `src/*.py` 只放函数定义，所有调用逻辑集中在 `main.py`。

---

## 快速开始

### 1. 环境要求

- Python >= 3.14
- [uv](https://docs.astral.sh/uv/) 包管理器
- **分钟线**额外需要：本地运行 tdx-api docker 服务（默认监听 `localhost:8080`）

安装 uv：

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. 安装依赖

```bash
git clone https://github.com/Xingyixxxx/Stock-Price.git
cd Stock-Price
uv sync
```

### 3. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，填入你的 Tushare Token：

```env
TUSHARE_TOKEN="你的 Token"

day_file = "data/day/1d_price"
calendar_path = "data/day/calendar.parquet"
stock_basic_path = "data/day/stock_basic.parquet"
stock_indicator_path = "data/day/1d_feature/stock_indicator"
minute_file = "data/minute/renew/"
```

> Token 获取：前往 [tushare.pro](https://tushare.pro/register) 注册后在个人中心复制。

---

## 使用方法

### 日常更新（每日执行）

```bash
uv run python main.py
```

默认更新**当天**的数据。脚本会依次完成：
1. 刷新股票基础信息
2. 更新交易日历
3. 拉取当日日线行情 + 每日指标
4. 拉取分钟线（按配置的周期），合并后清理临时文件

### 补历史数据 / 指定日期

在 `main.py` 顶部修改配置区：

```python
START_DATE = "20250101"   # 起始交易日 YYYYMMDD
END_DATE   = "20250131"   # 结束交易日（单日更新时与 START_DATE 相同）

MINUTE_PERIODS = ["1", "5"]   # 需要更新的分钟周期
MINUTE_WORKERS = 4             # 并发线程数
```
![alt text](<photo/runshow.png>)
---

## 配置说明

| 环境变量 | 必填 | 说明 |
|---|---|---|
| `TUSHARE_TOKEN` | 是 | Tushare Pro API Token |
| `day_file` | 是 | 日线行情输出目录 |
| `calendar_path` | 是 | 交易日历文件路径 |
| `stock_basic_path` | 是 | 股票基础信息文件路径 |
| `stock_indicator_path` | 是 | 每日指标输出目录 |
| `minute_file` | 是 | 分钟线合并输出根目录 |

---

## 依赖项

| 包 | 用途 |
|---|---|
| `tushare` | A 股日线数据接口 |
| `pandas` | 数据处理 |
| `pyarrow` | Parquet 读写引擎 |
| `python-dotenv` | 加载 `.env` 配置 |
| `requests` | 调用本地 tdx-api |
| `tqdm` | 进度条 |

---
## 其他事项

- **分钟线依赖本地服务**：`update_minute` 需要 tdx-api docker 服务在 `localhost:8080` 运行，否则自动跳过。
- **首次运行**：`stock_basic.parquet` 是分钟线代码映射的依赖，会在每次运行时自动刷新，无需手动初始化。
- **磁盘占用**：全市场日线数据约 2~5 GB；分钟线（尤其 1 分钟）数据量显著更大，请预留足够空间。
- **Tushare 限频**：免费账户有调用频率上限，日度更新单次消耗接口次数极少，正常使用不会触达限制。

---

## License

MIT License
