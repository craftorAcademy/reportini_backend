from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = ""
    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7
    VERIFICATION_CODE_EXPIRE_MINUTES: int = 15

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    EMAIL_PROVIDER: str = "smtp"
    RESEND_API_KEY: str = ""
    RESEND_FROM: str = ""
    BREVO_API_KEY: str = ""
    BREVO_FROM: str = ""
    BREVO_FROM_NAME: str = "Reportini"
    ENV: str = "dev"

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
