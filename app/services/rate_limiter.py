from time import time

from pathlib import Path
from app.database import get_redis

LUA_SCRIPT_PATH = Path(__file__).resolve().parent / "lua" / "rate_limiter.lua"
LUA_SCRIPT_CODE = LUA_SCRIPT_PATH.read_text('utf-8')