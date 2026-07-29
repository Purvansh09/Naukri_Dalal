from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Anthropic
    anthropic_api_key: str

    # Supabase
    supabase_url: str
    supabase_service_key: str

    # Apify
    apify_api_token: str

    # Google OAuth
    google_client_id: str
    google_client_secret: str

    # Razorpay (optional — leave blank while skipping payments)
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""

    # App
    app_env: str = "development"
    app_url: str = "http://localhost:8000"

    model_config = {"env_file": ".env", "case_sensitive": False}


settings = Settings()
