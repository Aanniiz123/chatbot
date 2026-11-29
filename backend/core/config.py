import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    def __init__(self) -> None:
        self.DATABASE_URL = os.getenv("DATABASE_URL")
        if not self.DATABASE_URL:
            raise RuntimeError(
                "DATABASE_URL is missing. Add the PostgreSQL URL to backend/.env."
            )
        self.GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        self.GROQ_API_KEY = os.getenv("GROQ_API_KEY")

        if not self.GROQ_API_KEY:
            raise RuntimeError(
                "GROQ_API_KEY is missing. Add it to backend/.env."
            )


settings = Settings()