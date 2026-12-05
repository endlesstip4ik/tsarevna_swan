import json
import os
import re
import ssl
import sys
import webbrowser
from contextlib import ExitStack, closing, contextmanager
from datetime import datetime
from email.message import EmailMessage
from email.utils import format_datetime
from functools import partial
from getpass import getpass
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from smtplib import (
    SMTP,
    SMTP_SSL,
    SMTPAuthenticationError,
    SMTPDataError,
    SMTPRecipientsRefused,
    SMTPSenderRefused,
    SMTPServerDisconnected,
)
from socket import gaierror
from uuid import uuid4

from telegram_delivery import SETUP_MESSAGE as TELEGRAM_SETUP_MESSAGE
from telegram_delivery import TelegramError, configure_telegram, load_telegram

try:
    import gmail_webapp
except ModuleNotFoundError as error:
    if error.name != "gmail_webapp":
        raise
    gmail_webapp = None


SITE_DIR = Path(__file__).resolve().parent
REQUESTS_DIR = Path.home() / "carevna-zayavki"
REQUEST_EMAIL = "ivanov.iad.888@gmail.com"
PASSWORD_ENV = "CAREVNA_GMAIL_APP_PASSWORD"
SMTP_HOST = "smtp.gmail.com"
SMTP_TIMEOUT = 8
HOST = "127.0.0.1"
PORT = 8000
MAIL_SETUP_MESSAGE = "Запустите start-site.cmd --gmail и завершите подключение Gmail по HTTPS."


class GmailUnavailable(OSError):
    pass


@contextmanager
def gmail_connection(password):
    tls = ssl.create_default_context()
    failures = []
    for port in (465, 587):
        stage = "подключение"
        with ExitStack() as connection:
            try:
                if port == 465:
                    smtp = connection.enter_context(
                        closing(SMTP_SSL(SMTP_HOST, port, context=tls, timeout=SMTP_TIMEOUT))
                    )
                else:
                    smtp = connection.enter_context(closing(SMTP(SMTP_HOST, port, timeout=SMTP_TIMEOUT)))
                    stage = "TLS"
                    smtp.starttls(context=tls)

                stage = "вход"
                smtp.login(REQUEST_EMAIL, password)
            except (gaierror, ssl.SSLCertVerificationError, SMTPAuthenticationError):
                raise
            except OSError as error:
                failures.append(f"порт {port}, {stage}, {type(error).__name__}")
                continue

            yield smtp
            return

    raise GmailUnavailable(" | ".join(failures))


def delivery_error_details(error):
    return str(error) if isinstance(error, GmailUnavailable) else type(error).__name__


def delivery_error_message(error):
    if isinstance(error, TelegramError) or (gmail_webapp and isinstance(error, gmail_webapp.GoogleMailError)):
        return str(error)
    if isinstance(error, SMTPAuthenticationError):
        if error.smtp_code >= 500:
            return f"Gmail отклонил пароль. Убедитесь, что пароль приложения создан для {REQUEST_EMAIL}."
        return "Gmail временно не принимает вход. Попробуйте отправить заявку позже."
    if isinstance(error, (SMTPSenderRefused, SMTPRecipientsRefused, SMTPDataError)):
        return "Gmail отклонил письмо с заявкой. Попробуйте позже или напишите нам на почту."
    if isinstance(error, ssl.SSLCertVerificationError):
        return "Не удалось подтвердить сертификат Gmail. Проверьте дату и время на компьютере и повторите попытку."
    if isinstance(error, GmailUnavailable):
        return "Оба защищённых подключения к Gmail завершились ошибкой. Подробности в окне запуска сайта."
    if isinstance(error, (SMTPServerDisconnected, TimeoutError)):
        return "Связь с Gmail прервалась во время отправки. Проверьте почту перед повторной попыткой."
    return "Не удалось связаться с почтовым сервером Gmail. Проверьте подключение к интернету и попробуйте ещё раз."


def request_contents(name, phone, message, created):
    return (
        f"Дата: {created.isoformat(timespec='seconds')}\n"
        f"Имя: {name}\n"
        f"Телефон: {phone}\n\n"
        f"Заявка:\n{message}\n"
    )


def send_request(contents, created, password):
    mail = EmailMessage()
    mail["From"] = REQUEST_EMAIL
    mail["To"] = REQUEST_EMAIL
    mail["Subject"] = "Новая заявка с сайта «Царевна Лебедь»"
    mail["Date"] = format_datetime(created)
    mail.set_content(contents)

    with gmail_connection(password) as smtp:
        smtp.send_message(mail)


def save_request(contents, created):
    REQUESTS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{created:%Y-%m-%d_%H-%M-%S}_{uuid4().hex}.txt"
    target = REQUESTS_DIR / filename
    temporary = target.with_suffix(".tmp")

    try:
        with temporary.open("x", encoding="utf-8") as request_file:
            request_file.write(contents)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


class SiteHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, gmail_password="", google_mail=None, telegram=None,
                 setup_message=TELEGRAM_SETUP_MESSAGE, **kwargs):
        self.gmail_password = gmail_password
        self.google_mail = google_mail
        self.telegram = telegram
        self.setup_message = setup_message
        super().__init__(*args, **kwargs)

    def do_POST(self):
        if self.path != "/api/zayavki":
            self.reply(404)
            return

        if self.headers.get_content_type() != "application/json":
            self.reply(415)
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 16384:
                self.reply(413)
                return

            body = self.rfile.read(length)
            if len(body) != length:
                self.reply(400)
                return
            fields = json.loads(body)
            name = fields["name"].strip()
            phone = fields["phone"].strip()
            message = fields["message"].strip()
            name.encode("utf-8")
            message.encode("utf-8")
        except (AttributeError, KeyError, TypeError, ValueError):
            self.reply(400)
            return

        if not (
            1 <= len(name) <= 100
            and len(name.splitlines()) == 1
            and re.fullmatch(r"\+7[0-9]{10}", phone)
            and 1 <= len(message) <= 1500
        ):
            self.reply(400)
            return

        if not (self.telegram or self.google_mail or self.gmail_password):
            self.reply(503, self.setup_message)
            return

        created = datetime.now().astimezone()
        contents = request_contents(name, phone, message, created)
        try:
            if self.telegram:
                self.telegram.send(contents)
            elif self.google_mail:
                self.google_mail.send(contents)
            else:
                send_request(contents, created, self.gmail_password)
        except OSError as error:
            self.log_error("Could not deliver request (%s)", delivery_error_details(error))
            self.reply(502, delivery_error_message(error))
            return

        try:
            save_request(contents, created)
        except OSError as error:
            self.log_error("Could not save a copy of the sent request (%s)", type(error).__name__)

        self.reply(201)

    def reply(self, status, message=None):
        body = json.dumps({"message": message}, ensure_ascii=False).encode("utf-8") if message else b""
        self.send_response(status)
        self.send_header("Cache-Control", "no-store")
        if body:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)


def prepare_gmail(open_form):
    google_mail = None
    gmail_password = "".join(os.environ.get(PASSWORD_ENV, "").split())
    google_verified = False
    try:
        google_mail = gmail_webapp.load_google_mail() if gmail_webapp else None
        if not google_mail and not gmail_password and sys.stdin.isatty():
            if open_form and gmail_webapp:
                google_mail = gmail_webapp.configure_google_mail()
                google_verified = google_mail is not None
            else:
                prompt = f"Вставьте пароль приложения Gmail для {REQUEST_EMAIL} и нажмите Enter (ввод скрыт): "
                gmail_password = "".join(getpass(prompt).split())
    except (OSError, EOFError, KeyboardInterrupt):
        print("Не удалось завершить настройку Gmail. Запустите start-site.cmd --gmail для повторной попытки.", flush=True)

    if google_mail or gmail_password:
        print("Проверяем подключение к Gmail…", flush=True)
        try:
            if google_mail:
                if not google_verified:
                    google_mail.check()
            else:
                with gmail_connection(gmail_password):
                    pass
            print(f"Gmail подключён. Заявки будут отправляться на {REQUEST_EMAIL}.", flush=True)
        except OSError as error:
            print(f"{delivery_error_message(error)} [{delivery_error_details(error)}]", flush=True)
    else:
        print(MAIL_SETUP_MESSAGE, flush=True)
    return google_mail, gmail_password


def prepare_telegram(reconnect):
    delivery = None
    title = None
    try:
        if not reconnect:
            delivery = load_telegram()
        if delivery is None and sys.stdin.isatty():
            delivery, title = configure_telegram()
        if delivery:
            if title is None:
                print("Проверяем подключение к Telegram…", flush=True)
                title = delivery.check()
            print(f"Telegram подключён. Заявки будут приходить в канал «{title}».", flush=True)
        else:
            print(TELEGRAM_SETUP_MESSAGE, flush=True)
    except TelegramError as error:
        print(str(error), flush=True)
    except (OSError, EOFError, KeyboardInterrupt):
        print("Не удалось завершить настройку Telegram. Запустите start-site.cmd для повторной попытки.", flush=True)
    return delivery


if __name__ == "__main__":
    open_form = "--open-form" in sys.argv[1:]
    if "--gmail" in sys.argv[1:]:
        google_mail, gmail_password = prepare_gmail(open_form)
        handler = partial(SiteHandler, directory=str(SITE_DIR), google_mail=google_mail,
                          gmail_password=gmail_password, setup_message=MAIL_SETUP_MESSAGE)
    else:
        telegram = prepare_telegram("--connect-telegram" in sys.argv[1:])
        handler = partial(SiteHandler, directory=str(SITE_DIR), telegram=telegram)
    site_url = f"http://{HOST}:{PORT}/"
    form_url = site_url + "price.html"

    with ThreadingHTTPServer((HOST, PORT), handler) as server:
        try:
            print(f"Сайт: {site_url}", flush=True)
            print(f"Форма заявки: {form_url}", flush=True)
            if open_form:
                webbrowser.open(form_url)
            server.serve_forever()
        except KeyboardInterrupt:
            pass
