# config_local.example.py
# 本地持久化配置模板：请复制本文件为 config_local.py 后再填入真实配置
# config_local.py 已加入 .gitignore，不会被提交或推送到 GitHub
# 配置优先级：系统环境变量（GitHub Actions / Docker） > config_local.py > config.py 默认值

# 阅读次数（每次 30 秒），默认 40 次（20 分钟）
READ_NUM = 40

# 推送方式（可选）：留空则自动并行推送所有已配置凭证的渠道；
# 也可显式指定单个或多个（逗号分隔，如 "pushplus,serverchan"）
PUSH_METHOD = ""

# 以下各渠道配置哪个就并行推送哪个，留空则不推送：
# ServerChan 推送配置（SCT 开头走 Turbo，sctp 开头自动走 Server酱³）
SERVERCHAN_SPT = ""

# PushPlus 推送配置
PUSHPLUS_TOKEN = ""

# WxPusher 推送配置
WXPUSHER_SPT = ""

# Telegram 推送配置
TELEGRAM_BOT_TOKEN = ""
TELEGRAM_CHAT_ID = ""

# 微信读书 read 接口的 cURL (bash) 命令
# 在浏览器 F12 -> Network 找到 read 请求 -> 右键 Copy as cURL (bash) 后直接原样粘贴到下方三引号内即可
WXREAD_CURL_BASH = r"""
"""

# 若不填写 WXREAD_CURL_BASH，也可以取消下方注释并直接填写 headers 与 cookies 字典以覆盖默认值
# headers = {}
# cookies = {}
