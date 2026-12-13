"""Application configuration for ROADMIND AI."""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ROADMIND AI"
    app_version: str = "1.0.0"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    data_dir: str = str(BASE_DIR / "data")
    nhai_source_dir: str = str(BASE_DIR / "data" / "nhai-source")
    database_url: str = ""
    seed_database_path: str = ""
    free_tier_demo_mode: bool = False
    render: bool = False
    max_upload_size_mb: int = 50
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000"
    log_level: str = "INFO"

    @property
    def data_path(self) -> Path:
        p = Path(self.data_dir)
        if not p.is_absolute():
            p = (BASE_DIR / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def nhai_source_path(self) -> Path:
        p = Path(self.nhai_source_dir)
        if not p.is_absolute():
            p = (BASE_DIR / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def extracted_path(self) -> Path:
        p = self.data_path / "extracted"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def uploads_path(self) -> Path:
        p = self.data_path / "uploads"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def reports_path(self) -> Path:
        p = self.data_path / "reports"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def page_images_path(self) -> Path:
        p = self.data_path / "page_images"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def effective_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        db_file = self.data_path / "roadmind.db"
        return f"sqlite:///{db_file.as_posix()}"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_free_tier_demo(self) -> bool:
        return bool(self.free_tier_demo_mode or self.render or str(self.data_dir).startswith("/tmp"))


settings = Settings()
