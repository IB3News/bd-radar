#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Telegram 通知小工具：從環境變數讀 TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID。"""
import os
import json
import time
import mimetypes
import urllib.request


def _token():
    return (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()


def _chat():
    return (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()


def _api(method, payload):
    token = _token()
    if not token:
        print("TG: no token, skip")
        return None
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read().decode("utf-8", "ignore"))
    except Exception as e:
        print("TG error:", type(e).__name__, str(e)[:200])
        return None


def send_message(text):
    chat = _chat()
    if not chat:
        print("TG: no chat_id, skip")
        return None
    r = _api("sendMessage", {"chat_id": chat, "text": text[:4000],
                              "disable_web_page_preview": True})
    ok = bool(r and r.get("ok"))
    print("TG message:", "ok" if ok else r)
    return r


def send_document(path, caption=""):
    chat = _chat()
    token = _token()
    if not chat or not token:
        print("TG: no token/chat_id, skip document")
        return None
    try:
        content = open(path, "rb").read()
    except OSError as e:
        print("TG: cannot read", path, e)
        return None

    boundary = "----bdr" + str(int(time.time() * 1000))
    fn = os.path.basename(path)
    ctype = mimetypes.guess_type(fn)[0] or "application/octet-stream"
    parts = []
    parts.append((f"--{boundary}\r\nContent-Disposition: form-data; "
                  f"name=\"chat_id\"\r\n\r\n{chat}\r\n").encode())
    if caption:
        parts.append((f"--{boundary}\r\nContent-Disposition: form-data; "
                      f"name=\"caption\"\r\n\r\n{caption[:1000]}\r\n").encode())
    parts.append((f"--{boundary}\r\nContent-Disposition: form-data; "
                  f"name=\"document\"; filename=\"{fn}\"\r\n"
                  f"Content-Type: {ctype}\r\n\r\n").encode())
    parts.append(content)
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    body = b"".join(parts)

    url = f"https://api.telegram.org/bot{token}/sendDocument"
    req = urllib.request.Request(url, data=body,
                                 headers={"Content-Type":
                                          f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            res = json.loads(r.read().decode("utf-8", "ignore"))
        print("TG document:", "ok" if res.get("ok") else res)
        return res
    except Exception as e:
        print("TG document error:", type(e).__name__, str(e)[:200])
        return None
