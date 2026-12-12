"""거래 알림: 콘솔 + (설정하면) 텔레그램."""
import os
import requests


def make_notifier():
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")

    def notify(msg: str):
        print(msg, flush=True)
        if token and chat:
            try:
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                              data={"chat_id": chat, "text": msg}, timeout=5)
            except requests.RequestException as e:
                print(f"(텔레그램 전송 실패: {e})")
    return notify
