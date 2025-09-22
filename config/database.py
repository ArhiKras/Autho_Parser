"""
Конфигурация базы данных.
"""

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from .settings import DATABASE_CONFIG

# Создание движка базы данных
engine = create_engine(
    f"sqlite:///{DATABASE_CONFIG['db_path']}",
    echo=DATABASE_CONFIG['echo']
)

# Создание фабрики сессий
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Базовый класс для моделей
Base = declarative_base()

# Зависимость для получения сессии базы данных
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
