"""Only create a new local .env from the running CLI project."""

import json
import os
import secrets
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
cli = root / "node_modules/.bin" / ("supabase.cmd" if os.name == "nt" else "supabase")
info = json.loads(subprocess.check_output([str(cli), "status", "-o", "json"], cwd=root))
assert info["API_URL"] == "http://127.0.0.1:54321"
settings = dict(
    SUPABASE_PUBLISHABLE_KEY=info["ANON_KEY"],
    SUPABASE_SECRET_KEY=info["SERVICE_ROLE_KEY"],
    VITE_SUPABASE_PUBLISHABLE_KEY=info["ANON_KEY"],
    DEMO_PASSWORD=secrets.token_urlsafe(15),
)
with (root / ".env").open("x", encoding="utf8") as dest:
    for line in (root / ".env.example").read_text().splitlines():
        key, value = line.split("=", 1)
        dest.write(f"{key}={settings.get(key, value)}\n")
print("로컬 .env 생성 완료. DEMO_PASSWORD를 확인하세요.")
