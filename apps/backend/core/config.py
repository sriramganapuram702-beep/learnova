import os
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[3]
load_dotenv(ROOT_DIR / ".env.local")
load_dotenv(ROOT_DIR / ".env")


class Settings:
    def __init__(self) -> None:
        self.APP_NAME: str = "Learnova"
        self.APP_URL: str = os.getenv("APP_URL", "http://localhost:3000").rstrip("/")
        self.DATABASE_URL: str = os.getenv("DATABASE_URL") or os.getenv("DATABASE_URL_UNPOOLED") or ""
        self.AUTH_SECRET: str = os.getenv("AUTH_SECRET", "")
        self.JWT_SECRET: str = os.getenv("JWT_SECRET") or self.AUTH_SECRET
        self.ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
        self.REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "30"))
        self.COOKIE_SECURE: bool = os.getenv("VERCEL", "") == "1" or self.APP_URL.startswith("https://")

        # AI Config (configurable provider)
        self.AI_PROVIDER: str = os.getenv("AI_PROVIDER", "gemini")
        self.GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
        self.OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
        self.AI_GATEWAY_API_KEY: str = os.getenv("AI_GATEWAY_API_KEY", "")
        self.AI_CHAT_MODEL: str = os.getenv("AI_CHAT_MODEL", "gemini-3.5-flash-lite")
        self.AI_EMBEDDING_MODEL: str = os.getenv("AI_EMBEDDING_MODEL", "gemini-embedding-001")
        self.AI_EMBEDDING_DIM: int = int(os.getenv("AI_EMBEDDING_DIM", "768"))

        # Email Config
        self.EMAIL_PROVIDER: str = os.getenv("EMAIL_PROVIDER", "smtp")
        self.SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
        self.SMTP_PORT: int = int(os.getenv("SMTP_PORT", "465"))
        self.SMTP_USER: str = os.getenv("SMTP_USER", "")
        self.SMTP_PASS: str = os.getenv("SMTP_PASS", "")
        self.SMTP_FROM: str = os.getenv("SMTP_FROM", self.SMTP_USER or "Learnova <noreply@learnova.app>")
        self.RESEND_API_KEY: str = os.getenv("RESEND_API_KEY", "")

        # Storage Config
        self.BLOB_READ_WRITE_TOKEN: str = os.getenv("BLOB_READ_WRITE_TOKEN", "")
        self.MAX_UPLOAD_BYTES: int = int(os.getenv("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))

        # Compiler Sandbox Config
        self.COMPILER_PROVIDER: str = os.getenv("COMPILER_PROVIDER", "judge0")
        self.JUDGE0_API_URL: str = os.getenv("JUDGE0_API_URL", "https://ce.judge0.com").rstrip("/")
        self.JUDGE0_API_KEY: str = os.getenv("JUDGE0_API_KEY", "")


@lru_cache
def get_settings() -> Settings:
    return Settings()
