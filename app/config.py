from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="APP_",
    )

    app_name: str = "approval-service"
    debug: bool = False

    database_url: str = "postgresql://postgres:postgres@localhost:5432/approval_service"
    database_echo: bool = False

    # For tests, override with sqlite
    test_database_url: str = "sqlite+aiosqlite:///./test.db"

    # Auth stub header names
    auth_user_header: str = "X-User-Id"
    auth_roles_header: str = "X-User-Roles"


settings = Settings()
