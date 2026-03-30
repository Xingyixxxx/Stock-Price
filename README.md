# 📈 Stock-Price — A股行情数据自动化工具

基于 [Tushare Pro](https://tushare.pro) 的 A 股全市场日线行情数据抓取与增量更新工具，数据以高性能 Parquet 格式存储，可供 Pandas 直接读取并自由重采样分析。

---

## ✨ 功能特性

- **全量初始化**：一键抓取 2000 年至今所有 A 股日线行情（5000+ 只股票）
- **增量日更新**：只拉取指定交易日数据，仅消耗 1 次 API 调用
- **断点续传**：初始化失败时自动识别缺失股票，无限轮次重试直到全部下载完毕
- **高效存储**：每只股票独立一个 Parquet 文件，读取快、压缩率高
- **代理支持**：可配置第三方 Tushare 代理节点，适合境外部署或加速访问

---

## 🗂 项目结构

```
Stock-Price/
├── src/
│   ├── config.py       # 配置加载（Token、路径、代理）
│   ├── fetcher.py      # 全量历史数据抓取逻辑
│   ├── updater.py      # 增量日更新逻辑
│   └── main.py         # CLI 入口（init / update 子命令）
├── data/               # 本地数据目录（自动创建，已 gitignore）
│   └── daily/          # 每只股票一个 .parquet 文件
├── .env.example        # 环境变量模板（复制为 .env 后填写）
├── pyproject.toml      # 项目依赖（uv 管理）
└── main.py             # 顶层入口（可直接运行）
```

---

## 🚀 快速开始

### 1. 环境要求

- Python >= 3.14
- [uv](https://docs.astral.sh/uv/) 包管理器

安装 uv（如果尚未安装）：

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. 克隆并安装依赖

```bash
git clone https://github.com/Xingyixxxx/Stock-Price.git
cd Stock-Price

# 自动创建虚拟环境并安装全部依赖
uv sync
```

### 3. 配置 API Token

复制环境变量模板并填写你的 Tushare Token：

```bash
cp .env.example .env
```

然后编辑 `.env`：

```env
TUSHARE_TOKEN="你的 Tushare Token"

# 可选：第三方代理地址
TUSHARE_PROXY_URL=""
```

> **如何获取 Token？** 前往 [tushare.pro](https://tushare.pro/register) 注册账号，在个人中心复制 API Token。

---

## 📖 使用方法

所有命令通过 `uv run python -m src.main` 执行。

### 初始化历史数据（首次使用）

```bash
uv run python -m src.main init
```

> 该命令会下载所有活跃 A 股自 2000 年以来的日线数据，耗时较长（视网络情况可能需要数小时）。程序会自动检测已下载的文件并跳过，支持中断后继续执行。

### 增量更新（每日例行）

```bash
# 更新今天的数据
uv run python -m src.main update

# 更新指定日期的数据
uv run python -m src.main update --date 20250328
```

---

## 📊 读取数据

数据保存在 `data/daily/` 目录，每只股票一个 Parquet 文件，文件名为 `{ts_code}.parquet`（例如 `000001.SZ.parquet`）。

```python
import pandas as pd

# 读取平安银行日线数据
df = pd.read_parquet("data/daily/000001.SZ.parquet")
print(df.tail())

# 重采样为周线
weekly = df['close'].resample('W').last()
```

---

## ⚙️ 配置说明

| 环境变量 | 必填 | 说明 |
|---|---|---|
| `TUSHARE_TOKEN` | ✅ 是 | Tushare Pro API Token |
| `TUSHARE_PROXY_URL` | ❌ 否 | 第三方代理服务器地址（如 `http://your-proxy:port`） |

---

## 📦 依赖项

| 包 | 用途 |
|---|---|
| `tushare` | A 股数据接口 |
| `pandas` | 数据处理与重采样 |
| `pyarrow` | Parquet 格式读写引擎 |
| `python-dotenv` | 加载 `.env` 配置 |
| `tqdm` | 下载进度条显示 |

---

## 📝 注意事项

- **Tushare 接口限频**：免费账户有调用频率限制，脚本内已设置合理延迟，请勿随意缩小 `time.sleep` 的值。
- **数据存储**：全市场 5000+ 只股票的历史 Parquet 数据约占用 **2~5 GB** 磁盘空间。
- **非交易日**：`update` 命令在节假日或非交易日执行时会收到空数据提示，属正常现象。

---

## 📄 License

MIT License
