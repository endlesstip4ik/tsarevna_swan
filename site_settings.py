import json
import tempfile
from hashlib import sha256
from pathlib import Path


SITE_DIRECTORY = Path(__file__).resolve().parent
SITE_ID = sha256(str(SITE_DIRECTORY).casefold().encode()).hexdigest()[:16]
SETTINGS_DIRECTORY = Path.home() / ".carevna" / SITE_ID


def read_json_settings(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def write_settings(path, settings):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, encoding="utf-8", mode="w", delete=False) as file:
            temp = Path(file.name)
            json.dump(settings, file)
        temp.replace(path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
