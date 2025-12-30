from app.database import engine
from sqlalchemy import inspect
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def inspect_db():
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    logger.info(f"Tables: {tables}")
    
    if "cached_schools" in tables:
        cols = inspector.get_columns("cached_schools")
        logger.info(f"Columns for 'cached_schools':")
        for c in cols:
            logger.info(f" - {c['name']} ({c['type']})")
    else:
        logger.error("'cached_schools' table NOT found!")

if __name__ == "__main__":
    inspect_db()
