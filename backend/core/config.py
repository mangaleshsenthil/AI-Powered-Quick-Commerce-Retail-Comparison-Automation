from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Retail Product Comparison Assistant"
    database_url: str = Field(default="sqlite:///./data/results.sqlite3")
    ollama_base_url: str = Field(default="http://localhost:11434")
    ollama_model: str = Field(default="qwen2.5:7b-instruct")
    allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    crawl_retailers: list[str] = Field(default_factory=lambda: ["Blinkit", "BigBasket", "DMart", "Zepto"])

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def sqlite_path(self) -> Path:
        if self.database_url.startswith("sqlite:///"):
            return Path(self.database_url.replace("sqlite:///", "", 1))
        return Path("data/results.sqlite3")


@lru_cache
def get_settings() -> Settings:
    return Settings()
