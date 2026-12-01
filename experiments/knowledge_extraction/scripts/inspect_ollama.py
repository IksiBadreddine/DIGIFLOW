from __future__ import annotations

import json
import platform
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def get(url: str):
    with urllib.request.urlopen(url, timeout=5) as r:
        return json.load(r)


def main() -> None:
    data = {"platform": platform.platform(), "machine": platform.machine(), "python": platform.python_version()}
    try:
        data["ollama_version"] = get("http://127.0.0.1:11434/api/version").get("version")
        tags = get("http://127.0.0.1:11434/api/tags").get("models", [])
        data["models"] = [
            {k: m.get(k) for k in ("name", "digest", "size", "details")}
            for m in tags
            if not m.get("name", "").endswith(":cloud")
        ]
        data["cloud_models_excluded"] = [m.get("name") for m in tags if m.get("name", "").endswith(":cloud")]
        data["local_endpoint"] = True
    except Exception as exc:
        data["local_endpoint"] = False
        data["error"] = f"{type(exc).__name__}: {exc}"
    try:
        hardware = subprocess.check_output(["system_profiler", "SPHardwareDataType"], text=True, timeout=10)
        data["hardware"] = "\n".join(
            line
            for line in hardware.splitlines()
            if not any(secret in line.lower() for secret in ("serial number", "hardware uuid", "udid"))
        )
    except Exception:
        data["hardware"] = "unavailable"
    out = ROOT / "environment.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(out)


if __name__ == "__main__":
    main()
