from pydantic import BaseModel

class Settings(BaseModel):
    POSTGRES_URL: str = "postgresql://postgres@localhost:5432/postgres"
    MONGO_URL: str = "mongodb://localhost:27017"
    MONGO_DB_NAME: str = "mydatabase"
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_API_KEY: str = None
    SECRET_KEY: str = "supersecretkey"
    ALGORITHM: str = "HS256"
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "admin"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    

settings = Settings()