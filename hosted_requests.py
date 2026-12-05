import json
import os
from collections import deque
from http import HTTPStatus
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit

from request_data import MAX_REQUEST_BYTES, parse_request
from telegram_delivery import TOKEN_PATTERN, TelegramDelivery, TelegramError, channel_id_from_target


def frontend_origin(address):
    url = urlsplit(address)
    if url.scheme != "https" or not url.hostname or url.username is not None or url.password is not None:
        raise ValueError("FRONTEND_URL must be the published HTTPS address of the website")
    port = url.port
    host = f"[{url.hostname}]" if ":" in url.hostname else url.hostname.encode("idna").decode("ascii")
    return f"https://{host}" + (f":{port}" if port is not None and port != 443 else "")


def create_app(origin, telegram):
    attempts = deque()
    lock = Lock()

    def app(environ, start_response):
        path = environ.get("PATH_INFO")
        method = environ.get("REQUEST_METHOD")
        origin_allowed = bool(origin) and environ.get("HTTP_ORIGIN") == origin

        def reply(status, message=None):
            body = json.dumps({"message": message}, ensure_ascii=False).encode() if message else b""
            headers = [("Cache-Control", "no-store"), ("Vary", "Origin")]
            if status != HTTPStatus.NO_CONTENT:
                content_type = "application/json; charset=utf-8" if body else "text/plain; charset=utf-8"
                headers.extend([("Content-Length", str(len(body))), ("Content-Type", content_type)])
            if origin_allowed:
                headers.extend([
                    ("Access-Control-Allow-Origin", origin),
                    ("Access-Control-Allow-Methods", "POST, OPTIONS"),
                    ("Access-Control-Allow-Headers", "Content-Type"),
                ])
            start_response(f"{status.value} {status.phrase}", headers)
            return [body]

        if path == "/health" and method in ("GET", "HEAD"):
            return reply(HTTPStatus.OK if origin and telegram else HTTPStatus.SERVICE_UNAVAILABLE)
        if path != "/api/zayavki":
            return reply(HTTPStatus.NOT_FOUND)
        if not origin_allowed:
            return reply(HTTPStatus.FORBIDDEN)
        if method == "OPTIONS":
            return reply(HTTPStatus.NO_CONTENT)
        if method != "POST":
            return reply(HTTPStatus.METHOD_NOT_ALLOWED)
        if not telegram:
            return reply(HTTPStatus.SERVICE_UNAVAILABLE, "Приём заявок временно недоступен. Напишите нам на почту.")
        if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
            return reply(HTTPStatus.UNSUPPORTED_MEDIA_TYPE)

        try:
            length = int(environ.get("CONTENT_LENGTH") or "0")
            if not 0 < length <= MAX_REQUEST_BYTES:
                return reply(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            body = environ["wsgi.input"].read(length)
            if len(body) != length:
                return reply(HTTPStatus.BAD_REQUEST)
            contents, _ = parse_request(body)
        except ValueError:
            return reply(HTTPStatus.BAD_REQUEST, "Проверьте имя, телефон и текст заявки.")

        with lock:
            now = monotonic()
            while attempts and attempts[0] <= now - 60:
                attempts.popleft()
            if len(attempts) >= 20:
                return reply(HTTPStatus.TOO_MANY_REQUESTS, "Слишком много заявок за короткое время. Попробуйте через минуту.")
            attempts.append(now)

        try:
            telegram.send(contents)
        except TelegramError as error:
            print(f"Telegram delivery failed: {error}", flush=True)
            return reply(HTTPStatus.BAD_GATEWAY, "Не удалось подтвердить отправку заявки. Напишите нам на почту.")
        return reply(HTTPStatus.CREATED)

    return app


def app_from_environment():
    address = os.environ.get("FRONTEND_URL", "").strip()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    channel = os.environ.get("TELEGRAM_CHANNEL", "").strip()
    chat_id = channel_id_from_target(channel)
    try:
        origin = frontend_origin(address) if address else None
    except ValueError:
        origin = None
    telegram = TelegramDelivery(token, chat_id) if TOKEN_PATTERN.fullmatch(token) and chat_id is not None else None
    if not origin or not telegram:
        print("Configure FRONTEND_URL, TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL in the hosting settings.", flush=True)
    return create_app(origin, telegram)


app = app_from_environment()
