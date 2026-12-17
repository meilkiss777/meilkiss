# -*- coding: utf-8 -*-
"""로컬 설정·내보내기 저장. 모든 파일은 이 프로그램 폴더 안에만 생긴다."""
import json
import os
import re
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config.json"
EXPORT_DIR = BASE_DIR / "exports"

DEFAULT_CONFIG = {
    "provider": "none",
    "model": "",
    "api_key": "",
    "brand": {
        "name": "",
        "contact": "",
        "link": "",
        "shipping": "무료배송 (제주·도서산간 4,000원 별도)",
    },
    "custom_banned": [],
}


def _merge(base, patch):
    out = dict(base)
    for k, v in (patch or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load():
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if CONFIG_PATH.exists():
        try:
            cfg = _merge(cfg, json.loads(CONFIG_PATH.read_text("utf-8")))
        except (json.JSONDecodeError, OSError):
            pass
    cfg["provider"] = cfg.get("provider") or "none"
    if cfg["provider"] not in ("none", "openai", "gemini"):
        cfg["provider"] = "none"
    return cfg


def save(patch):
    cfg = _merge(load(), patch or {})
    if patch and "api_key" in patch and patch["api_key"] == "":
        cfg["api_key"] = ""  # 빈 값은 '키 삭제'로 처리
    tmp = CONFIG_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), "utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(CONFIG_PATH)
    return cfg


def mask_key(key):
    if not key:
        return ""
    if len(key) <= 8:
        return "****"
    return key[:4] + "…" + key[-4:]


def public_config():
    cfg = load()
    return {
        "provider": cfg.get("provider", "none"),
        "model": cfg.get("model", ""),
        "has_key": bool(cfg.get("api_key")),
        "key_masked": mask_key(cfg.get("api_key", "")),
        "brand": cfg.get("brand", {}),
        "custom_banned": cfg.get("custom_banned", []),
        "config_path": str(CONFIG_PATH),
    }


def ai_config():
    cfg = load()
    if cfg.get("provider") in ("openai", "gemini") and cfg.get("api_key"):
        return {"provider": cfg["provider"], "api_key": cfg["api_key"],
                "model": cfg.get("model") or ""}
    return None


def _slug(text):
    text = re.sub(r"[^\w가-힣\-]+", "-", text or "output").strip("-")
    return text[:40] or "output"


def save_export(title, blocks):
    EXPORT_DIR.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    path = EXPORT_DIR / f"{stamp}_{_slug(title)}.md"
    lines = [f"# {title}", "", f"저장 시각: {time.strftime('%Y-%m-%d %H:%M')}", ""]
    for b in blocks:
        lines.append(f"## {b.get('label') or b.get('title') or '문구'}")
        if b.get("title") and b.get("title") != b.get("label"):
            lines.append(f"**제목**: {b['title']}")
            lines.append("")
        lines.append(b.get("body", ""))
        lines.append("")
        lines.append("---")
    path.write_text("\n".join(lines), "utf-8")
    return {"path": str(path), "name": path.name}
