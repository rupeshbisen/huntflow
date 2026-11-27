from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    PROJECT_NAME: str = "HuntFlow"
    VERSION: str = "2.0.0"
    API_V1_STR: str = "/api/v1"
    APP_ENV: str = os.getenv("APP_ENV", "development")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "huntflow-secret-production-change-me")
    ACCESS_TOKEN_EXPIRE_HOURS: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_HOURS", "72"))

    # --- Email OTP Verification (Resend API) & Anti-Bot Protection ---
    RESEND_API_KEY: Optional[str] = os.getenv("RESEND_API_KEY", None)
    RESEND_FROM_EMAIL: str = os.getenv("RESEND_FROM_EMAIL", "HuntFlow AI <onboarding@resend.dev>")
    OTP_EXPIRE_MINUTES: int = int(os.getenv("OTP_EXPIRE_MINUTES", "10"))
    TURNSTILE_SITE_KEY: Optional[str] = os.getenv("TURNSTILE_SITE_KEY", None)
    TURNSTILE_SECRET_KEY: Optional[str] = os.getenv("TURNSTILE_SECRET_KEY", None)
    
    # Database (PostgreSQL with native pgvector)
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "postgresql+asyncpg://postgres:postgres@localhost:5432/huntflow"
    )
    SYNC_DATABASE_URL: str = os.getenv(
        "SYNC_DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/huntflow"
    )
    
    # --- Universal Multi-LLM Provider Configuration ---
    # Options: "auto" | "gemini" | "openai" | "claude" | "custom" | "builtin"
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "auto")
    
    # 1. Google Gemini
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY", None)
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    
    # 2. OpenAI
    OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY", None)
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    
    # 3. Anthropic Claude
    CLAUDE_API_KEY: Optional[str] = os.getenv("CLAUDE_API_KEY", None)
    CLAUDE_MODEL: str = os.getenv("CLAUDE_MODEL", "claude-3-5-sonnet-20241022")
    
    # 4. Custom / Private / Self-Hosted LLM (Ollama, vLLM, Groq, DeepSeek, LocalAI)
    CUSTOM_LLM_BASE_URL: Optional[str] = os.getenv("CUSTOM_LLM_BASE_URL", None)
    CUSTOM_LLM_API_KEY: Optional[str] = os.getenv("CUSTOM_LLM_API_KEY", "custom-key")
    CUSTOM_LLM_MODEL: str = os.getenv("CUSTOM_LLM_MODEL", "llama3.1")
    
    # Vector Embedding Settings
    EMBEDDING_PROVIDER: str = os.getenv("EMBEDDING_PROVIDER", "auto")
    EMBEDDING_DIM: int = 768
    
    # Automation & Browser Engine
    PLAYWRIGHT_HEADLESS: bool = os.getenv("PLAYWRIGHT_HEADLESS", "true").lower() == "true"
    AUTO_APPLY_REVIEW_MODE: bool = os.getenv("AUTO_APPLY_REVIEW_MODE", "false").lower() == "true"
    COOLDOWN_DELAY_SECONDS: int = int(os.getenv("COOLDOWN_DELAY_SECONDS", "4"))
    
    # --- 24/7 Autonomous Cloud Scheduler Daemon Settings ---
    # Set to true for 100% headless zero-touch operation on cloud servers
    CLOUD_AUTONOMOUS_MODE: bool = os.getenv("CLOUD_AUTONOMOUS_MODE", "true").lower() == "true"
    AUTONOMOUS_INTERVAL_HOURS: int = int(os.getenv("AUTONOMOUS_INTERVAL_HOURS", "6"))
    AUTONOMOUS_MIN_MATCH_SCORE: float = float(os.getenv("AUTONOMOUS_MIN_MATCH_SCORE", "80.0"))
    AUTONOMOUS_MAX_APPLY_PER_CYCLE: int = int(os.getenv("AUTONOMOUS_MAX_APPLY_PER_CYCLE", "5"))
    NOTIFICATION_WEBHOOK_URL: Optional[str] = os.getenv("NOTIFICATION_WEBHOOK_URL", None)

    class Config:
        case_sensitive = True
        env_file = ".env"

settings = Settings()
