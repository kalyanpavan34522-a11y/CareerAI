import os

class Config:
    """Base application configuration."""
    SECRET_KEY = os.environ.get(
        "CAREERAI_SECRET_KEY",
        "careerai-development-key-change-before-deployment"
    )
    DATABASE = os.environ.get("CAREERAI_DATABASE", "careerai.db")
    DATABASE_BACKEND = os.environ.get("CAREERAI_DATABASE_BACKEND", "auto").strip().lower()

    # Supabase database & storage configuration
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
    SUPABASE_SECRET_KEY = (
        os.environ.get("SUPABASE_SECRET_KEY", "").strip()
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        or os.environ.get("SUPABASE_KEY", "").strip()
    )

    # Google OAuth 2.0 / OpenID Connect credentials
    GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
    GOOGLE_DISCOVERY_URL = "https://accounts.google.com/.well-known/openid-configuration"

    # Admin access configuration
    CAREERAI_ADMIN_EMAILS = os.environ.get("CAREERAI_ADMIN_EMAILS", "").strip()
