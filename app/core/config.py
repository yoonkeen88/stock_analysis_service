"""
Application configuration settings
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # API Settings
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Stock Analysis Service"
    VERSION: str = "1.0.0"
    
    # Database
    DATABASE_URL: Optional[str] = "sqlite:///./stock_analysis.db"
    
    # Security
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # External APIs
    YFINANCE_ENABLED: bool = True

    # Toss Securities Open API (read-only portfolio lookup)
    # Leave client id/secret empty to disable the portfolio feature.
    TOSS_CLIENT_ID: Optional[str] = None
    TOSS_CLIENT_SECRET: Optional[str] = None
    TOSS_ACCOUNT_SEQ: Optional[int] = None  # default: first BROKERAGE account
    TOSS_BASE_URL: str = "https://openapi.tossinvest.com"
    TOSS_CACHE_SECONDS: int = 30
    # Access token required to read /portfolio. If unset, /portfolio is only
    # reachable directly from this machine (loopback, no proxy headers).
    PORTFOLIO_ACCESS_TOKEN: Optional[str] = None

    # ML Models
    ML_MODEL_PATH: str = "./models"
    
    # CORS
    BACKEND_CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

