import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base

# Production ortamları için (Coolify gibi) ortam değişkeninden DATABASE_URL'yi al.
# Eğer ortam değişkeni yoksa, lokal docker-compose için varsayılan değerleri kullan.
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://user:password@postgres/python_editor_db")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
