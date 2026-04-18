from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "O2C ERP Simulator"
    database_url: str = "sqlite:///./o2c.db"
    redis_url: str = "redis://localhost:6379/0"
    tax_type: str = "intra_state"  # intra_state => CGST+SGST, inter_state => IGST
    cgst_rate: float = 0.09
    sgst_rate: float = 0.09
    igst_rate: float = 0.18

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
