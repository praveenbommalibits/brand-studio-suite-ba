from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite+aiosqlite:///./brand_studio.db"
    redis_url: str = "redis://localhost:6379/0"

    anthropic_api_key: str = ""
    photoroom_api_key: str = ""
    bannerbear_api_key: str = ""
    bannerbear_template_ig_feed: str = ""
    bannerbear_template_ig_story: str = ""
    bannerbear_template_linkedin: str = ""
    ideogram_api_key: str = ""

    storage_backend: str = "local"
    storage_local_dir: str = "./storage"
    s3_bucket: str = ""
    s3_region: str = ""

    allowed_origins: str = "http://localhost:5173"

    qa_auto_approve_threshold: int = 85
    qa_reject_threshold: int = 70
    max_concurrent_tasks: int = 5
    default_retry_attempts: int = 2
    max_job_cost_cents: int = 10000

    use_mocks: bool = True

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
