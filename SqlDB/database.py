from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from config import Config

def get_database_url(): 
    config = Config.from_env()
    return f'postgresql://{config.postgres_user}:{config.postgres_password}@{config.postgres_host}:{config.postgres_port}/{config.postgres_db}'

engine = create_engine(get_database_url())

def get_db():
    db = Session(engine)
    try:
        yield db
    finally:
        db.close()