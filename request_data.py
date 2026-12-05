import json
import re
from datetime import datetime


MAX_REQUEST_BYTES = 16384


def parse_request(body):
    try:
        fields = json.loads(body)
        name = fields["name"].strip()
        phone = fields["phone"].strip()
        message = fields["message"].strip()
        name.encode("utf-8")
        message.encode("utf-8")
    except (AttributeError, KeyError, TypeError, ValueError):
        raise ValueError("Invalid request fields") from None

    if not (
        1 <= len(name) <= 100
        and len(name.splitlines()) == 1
        and re.fullmatch(r"\+7[0-9]{10}", phone)
        and 1 <= len(message) <= 1500
    ):
        raise ValueError("Invalid request fields")

    created = datetime.now().astimezone()
    contents = (
        f"Дата: {created.isoformat(timespec='seconds')}\n"
        f"Имя: {name}\n"
        f"Телефон: {phone}\n\n"
        f"Заявка:\n{message}\n"
    )
    return contents, created
