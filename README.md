# 更新第三版，提高读书稳定程度，最大限量保持cookie有效时间，欢迎fork！

## 项目介绍 📚

这个脚本主要是为了在微信读书的阅读**挑战赛中刷时长**和**保持天数**。由于本人偶尔看书时未能及时签到，导致入场费打了水漂。网上找了一些，发现高赞的自动阅读需要挂阅读器模拟或者用ADB模拟，实现一点也不优雅。因此，我决定编写一个自动化脚本。通过对官网接口的抓包和JS逆向分析实现。

该脚本具备以下功能：

- **阅读时长调节**：默认计入排行榜和挑战赛，时长可调节，默认为60分钟。
- **定时运行推送**：可部署在GitHub Action/服务器上，支持每天定时运行并推送结果到微信。
- **Cookie自动更新**：脚本能自动获取并更新Cookie，一次部署后面无需其它操作。
- **轻量化设计**：本脚本实现了轻量化的编写，部署服务器/GIthub action后到点运行，无需额外硬件。

***
## 操作步骤 🛠️

### 抓包准备

脚本逻辑还是比较简单的，`main.py`与`push.py`代码不需要改动。在微信阅读官网 [微信读书](https://weread.qq.com/) 搜索【三体】点开阅读点击下一页进行抓包，抓到`read`接口 `https://weread.qq.com/web/book/read`，如果返回格式正常（如：

```json
{
  "succ": 1,
  "synckey": 564589834
}
```
右键复制为Bash格式。

### 方法一： GitHub Action部署运行（GitHub运行）


- Fork这个仓库后，先打开 fork 的 **Actions** 页面，启用 `wxread` workflow；公开仓库 fork 后，定时 workflow 默认不会自动启用。
- 在仓库 **Settings** -> 左侧列表中的 **Secrets and variables** -> **Actions**，然后在右侧的 **Repository secrets** 中添加如下值：
  - `WXREAD_CURL_BASH`：上面抓read接口后转换为curl_bash的数据。
  - `PUSHPLUS_TOKEN`、`WXPUSHER_SPT`、`TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID`、`SERVERCHAN_SPT`：**按需填写，配置哪个就并行推送哪个，留空就不推送**。
  - `PUSH_METHOD`：**可选**，留空即自动并行推送所有已配置凭证的渠道；若需只启用其中某几个，也可填写单个或逗号分隔列表（如 `pushplus,serverchan`）。
  
- 在 **Variables** 部分，最下方添加变量：
  - `READ_NUM`：设定每次阅读的目标次数。


- 基本释义：

| key                        | Value                               | 说明                                                         | 属性      |
| ------------------------- | ---------------------------------- | ------------------------------------------------------------ | --------- |
| `WXREAD_CURL_BASH`         | `read` 接口 `curl_bash`数据 | **必填**，必须提供有效指令                                   | secrets   |
| `READ_NUM`                 | 阅读次数（每次 30 秒）              | **可选**，阅读时长，默认 20 分钟                           | variables |
| `PUSH_METHOD`              | 留空，或 `pushplus`/`wxpusher`/`telegram`/`serverchan`（支持逗号分隔） | **可选**，留空自动并行推送所有已配置凭证的渠道；填写则仅推送指定渠道 | secrets |
| `PUSHPLUS_TOKEN`           | PushPlus 的 token                   | **可选**，填写即启用 PushPlus 推送，留空不推送，[获取地址](https://www.pushplus.plus/uc.html) | secrets |
| `WXPUSHER_SPT`             | WxPusher 的token                    | **可选**，填写即启用 WxPusher 推送，留空不推送，[获取地址](https://wxpusher.zjiecode.com/docs/#/?id=获取spt) | secrets |
| `TELEGRAM_BOT_TOKEN`  <br>`TELEGRAM_CHAT_ID`   <br>`http_proxy`/`https_proxy`（可选）| 群组id以及机器人token                 | **可选**，同时填写即启用 Telegram 推送，留空不推送，[配置文档](https://www.nodeseek.com/post-22475-1) | secrets |
| `SERVERCHAN_SPT`          | serverchan 的 SendKey               | **可选**，填写即启用 Server酱 推送，留空不推送；`SCT` 开头走 Server酱 Turbo（[获取地址](https://sct.ftqq.com/sendkey)），`sctp` 开头自动走 Server酱³（[获取地址](https://sc3.ft07.com/)，自动提取 uid） | secrets |

**重要：除了READ_NUM配置在variables，其它的都配置在secrets里面；支持多渠道并行推送，填了哪个渠道的 Token/SendKey 就会推送哪个，不需要额外配置 `PUSH_METHOD`。**

### 视频教程

[![视频教程](https://github.com/user-attachments/assets/ec144869-3dbb-40fe-9bc5-f8bf1b5fce3c)](https://www.bilibili.com/video/BV1kJ6gY3En3/ "点击查看视频")


### 方法二： 服务器运行（docker部署）

**步骤1：** 创建 docker-compose.yml 文件

```yaml
services:
  wxread:
    image: ghcr.io/findmover/wxread:latest
    container_name: wxread
    restart: unless-stopped

    environment:
      TZ: "Asia/Shanghai"
      
      # 阅读次数（每次 30 秒），默认40为20分钟
      READ_NUM: 40
      
      # 微信读书 curl bash 命令（必需）
      # 使用 | 表示多行字符串，下一行开始粘贴完整的 curl 命令
      WXREAD_CURL_BASH: |
        curl 'https://weread.qq.com/web/book/read' \
        -H 'accept: application/json, text/plain, */*' \
        .....
      
      # 定时任务时间（Cron 表达式）
      CRON_SCHEDULE: "0 1 * * *"
      
      # 可选配置：推送方式筛选（留空自动并行推送所有已填凭证的渠道；也可逗号分隔指定，如 pushplus,serverchan）
      PUSH_METHOD: ""
      # PushPlus 推送配置
      PUSHPLUS_TOKEN: ""
      # Telegram 推送配置
      TELEGRAM_BOT_TOKEN: ""
      TELEGRAM_CHAT_ID: ""
      # WxPusher 推送配置
      WXPUSHER_SPT: ""
      # ServerChan 推送配置（SCT 开头走 Turbo，sctp 开头自动走 Server酱³）
      SERVERCHAN_SPT: ""
```

**Cron 定时任务配置：**
- `0 1 * * *` - 每天凌晨1点（默认）
- `0 */6 * * *` - 每6小时
- `30 8 * * *` - 每天早上8:30

**步骤2：** 启动容器

```bash
docker-compose up -d
```

**步骤3：** 查看日志和测试

```bash
# 查看日志
docker-compose logs -f

# 测试运行
docker-compose exec wxread python /app/main.py
```

**Docker 说明：**
- 镜像地址：`ghcr.io/findmover/wxread:latest`
- 支持多架构：linux/amd64 和 linux/arm64
- 推送代码到仓库会自动构建最新镜像

### 方法三： 本地环境运行（持久化配置与防泄露）

如果需要在本地长期保留个人配置，同时又要将代码安全推送到 GitHub，**请勿直接修改 `config.py`**，推荐按以下流程操作：

1. **创建本地配置文件**：复制 `config_local.example.py` 为 `config_local.py`（已加入 `.gitignore`，不会被 Git 提交）。
2. **填写配置**：在 `config_local.py` 中填入 `READ_NUM`、`PUSH_METHOD`、`SERVERCHAN_SPT`（支持 `SCT` 与 `sctp`）以及多行 `WXREAD_CURL_BASH`。
   - 配置加载优先级为：`系统环境变量（GitHub Actions / Docker） > config_local.py > 默认值`。
3. **运行脚本**：
   ```bash
   pip install requests
   python main.py
   ```
4. **安装 Git 防泄露提交钩子**（强烈建议）：
   在执行 `git init` 或克隆仓库后，运行以下命令安装 `pre-commit` 检查钩子；每次 `git commit` 前会自动拦截误加的私有文件或疑似真实密钥：
   ```bash
   python scripts/check_secrets.py --install-hook
   ```
   平时也可随时执行全量自检：
   ```bash
   python scripts/check_secrets.py --all
   ```

***
## 自动领取每周阅读福利（可选，实验性）🎁

阅读结束后自动领取“每周阅读福利”（无限卡 / 书币）。功能在独立模块 `reward.py` 中，**默认关闭**，失败不影响刷时长。协议参考 [weread-bot#52](https://github.com/funnyzak/weread-bot/issues/52)，为逆向所得，可能随时失效。

**原理**：用手机 App 的 `refreshToken` + `deviceId` 登录 `i.weread.qq.com/login` 换取 `accessToken`，再调用 `/weekly/exchange` 领取 `awardStatus=1` 的档位。与网页 cookie 相互独立。

**凭证获取**（二选一，均需抓包手机 App 访问 `i.weread.qq.com` 的请求）：

- **方式一（简单，会过期，适合测试）**：任意 `i.weread.qq.com` 请求的请求头里，取 `accessToken` 和 `vid`。已实测手机版 App（10.2.2）可用。
- **方式二（长期自动运行推荐）**：退出并重新登录 App，抓 `POST https://i.weread.qq.com/login` 的请求体，取 `deviceId` 和 `refreshToken`，每次运行自动换取新的 accessToken。

| 配置项 | 说明 |
|---|---|
| `REWARD_ENABLE` | 填 `1` 启用 |
| `REWARD_ACCESS_TOKEN` + `REWARD_VID` | 方式一：请求头里的 accessToken 与 vid（同时填写时优先使用） |
| `REWARD_REFRESH_TOKEN` | 方式二：登录请求体里的 refreshToken |
| `REWARD_DEVICE_ID` | 方式二：登录请求体里的 deviceId |
| `REWARD_CHOICE` | 可选，`1`=无限卡（默认），`2`=书币 |

- **GitHub Actions**：在 Settings → Secrets and variables → Actions 中添加同名 Secret（值不加引号）。
- **本地**：写入 `config_local.py`，值需加引号，如 `REWARD_DEVICE_ID = "xxxx"`。
- **Docker**：在 `docker-compose.yml` 的 `environment` 中添加同名变量。
- 单独测试：`python reward.py`。
- 注意：accessToken 等同登录凭证，勿泄露、勿提交到 Git；方式一的 accessToken 过期后需重新抓取。
- 注意：方式二的登录请求带 `kickType=1`，可能让该账号的其他同类设备登录态下线。
***
## Attention 📢

1. **签到次数调整**：只需签到完成挑战赛可以将`num`次数从120调整为2，每次`num`为30秒，200即100分钟。
   
2. **解决阅读时间问题**：对于issue中提出的“阅读时间没有增加”，“增加时间与刷的时间不对等”建议保留`config.py`中的【data】字段，默认阅读三体，其它书籍自行测试。

3. **GitHub Action部署/本地部署**：`config.py` 仅作加载逻辑与默认模板，请勿直接写入真实 Cookie 或 Token；GitHub Actions 使用仓库 Secrets/Variables，Docker 使用容器环境变量，本地运行使用被 `.gitignore` 忽略的 `config_local.py`。

4. **推送**：pushplus推送偶尔出问题，猜测是GitHub action环境问题，增加重试机制。并增加wxpusher的极简推送方式。


***
## 字段解释 🔍

| 字段 | 示例值 | 解释 |
| --- | --- | --- |
| `appId` | `"wbxxxxxxxxxxxxxxxxxxxxxxxx"` | 应用的唯一标识符。 |
| `b` | `"ce032b305a9bc1ce0b0dd2a"` | 书籍或章节的唯一标识符。 |
| `c` | `"0723244023c072b030ba601"` | 内容的唯一标识符，可能是页面或具体段落。 |
| `ci` | `60` | 章节或部分的索引。 |
| `co` | `336` | 内容的具体位置或页码。 |
| `sm` | `"[插图]威慑纪元61年，执剑人在一棵巨树"` | 当前阅读的内容描述或摘要。 |
| `pr` | `65` | 页码或段落索引。 |
| `rt` | `88` | 阅读时长或阅读进度。 |
| `ts` | `1727580815581` | 时间戳，表示请求发送的具体时间（毫秒级）。 |
| `rn` | `114` | 随机数或请求编号，用于标识唯一的请求。 |
| `sg` | `"bfdf7de2fe1673546ca079e2f02b79b937901ef789ed5ae16e7b43fb9e22e724"` | 安全签名，用于验证请求的合法性和完整性。 |
| `ct` | `1727580815` | 时间戳，表示请求发送的具体时间（秒级）。 |
| `ps` | `"xxxxxxxxxxxxxxxxxxxxxxxx"` | 用户标识符或会话标识符，用于追踪用户或会话。 |
| `pc` | `"xxxxxxxxxxxxxxxxxxxxxxxx"` | 设备标识符或客户端标识符，用于标识用户的设备或客户端。 |
| `s` | `"fadcb9de"` | 校验和或哈希值，用于验证请求数据的完整性。 |


