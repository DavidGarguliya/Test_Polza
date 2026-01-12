import sys
from pathlib import Path

import requests


BOT_TOKEN = "YOUR_BOT_TOKEN"
CHAT_ID = "YOUR_CHAT_ID"


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"Failed to read {path}: {exc}")
        sys.exit(1)


def send_message(text: str) -> bool:
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {"chat_id": CHAT_ID, "text": text}

    try:
        response = requests.post(url, json=payload, timeout=10)
    except requests.RequestException as exc:
        print(f"Request error: {exc}")
        return False

    if response.status_code != 200:
        print(f"HTTP error {response.status_code}: {response.text}")
        return False

    try:
        data = response.json()
    except ValueError:
        print(f"Invalid JSON response: {response.text}")
        return False

    if not data.get("ok"):
        print(f"Telegram error: {data.get('description', 'Unknown error')}")
        return False

    message_id = data.get("result", {}).get("message_id", "unknown")
    print(f"Message sent successfully (id: {message_id})")
    return True


def main() -> None:
    text = read_text(Path("input.txt"))
    if not text.strip():
        print("input.txt is empty")
        sys.exit(1)

    success = send_message(text)
    if not success:
        sys.exit(1)


if __name__ == "__main__":
    main()
