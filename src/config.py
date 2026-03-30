import os
import tushare as ts
from dotenv import load_dotenv

# 加载 .env 文件中的环境变量
load_dotenv()

TUSHARE_TOKEN = os.getenv("TUSHARE_TOKEN")
if not TUSHARE_TOKEN or TUSHARE_TOKEN == "请在此处填入你的_API_KEY":
    raise ValueError("未配置 Tushare API 密钥！请在项目根目录的 .env 文件中填写 TUSHARE_TOKEN。")

# 初始化 Tushare API
ts.set_token(TUSHARE_TOKEN)
pro = ts.pro_api()

# ======= 新增：支持第三方代理服务器 =======
# 如果 .env 中配置了 TUSHARE_PROXY_URL，则覆盖默认的直连地址
TUSHARE_PROXY_URL = os.getenv("TUSHARE_PROXY_URL")
if TUSHARE_PROXY_URL:
    pro._DataApi__http_url = TUSHARE_PROXY_URL
    print(f"✅ 已启用 Tushare 代理服务器: {TUSHARE_PROXY_URL}")
# ==========================================

# 配置文件目录树
BASE_DIR = os.path.dirname(os.path.dirname(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DAILY_DIR = os.path.join(DATA_DIR, "daily")

# 确保数据目录存在
os.makedirs(DAILY_DIR, exist_ok=True)
