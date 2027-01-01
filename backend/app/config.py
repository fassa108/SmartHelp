"""
Configuration centralisée — toutes les variables d'environnement du projet.
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic import field_validator
from pydantic_settings import BaseSettings
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    # Serveur
    APP_NAME: str = "Support Ticket Assistant"
    DEBUG: bool = False
    PORT: int = 8000
    
    # Fichiers
    MAX_FILE_SIZE_MB: int = 50
    
    # Modèles IA (hébergés chez Groq)
    WHISPER_MODEL: str = "whisper-large-v3-turbo"
    VISION_MODEL: str = "qwen/qwen3.8-27b"
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    
    # RAG 
    FAQ_PATH: str = str(BASE_DIR / "data" / "faq.txt")
    TOP_K_RESULTS: int = 1

    # Base de données PostgreSQL (sans elle, les réclamations ne sont pas enregistrées)
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug_mode(cls, value):
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"release", "production", "prod"}:
                return False
            if normalized in {"development", "dev"}:
                return True
        return value
    
    # Types MIME autorisés
    ALLOWED_AUDIO_TYPES: set = {"audio/mpeg", "audio/wav", "audio/wave", "audio/webm", "audio/x-wav"}
    ALLOWED_IMAGE_TYPES: set = {"image/png", "image/jpeg", "image/jpg", "image/bmp", "image/webp"}
    
    @property
    def ALLOWED_CONTENT_TYPES(self) -> set:
        return self.ALLOWED_AUDIO_TYPES | self.ALLOWED_IMAGE_TYPES
    
    @property
    def MAX_FILE_SIZE_BYTES(self) -> int:
        return self.MAX_FILE_SIZE_MB * 1024 * 1024
    
    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
