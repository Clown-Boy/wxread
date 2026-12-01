from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import logging
import os
import random
import re
import time

import requests

from config import (
    PUSHPLUS_TOKEN,
    SERVERCHAN_SPT,
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    WXPUSHER_SPT,
)

logger = logging.getLogger(__name__)


class PushNotification:
    def __init__(self):
        self.pushplus_url = "https://www.pushplus.plus/send"
        self.telegram_url = "https://api.telegram.org/bot{}/sendMessage"
        self.server_chan_url = "https://sctapi.ftqq.com/{}.send"
        self.server_chan_sc3_url = "https://{}.push.ft07.com/send/{}.send"
        self.wxpusher_simple_url = "https://wxpusher.zjiecode.com/api/send/message/{}/{}"
        self.headers = {"Content-Type": "application/json"}
        self.proxies = {
            "http": os.getenv("http_proxy"),
            "https": os.getenv("https_proxy"),
        }

    def push_pushplus(self, content, token, is_success):
        token = str(token or "").strip()
        if not token:
            logger.error("PushPlus Token 未配置，跳过推送。")
            return False

        attempts = 5
        title = f"微信阅读-{'成功' if is_success else '失败'}"
        html_content = str(content).replace("\n", "<br>")
        for attempt in range(attempts):
            try:
                response = requests.post(
                    self.pushplus_url,
                    data=json.dumps(
                        {"token": token, "title": title, "content": html_content}
                    ).encode("utf-8"),
                    headers=self.headers,
                    timeout=10,
                )
                response.raise_for_status()
                logger.info("PushPlus 响应: %s", response.text)
                try:
                    res_json = response.json()
                except ValueError:
                    res_json = None
                if isinstance(res_json, dict) and "code" in res_json and res_json["code"] != 200:
                    logger.error("PushPlus 推送返回失败: %s", response.text)
                    return False
                return True
            except requests.exceptions.RequestException as exc:
                logger.error("PushPlus 推送失败: %s", exc)
                if attempt < attempts - 1:
                    sleep_time = random.randint(180, 360)
                    logger.info("%d 秒后重试...", sleep_time)
                    time.sleep(sleep_time)
        return False

    def push_telegram(self, content, bot_token, chat_id):
        url = self.telegram_url.format(bot_token)
        payload = {"chat_id": chat_id, "text": content}

        try:
            response = requests.post(url, json=payload, proxies=self.proxies, timeout=30)
            logger.info("Telegram 响应: %s", response.text)
            response.raise_for_status()
            return True
        except Exception as exc:
            logger.error("Telegram 代理发送失败: %s", exc)
            try:
                response = requests.post(url, json=payload, timeout=30)
                response.raise_for_status()
                return True
            except Exception as inner_exc:
                logger.error("Telegram 发送失败: %s", inner_exc)
                return False

    def push_wxpusher(self, content, spt):
        attempts = 5
        url = self.wxpusher_simple_url.format(spt, content)

        for attempt in range(attempts):
            try:
                response = requests.get(url, timeout=10)
                response.raise_for_status()
                logger.info("WxPusher 响应: %s", response.text)
                return True
            except requests.exceptions.RequestException as exc:
                logger.error("WxPusher 推送失败: %s", exc)
                if attempt < attempts - 1:
                    sleep_time = random.randint(180, 360)
                    logger.info("%d 秒后重试...", sleep_time)
                    time.sleep(sleep_time)
        return False

    def push_serverChan(self, content, spt, is_success):
        spt = str(spt or "").strip()
        if not spt:
            logger.error("ServerChan SendKey 未配置，跳过推送。")
            return False

        sc3_match = re.match(r"^sctp(\d+)t", spt)
        if sc3_match:
            url = self.server_chan_sc3_url.format(sc3_match.group(1), spt)
            desp = str(content).replace("\n", "\n\n")
        else:
            url = self.server_chan_url.format(spt)
            desp = content

        attempts = 5
        title = f"微信阅读-{'成功' if is_success else '失败'}"

        for attempt in range(attempts):
            try:
                response = requests.post(
                    url,
                    data=json.dumps({"title": title, "desp": desp}).encode("utf-8"),
                    headers=self.headers,
                    timeout=10,
                )
                response.raise_for_status()
                logger.info("ServerChan 响应: %s", response.text)
                try:
                    res_json = response.json()
                except ValueError:
                    res_json = None
                if isinstance(res_json, dict) and "code" in res_json and res_json["code"] != 0:
                    logger.error("ServerChan 推送返回失败: %s", response.text)
                    return False
                return True
            except requests.exceptions.RequestException as exc:
                logger.error("ServerChan 推送失败: %s", exc)
                if attempt < attempts - 1:
                    sleep_time = random.randint(180, 360)
                    logger.info("%d 秒后重试...", sleep_time)
                    time.sleep(sleep_time)
        return False


def _parse_methods(method):
    """解析推送渠道配置；返回 None 表示自动推送所有已配置凭证的渠道。"""
    if method is None:
        return None

    if isinstance(method, str):
        raw_items = [item.strip().lower() for item in re.split(r"[,;\s]+", method) if item.strip()]
    elif isinstance(method, (list, tuple, set)):
        raw_items = [str(item).strip().lower() for item in method if str(item).strip()]
    else:
        raw_items = [str(method).strip().lower()] if str(method).strip() else []

    if not raw_items or any(item in ("all", "auto") for item in raw_items):
        return None

    alias_map = {
        "serverchan3": "serverchan",
        "sctp": "serverchan",
    }
    supported = {"pushplus", "telegram", "wxpusher", "serverchan"}

    selected = []
    for item in raw_items:
        canonical = alias_map.get(item, item)
        if canonical not in supported:
            logger.warning(
                "无效的通知渠道 '%s'，已忽略。支持：pushplus、telegram、wxpusher、serverchan（兼容 sctp/serverchan3）",
                item,
            )
            continue
        if canonical not in selected:
            selected.append(canonical)
    return selected


def _build_channel_tasks(notifier, content, is_success):
    """根据已配置的非空凭证构造各渠道发送任务。"""
    tasks = {}

    pushplus_token = str(PUSHPLUS_TOKEN or "").strip()
    if pushplus_token:
        tasks["pushplus"] = (notifier.push_pushplus, (content, pushplus_token, is_success))

    tg_token = str(TELEGRAM_BOT_TOKEN or "").strip()
    tg_chat_id = str(TELEGRAM_CHAT_ID or "").strip()
    if tg_token and tg_chat_id:
        tasks["telegram"] = (notifier.push_telegram, (content, tg_token, tg_chat_id))
    elif tg_token or tg_chat_id:
        logger.warning("Telegram 配置不完整（需同时配置 TELEGRAM_BOT_TOKEN 和 TELEGRAM_CHAT_ID），跳过该渠道。")

    wxpusher_spt = str(WXPUSHER_SPT or "").strip()
    if wxpusher_spt:
        tasks["wxpusher"] = (notifier.push_wxpusher, (content, wxpusher_spt))

    serverchan_spt = str(SERVERCHAN_SPT or "").strip()
    if serverchan_spt:
        tasks["serverchan"] = (notifier.push_serverChan, (content, serverchan_spt, is_success))

    return tasks


def push(content, method=None, is_success=True):
    notifier = PushNotification()
    configured_tasks = _build_channel_tasks(notifier, content, is_success)
    selected_methods = _parse_methods(method)

    if selected_methods is None:
        target_channels = list(configured_tasks.keys())
    else:
        target_channels = []
        for channel in selected_methods:
            if channel in configured_tasks:
                target_channels.append(channel)
            else:
                logger.warning("已指定推送渠道 '%s'，但未配置对应凭证，跳过该渠道。", channel)

    if not target_channels:
        logger.info("未配置有效的推送渠道，跳过推送。")
        return False

    logger.info("开始并行推送，启用渠道：%s", ", ".join(target_channels))
    results = {}
    with ThreadPoolExecutor(max_workers=len(target_channels)) as executor:
        future_map = {
            executor.submit(configured_tasks[ch][0], *configured_tasks[ch][1]): ch
            for ch in target_channels
        }
        for future in as_completed(future_map):
            ch = future_map[future]
            try:
                results[ch] = bool(future.result())
            except Exception as exc:
                logger.error("渠道 '%s' 推送发生未预期异常: %s", ch, exc)
                results[ch] = False

    succeeded = [ch for ch in target_channels if results.get(ch)]
    failed = [ch for ch in target_channels if not results.get(ch)]
    logger.info("推送完成：成功=%s，失败=%s", succeeded or "无", failed or "无")
    return len(succeeded) > 0
