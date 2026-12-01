"""Cấu hình chung. Mọi khóa bí mật (PIN, API key) đọc từ Streamlit Secrets hoặc biến môi trường."""
import os

import streamlit as st

CF_MODEL = "@cf/meta/llama-3.2-11b-vision-instruct"
MAX_IMAGE_MB = 10
SPAM_RETENTION_DAYS = 7

DEFAULT_LAT = 10.9570
DEFAULT_LNG = 106.8427

# Khu vực phục vụ (lat_min, lat_max, lng_min, lng_max)
SERVICE_BOUNDS = (10.80, 11.10, 106.70, 107.10)


def get_setting(name: str, default: str = "") -> str:
    try:
        value = st.secrets.get(name)
        if value:
            return str(value)
    except Exception:
        pass
    return os.getenv(name, default)


SUPABASE_URL = get_setting("SUPABASE_URL").rstrip("/")
SUPABASE_SERVICE_ROLE_KEY = get_setting("SUPABASE_SERVICE_ROLE_KEY").strip()
SUPABASE_SECRET_KEY = get_setting("SUPABASE_SECRET_KEY").strip()
SUPABASE_PUBLIC_KEY = get_setting("SUPABASE_KEY").strip()
SUPABASE_KEY = SUPABASE_SERVICE_ROLE_KEY or SUPABASE_SECRET_KEY or SUPABASE_PUBLIC_KEY
SUPABASE_BUCKET = get_setting("SUPABASE_BUCKET", "urban-greeneye")

CF_ACCOUNT_ID = get_setting("CLOUDFLARE_ACCOUNT_ID")
CF_AUTH_TOKEN = get_setting("CLOUDFLARE_AUTH_TOKEN") or get_setting("CLOUDFLARE_API_TOKEN")
