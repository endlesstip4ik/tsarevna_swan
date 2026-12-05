import json
import re
from dataclasses import dataclass, field
from getpass import getpass
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from site_settings import SETTINGS_DIRECTORY, read_json_settings, write_settings


CONFIG_PATH = SETTINGS_DIRECTORY / "telegram.json"
TOKEN_PATTERN = re.compile(r"[0-9]+:[A-Za-z0-9_-]+")
PRIVATE_POST_PATH = re.compile(r"/c/([1-9][0-9]{0,11})/(?:[1-9][0-9]*/)?[1-9][0-9]*/?")
CHANNEL_OFFSET = 10**12
MAX_CHANNEL_ID = 997_852_516_352
SETUP_MESSAGE = "Запустите start-site.cmd и подключите бота Telegram для получения заявок."
RIGHTS_MESSAGE = "Добавьте бота в администраторы приватного канала с правом «Публикация сообщений»."
UNCERTAIN_DELIVERY = "Telegram не подтвердил отправку. Проверьте канал перед повторной попыткой."


class TelegramError(OSError):
    pass


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, url):
        return None


def is_channel_id(value):
    return type(value) is int and -CHANNEL_OFFSET - MAX_CHANNEL_ID <= value < -CHANNEL_OFFSET


def channel_id_from_target(value):
    if re.fullmatch(r"-[0-9]{13}", value) and is_channel_id(int(value)):
        return int(value)

    if value.startswith("t.me/"):
        value = "https://" + value
    try:
        link = urlsplit(value)
    except ValueError:
        return None
    if link.scheme != "https" or link.netloc != "t.me":
        return None
    match = PRIVATE_POST_PATH.fullmatch(link.path)
    if match and int(match[1]) <= MAX_CHANNEL_ID:
        return -CHANNEL_OFFSET - int(match[1])


def telegram_error(code, method):
    if code == 401 or (code == 404 and method == "getMe"):
        return TelegramError("Telegram не принял токен бота. Скопируйте токен из BotFather.")
    if code in (400, 403):
        return TelegramError("Telegram не разрешил действие с каналом. " + RIGHTS_MESSAGE)
    if code == 429:
        return TelegramError("Telegram ограничил частоту запросов. Попробуйте чуть позже.")
    return TelegramError("Telegram вернул ошибку. Попробуйте чуть позже.")


def telegram_request(token, method, **params):
    if not TOKEN_PATTERN.fullmatch(token):
        raise TelegramError("Вставьте токен бота из BotFather.")
    request = Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=json.dumps(params, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    connection_error = (
        UNCERTAIN_DELIVERY if method == "sendMessage" else "Не удалось подключиться к Telegram по HTTPS."
    )
    try:
        with build_opener(RejectRedirects()).open(request, timeout=12) as response:
            result = json.loads(response.read(65536))
    except HTTPError as error:
        error.close()
        if error.code >= 500 or 300 <= error.code < 400:
            raise TelegramError(connection_error) from None
        raise telegram_error(error.code, method) from None
    except (OSError, ValueError, HTTPException):
        raise TelegramError(connection_error) from None

    if not isinstance(result, dict):
        raise TelegramError(connection_error)
    if result.get("ok") is not True:
        raise telegram_error(result.get("error_code"), method)
    if not isinstance(result.get("result"), dict):
        raise TelegramError(connection_error)
    return result["result"]


@dataclass(frozen=True)
class TelegramDelivery:
    token: str = field(repr=False)
    chat_id: int

    def private_channel(self):
        chat = telegram_request(self.token, "getChat", chat_id=self.chat_id)
        if chat.get("id") != self.chat_id or chat.get("type") != "channel":
            raise TelegramError("Вставьте ссылку на сообщение именно в канале для заявок.")
        if chat.get("username") or chat.get("active_usernames"):
            raise TelegramError("Для заявок нужен приватный канал Telegram.")
        return chat

    def check(self, bot=None):
        chat = self.private_channel()
        if bot is None:
            bot = telegram_request(self.token, "getMe")
        bot_id = bot.get("id")
        if type(bot_id) is not int or bot.get("is_bot") is not True:
            raise TelegramError("Telegram не подтвердил данные бота.")
        member = telegram_request(self.token, "getChatMember", chat_id=self.chat_id, user_id=bot_id)
        if member.get("status") != "administrator" or member.get("can_post_messages") is not True:
            raise TelegramError(RIGHTS_MESSAGE)
        title = chat.get("title")
        if isinstance(title, str):
            return "".join(char for char in title if char.isprintable()).strip() or str(self.chat_id)
        return str(self.chat_id)

    def send(self, contents):
        self.private_channel()
        message = telegram_request(
            self.token,
            "sendMessage",
            chat_id=self.chat_id,
            text="Новая заявка с сайта «Царевна Лебедь»\n\n" + contents,
            link_preview_options={"is_disabled": True},
        )
        if type(message.get("message_id")) is not int:
            raise TelegramError(UNCERTAIN_DELIVERY)


def load_telegram():
    settings = read_json_settings(CONFIG_PATH)
    token, chat_id = settings.get("token"), settings.get("chat_id")
    if isinstance(token, str) and TOKEN_PATTERN.fullmatch(token) and is_channel_id(chat_id):
        return TelegramDelivery(token, chat_id)


def configure_telegram():
    print("\nПодключение Telegram для заявок", flush=True)
    print(RIGHTS_MESSAGE, flush=True)
    while True:
        token = getpass("Вставьте токен из BotFather и нажмите Enter (ввод скрыт, пустой ввод — просмотр сайта). ").strip()
        if not token:
            return None, None
        try:
            bot = telegram_request(token, "getMe")
        except TelegramError as error:
            print(str(error), flush=True)
        else:
            break

    username = bot.get("username")
    if isinstance(username, str) and re.fullmatch(r"[A-Za-z0-9_]+", username):
        print(f"Найден бот @{username}.", flush=True)
    print("В приватном канале нажмите правой кнопкой на публикацию и выберите «Скопировать ссылку».", flush=True)
    while True:
        target = input("Вставьте ссылку на публикацию (Enter без ссылки — просмотр сайта)\n").strip()
        if not target:
            return None, None
        chat_id = channel_id_from_target(target)
        if chat_id is None:
            print("Нужна ссылка на публикацию вида https://t.me/c/…/… или числовой ID канала.", flush=True)
            continue

        delivery = TelegramDelivery(token, chat_id)
        try:
            title = delivery.check(bot)
        except TelegramError as error:
            print(str(error), flush=True)
            continue

        if input(f"Канал «{title}». Нажмите Enter для подключения или 0, чтобы выбрать другой. ").strip():
            continue
        write_settings(CONFIG_PATH, {"token": token, "chat_id": chat_id})
        return delivery, title
