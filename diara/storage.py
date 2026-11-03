import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'

def now():
    return datetime.now(timezone.utc).isoformat()

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

def read(path, default=None):
    path = Path(path)
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default

def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)

def config():
    return read(ROOT / 'config.json')

def envelope(**kwargs):
    return {'schema_version': '1.0', 'proyecto_id': 'limoncito', 'modo': 'real', 'generado_en': now(), **kwargs}

def validate(kind, value):
    from jsonschema import Draft202012Validator, FormatChecker
    schema = read(ROOT / 'schemas' / (kind + '.json'))
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(value)

def save_valid(kind, path, value):
    validate(kind, value)
    write(path, value)
