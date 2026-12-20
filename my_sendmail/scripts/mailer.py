#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""my_sendmail —— 163 邮箱 SMTP 发信脚本（云主机 / Linux 版，含发信前校验与健康记录）。

配置保存在技能目录 config/config.json（700/600），授权码只存在于该文件与内存中。
每次发信/校验都会把结果写入 config/health.json（最近成功时间、连续失败次数、最近失败原因）。

用法：
  python3 mailer.py check                 # 只做 SMTP 登录校验，不发信（建议发信前或定时任务先跑）
  python3 mailer.py test  [--to ...]      # 发送测试邮件
  python3 mailer.py send  --subject "标题" (--text "正文" | --html "..." | --body-file 文件)
                          [--to ...] [--attach 文件 ...] [--from-name 显示名]
  python3 mailer.py init  --sender a@163.com [--to ...]   # 授权码从环境变量 SMTP_AUTH_CODE 读取
  python3 mailer.py status                # 查看配置与最近健康状态（不显示授权码）

退出码（便于自动化判断）：
  0 成功 | 10 认证失败（授权码失效/未开启SMTP） | 11 网络不通或超时
  12 收件人被拒 | 13 配置文件缺失/损坏 | 14 其他发送失败
"""

import argparse
import base64
import html as html_lib
import json
import mimetypes
import os
import smtplib
import socket
import ssl
import sys
import time
from email.message import EmailMessage
from email.utils import formataddr

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.join(SKILL_DIR, "config")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
HEALTH_PATH = os.path.join(CONFIG_DIR, "health.json")
KEY_MASK = b"my_sendmail_v1"

SMTP_HOST = "smtp.163.com"
SMTP_PORT = 465

# 默认规范：未特别说明时一律采用（字体 + 落款）
FONT_STACK = "'Microsoft YaHei', '微软雅黑', 'PingFang SC', 'Heiti SC', sans-serif"
DEFAULT_SIGNATURE = {
    "name": "冯明亮",
    "employee_id": "00923997",
    "phone": "13121730316",
    "mail": "fengmingliang@huawei.com",
    "address": "北京.顺义",
}

EXIT_OK = 0
EXIT_AUTH = 10
EXIT_NETWORK = 11
EXIT_RECIPIENT = 12
EXIT_CONFIG = 13
EXIT_SEND = 14


class ConfigError(Exception):
    """配置缺失或损坏。"""


def _obfuscate(code: str) -> str:
    raw = code.encode("utf-8")
    mixed = bytes(b ^ KEY_MASK[i % len(KEY_MASK)] for i, b in enumerate(raw))
    return base64.b64encode(mixed).decode("ascii")


def _deobfuscate(token: str) -> str:
    mixed = base64.b64decode(token.encode("ascii"))
    raw = bytes(b ^ KEY_MASK[i % len(KEY_MASK)] for i, b in enumerate(mixed))
    return raw.decode("utf-8")


def split_addrs(value):
    if not value:
        return None
    return [x.strip() for x in value.split(",") if x.strip()]


def now_beijing():
    """发送当时时间（北京时间，精确到分钟）。"""
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M")
    except Exception:  # noqa: BLE001
        return time.strftime("%Y-%m-%d %H:%M")


def _signature(cfg):
    sig = dict(DEFAULT_SIGNATURE)
    sig.update(cfg.get("signature") or {})
    return sig


def signature_html(cfg):
    s = _signature(cfg)
    return (
        f'<div style="margin-top:24px;font-family:{FONT_STACK};font-size:14px;line-height:1.9;color:#000000;">'
        f'<div style="font-weight:bold;font-size:14px;">{s["name"]}&nbsp;&nbsp;{s["employee_id"]}</div>'
        f'<div>手机：{s["phone"]}</div>'
        f'<div>Mail：{s["mail"]}</div>'
        f'<div>常驻地址：{s["address"]}</div>'
        f'<div>时间：{now_beijing()}</div>'
        f'</div>'
    )


def signature_text(cfg):
    s = _signature(cfg)
    return (
        f"\n\n——\n{s['name']}  {s['employee_id']}\n"
        f"手机：{s['phone']}\nMail：{s['mail']}\n常驻地址：{s['address']}\n时间：{now_beijing()}"
    )


def save_config(sender, recipients, auth_code):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    cfg = {
        "smtp_host": SMTP_HOST,
        "smtp_port": SMTP_PORT,
        "sender": sender,
        "from_name": "",
        "default_to": recipients,
        "font": FONT_STACK,
        "signature": DEFAULT_SIGNATURE,
        "auth_code": _obfuscate(auth_code),
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.chmod(CONFIG_PATH, 0o600)
    os.chmod(CONFIG_DIR, 0o700)


def load_config():
    if not os.path.exists(CONFIG_PATH):
        raise ConfigError(f"配置文件不存在：{CONFIG_PATH}")
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        auth_code = _deobfuscate(cfg["auth_code"])
        if not cfg.get("sender"):
            raise ConfigError("配置缺少 sender 字段")
    except ConfigError:
        raise
    except Exception as e:  # noqa: BLE001
        raise ConfigError(f"配置文件损坏：{type(e).__name__}: {e}") from e
    return cfg, auth_code


def load_health():
    if not os.path.exists(HEALTH_PATH):
        return {}
    try:
        with open(HEALTH_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def record_health(kind, ok, detail=""):
    """kind: check / send。记录最近结果、连续失败次数与最近失败原因。"""
    health = load_health()
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    health.setdefault("consecutive_failures", 0)
    if ok:
        health[f"last_{kind}_ok_at"] = ts
        health["last_ok_at"] = ts
        health["last_result"] = "ok"
        health["last_detail"] = detail[:200]
        health["consecutive_failures"] = 0
    else:
        health[f"last_{kind}_fail_at"] = ts
        health["last_fail_at"] = ts
        health["last_result"] = "fail"
        health["last_fail_kind"] = kind
        health["last_detail"] = detail[:300]
        health["consecutive_failures"] = int(health.get("consecutive_failures", 0)) + 1
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(HEALTH_PATH, "w", encoding="utf-8") as f:
            json.dump(health, f, ensure_ascii=False, indent=2)
        os.chmod(HEALTH_PATH, 0o600)
    except Exception:  # noqa: BLE001
        pass


def classify_error(e):
    """返回 (退出码, 类型标题, 处理建议)。"""
    if isinstance(e, smtplib.SMTPAuthenticationError):
        return (
            EXIT_AUTH,
            "认证失败（授权码可能已过期、被重置，或 163 邮箱未开启 SMTP 服务）",
            "请到 163 邮箱「设置 → POP3/SMTP/IMAP」确认 SMTP 服务已开启，重新生成授权码后交给助手，用 init 更新配置。",
        )
    if isinstance(e, smtplib.SMTPRecipientsRefused):
        return (
            EXIT_RECIPIENT,
            "收件人被拒（地址错误或对方拒收）",
            "请核对收件人邮箱地址后重试。",
        )
    if isinstance(e, (socket.timeout, TimeoutError, ssl.SSLError, ConnectionError,
                      smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected, OSError)):
        return (
            EXIT_NETWORK,
            "网络连接失败（连不上 smtp.163.com:465 或超时）",
            "请检查云主机网络后重试；同一错误连续出现请告知用户。",
        )
    if isinstance(e, smtplib.SMTPResponseException):
        return (
            EXIT_SEND,
            f"服务器拒绝（返回码 {e.smtp_code}）",
            "可能是发送频率受限或内容被拒，稍后重试；若持续出现请告知用户。",
        )
    return (EXIT_SEND, "发送异常", f"请将下面的错误信息告知用户：{type(e).__name__}: {e}")


def fail_block(kind, code, title, detail, advice):
    label = "发信失败" if kind in ("send", "test") else "发信校验失败"
    print("=" * 52, file=sys.stderr)
    print(f"【{label}｜必须告知用户】", file=sys.stderr)
    print(f"类型：{title}", file=sys.stderr)
    print(f"详情：{detail}", file=sys.stderr)
    print(f"建议：{advice}", file=sys.stderr)
    print(f"退出码：{code}", file=sys.stderr)
    print("=" * 52, file=sys.stderr)


def handle_failure(e, kind):
    code, title, advice = classify_error(e)
    detail = f"{type(e).__name__}: {e}"
    if isinstance(e, ConfigError):
        code, title, advice = EXIT_CONFIG, "配置文件缺失或损坏", "请检查 /runtime/user_skills/my_sendmail/config/config.json，必要时用 init 重新写入。"
        detail = str(e)
    record_health(kind, False, f"[{code}] {title} | {detail}")
    fail_block(kind, code, title, detail, advice)
    sys.exit(code)


def send_message(to_addrs, subject, text=None, html=None,
                 attachments=None, from_name=None, add_signature=True):
    cfg, auth_code = load_config()

    if not to_addrs:
        to_addrs = cfg.get("default_to") or [cfg["sender"]]

    msg = EmailMessage()
    name = from_name if from_name is not None else cfg.get("from_name", "")
    msg["From"] = formataddr((str(name), cfg["sender"])) if name else cfg["sender"]
    msg["To"] = ", ".join(to_addrs)
    msg["Subject"] = subject

    sig_html = signature_html(cfg) if add_signature else ""
    if html is not None:
        body_html = html
        if "font-family" not in body_html:
            body_html = (
                f'<div style="font-family:{FONT_STACK};font-size:14px;line-height:1.8;color:#000000;">'
                f'{body_html}</div>'
            )
        body_html = body_html + sig_html
        msg.set_content("当前邮件为 HTML 格式，请使用支持 HTML 的客户端查看。")
        msg.add_alternative(body_html, subtype="html")
    else:
        plain = text or ""
        if add_signature:
            plain = plain + signature_text(cfg)
        msg.set_content(plain)
        escaped = html_lib.escape((text or "")).replace("\n", "<br>")
        body_html = (
            f'<div style="font-family:{FONT_STACK};font-size:14px;line-height:1.8;color:#000000;">'
            f'{escaped}</div>' + sig_html
        )
        msg.add_alternative(body_html, subtype="html")

    for path in attachments or []:
        if not os.path.isfile(path):
            raise FileNotFoundError(f"附件不存在：{path}")
        with open(path, "rb") as fp:
            data = fp.read()
        ctype, _ = mimetypes.guess_type(path)
        if ctype:
            maintype, subtype = ctype.split("/", 1)
        else:
            maintype, subtype = "application", "octet-stream"
        msg.add_attachment(data, maintype=maintype, subtype=subtype,
                           filename=os.path.basename(path))

    with smtplib.SMTP_SSL(cfg["smtp_host"], int(cfg.get("smtp_port", 465)), timeout=30) as smtp:
        smtp.login(cfg["sender"], auth_code)
        smtp.send_message(msg, to_addrs=to_addrs)

    return to_addrs


def check_login():
    """只做连接与登录校验，不发送任何邮件。成功返回 cfg，失败抛出异常。"""
    cfg, auth_code = load_config()
    with smtplib.SMTP_SSL(cfg["smtp_host"], int(cfg.get("smtp_port", 465)), timeout=30) as smtp:
        smtp.login(cfg["sender"], auth_code)
        try:
            smtp.noop()
        except Exception:  # noqa: BLE001
            pass
    return cfg


def read_body_file(path):
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    is_html = path.lower().endswith((".html", ".htm"))
    return content, is_html


def main():
    parser = argparse.ArgumentParser(description="163 邮箱 SMTP 发送工具（my_sendmail）")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="写入账号配置（授权码从环境变量 SMTP_AUTH_CODE 读取）")
    p_init.add_argument("--sender", required=True)
    p_init.add_argument("--to", default="")

    sub.add_parser("check", help="SMTP 登录校验（不发信）")

    p_test = sub.add_parser("test", help="发送测试邮件")
    p_test.add_argument("--to", default="")
    p_test.add_argument("--no-signature", action="store_true", help="不附加默认落款")

    p_send = sub.add_parser("send", help="发送邮件")
    p_send.add_argument("--to", default="", help="收件人，多个用逗号分隔；留空发给自己")
    p_send.add_argument("--subject", required=True)
    p_send.add_argument("--text")
    p_send.add_argument("--html")
    p_send.add_argument("--body-file")
    p_send.add_argument("--attach", action="append", default=[])
    p_send.add_argument("--from-name", default=None)
    p_send.add_argument("--no-signature", action="store_true", help="不附加默认落款")

    sub.add_parser("status", help="查看当前配置与最近健康状态")

    args = parser.parse_args()

    # init / status 不涉及发信，单独处理
    if args.cmd == "init":
        try:
            code = os.environ.get("SMTP_AUTH_CODE", "").strip()
            if not code:
                print("ERROR: 未从环境变量 SMTP_AUTH_CODE 读取到授权码。", file=sys.stderr)
                sys.exit(2)
            recipients = split_addrs(args.to) or [args.sender]
            save_config(args.sender, recipients, code)
            print(f"配置已写入：{CONFIG_PATH}（权限 600）")
        except Exception as e:  # noqa: BLE001
            print(f"写入配置失败：{type(e).__name__}: {e}", file=sys.stderr)
            sys.exit(EXIT_CONFIG)
        return

    if args.cmd == "status":
        try:
            cfg, _ = load_config()
        except Exception as e:  # noqa: BLE001
            print(f"配置异常：{e}", file=sys.stderr)
            sys.exit(EXIT_CONFIG)
        print(f"SMTP: {cfg['smtp_host']}:{cfg['smtp_port']} (SSL)")
        print(f"发件人: {cfg['sender']}")
        print(f"默认收件人: {', '.join(cfg.get('default_to') or [])}")
        print(f"配置更新时间: {cfg.get('updated_at', '')}")
        h = load_health()
        if h:
            print(f"最近成功: {h.get('last_ok_at', '无')}")
            print(f"最近结果: {h.get('last_result', '未知')} | 连续失败次数: {h.get('consecutive_failures', 0)}")
            if h.get("last_result") == "fail":
                print(f"最近失败时间: {h.get('last_fail_at', '')}")
                print(f"最近失败原因: {h.get('last_detail', '')}")
            if h.get("last_ok_at"):
                try:
                    t = time.mktime(time.strptime(h["last_ok_at"], "%Y-%m-%d %H:%M:%S"))
                    days = int((time.time() - t) // 86400)
                    if days >= 7:
                        print(f"提示：距上次成功发信已 {days} 天，建议执行 check 复核授权码有效性。")
                except Exception:  # noqa: BLE001
                    pass
        else:
            print("尚无发信健康记录（可先执行 check）。")
        return

    if args.cmd == "check":
        try:
            cfg = check_login()
            ts = time.strftime("%Y-%m-%d %H:%M:%S")
            record_health("check", True, f"login ok as {cfg['sender']}")
            print(f"CHECK OK：SMTP 登录校验通过（{ts}，账号 {cfg['sender']}）")
        except Exception as e:  # noqa: BLE001
            handle_failure(e, "check")
        return

    if args.cmd == "test":
        try:
            ts = time.strftime("%Y-%m-%d %H:%M:%S")
            recipients = send_message(
                split_addrs(args.to),
                "SMTP 配置测试成功",
                f"这是一封由 my_sendmail 技能自动发出的测试邮件。\n\n发送时间：{ts}\n运行环境：云主机（Linux）\n",
                add_signature=not args.no_signature,
            )
            record_health("send", True, f"test mail -> {', '.join(recipients)}")
            print(f"邮件已发送至：{', '.join(recipients)}（服务器已接收）")
        except Exception as e:  # noqa: BLE001
            handle_failure(e, "test")
        return

    if args.cmd == "send":
        try:
            text, html = args.text, args.html
            if args.body_file:
                content, is_html = read_body_file(args.body_file)
                if is_html:
                    html = content
                else:
                    text = content
            if text is None and html is None:
                print("ERROR: 请通过 --text / --html / --body-file 提供正文。", file=sys.stderr)
                sys.exit(2)
            recipients = send_message(
                split_addrs(args.to), args.subject,
                text=text, html=html, attachments=args.attach, from_name=args.from_name,
                add_signature=not args.no_signature,
            )
            record_health("send", True, f"subject={args.subject} -> {', '.join(recipients)}")
            print(f"邮件已发送至：{', '.join(recipients)}（服务器已接收，主题：{args.subject}）")
        except SystemExit:
            raise
        except Exception as e:  # noqa: BLE001
            handle_failure(e, "send")


if __name__ == "__main__":
    main()