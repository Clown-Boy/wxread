# reward.py 每周阅读福利自动领取（可选功能，独立模块，默认关闭）
# 协议参考：https://github.com/funnyzak/weread-bot/issues/52 及 tophtab/weread-bot 的 gain 实现
# 流程：用手机 App 的 refreshToken + deviceId 登录 i.weread.qq.com/login，换取 accessToken 与 vid，
#       再调用 /weekly/exchange 查询并领取 awardStatus=1 的档位。与网页 cookie 相互独立。
# 协议为逆向所得，可能随时失效。
#
# 启用方式（环境变量 或 config_local.py）：
#   REWARD_ENABLE=1
#   REWARD_REFRESH_TOKEN=<抓包 /login 请求体中的 refreshToken>
#   REWARD_DEVICE_ID=<抓包 /login 请求体中的 deviceId>
#   REWARD_CHOICE=1            # 1=无限卡(体验卡)  2=书币（默认 1）
#
# 独立运行：python reward.py
import json
import logging

import requests

from config import _get_config, PUSH_METHOD, cookies as web_cookies

LOGIN_URL = "https://i.weread.qq.com/login"
EXCHANGE_URL = "https://i.weread.qq.com/weekly/exchange"
PF = "wechat_wx-2001-android-100-weread"
DEVICE_NAME = "微信阅读器(第二代)"
DEVICE_HEADERS = {
    "User-Agent": "WeRead/1.9.3 WRBrand/null wr_eink Dalvik/2.1.0 (Linux; U; Android 14)",
    "baseapi": "34",
    "appver": "1.9.3.10244349",
    "osver": "14",
    "channelid": "990",
    "basever": "1.9.3.10244349",
    "Content-Type": "application/json",
}
PHONE_HEADERS = {
    "User-Agent": "WeRead/10.2.2 WRBrand/oneplus Dalvik/2.1.0 (Linux; U; Android 14)",
    "baseapi": "37",
    "appver": "10.2.2.10167650",
    "osver": "14",
    "channelId": "9",
    "basever": "10.2.2.10167650",
    "Content-Type": "application/json",
}
AWARD_GROUPS = ("readtimeAwards", "readdayAwards", "readgoalAwards")
REQUEST_TIMEOUT = (10, 30)


def _bool(v):
    return str(v).strip().lower() in ("1", "true", "yes", "on")


def _post_json(url, headers, body):
    resp = requests.post(url, headers=headers,
                         data=json.dumps(body, separators=(",", ":")),
                         timeout=REQUEST_TIMEOUT)
    try:
        return resp.status_code, resp.json()
    except ValueError:
        return resp.status_code, {}


def _login(device_id, refresh_token):
    """返回 (accessToken, vid)，失败抛 RuntimeError。"""
    st, data = _post_json(LOGIN_URL, DEVICE_HEADERS, {
        "deviceId": device_id,
        "deviceName": DEVICE_NAME,
        "refreshToken": refresh_token,
        "inBackground": 0,
        "kickType": 1,
    })
    token, vid = data.get("accessToken"), data.get("vid")
    if not token or vid is None:
        raise RuntimeError(f"App 端登录失败：HTTP {st}，errcode={data.get('errcode')}，"
                           f"errmsg={data.get('errmsg')}（refreshToken 可能失效）")
    return str(token), str(vid)


def _exchange(headers, level_id, choice, do_exchange):
    return _post_json(EXCHANGE_URL, headers, {
        "awardLevelId": level_id,
        "awardChoiceType": choice,
        "isExchangeAward": 1 if do_exchange else 0,
        "isVisitReadGoal": 1,
        "unread": 1,
        "pf": PF,
    })


def claim_rewards():
    """查询并领取本周所有可领取档位。返回 (摘要, 是否成功)；未启用/无凭据返回 None。"""
    if not _bool(_get_config("REWARD_ENABLE", "")):
        return None
    access_token = str(_get_config("REWARD_ACCESS_TOKEN", ""))
    vid = str(_get_config("REWARD_VID", ""))
    refresh_token = str(_get_config("REWARD_REFRESH_TOKEN", ""))
    device_id = str(_get_config("REWARD_DEVICE_ID", ""))
    choice = int(_get_config("REWARD_CHOICE", 1))

    if access_token and vid:
        # 直接使用抓包得到的 accessToken + vid（会过期，仅适合临时测试）
        headers = {**PHONE_HEADERS, "accesstoken": access_token, "vid": vid}
    elif refresh_token and device_id:
        token, vid = _login(device_id, refresh_token)
        headers = {**DEVICE_HEADERS, "accesstoken": token, "vid": vid}
    else:
        logging.warning("已启用自动领奖，但未配置凭据"
                        "（REWARD_ACCESS_TOKEN+REWARD_VID，或 REWARD_REFRESH_TOKEN+REWARD_DEVICE_ID），跳过。")
        return None
    st, info = _exchange(headers, 0, 0, False)
    if st != 200:
        raise RuntimeError(f"领奖查询失败：HTTP {st}，errcode={info.get('errcode')}")

    claimable = [a.get("awardLevelId") for g in AWARD_GROUPS
                 for a in (info.get(g) or []) if a.get("awardStatus") == 1]
    if not claimable:
        return "本周暂无可领取的阅读福利。", True

    claimed, failed = [], []
    for lid in claimable:
        st, res = _exchange(headers, lid, choice, True)
        if st == 200 and not res.get("errcode"):
            claimed.append(lid)
            logging.info("领奖：档位 %s 领取成功", lid)
        else:
            failed.append(lid)
            logging.warning("领奖：档位 %s 失败，HTTP %s，errcode=%s", lid, st, res.get("errcode"))
    return f"阅读福利领取：成功 {claimed or '无'}，失败 {failed or '无'}。", not failed


def run_safe():
    """供 main.py 调用：任何异常都不得影响主流程。"""
    try:
        result = claim_rewards()
        if result:
            msg, ok = result
            logging.info(msg)
            from push import push
            push(msg, PUSH_METHOD, is_success=ok)
    except Exception as exc:  # noqa: BLE001
        logging.warning("自动领奖异常（已忽略）：%s", exc)
        try:
            from push import push
            push(f"自动领奖失败：{exc}", PUSH_METHOD, is_success=False)
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_safe()