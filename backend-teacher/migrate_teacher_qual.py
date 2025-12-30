from app.database import engine, SessionLocal
from sqlalchemy import text
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def add_column():
    """
    Add 'teacher_qualification_data' column to 'cached_schools' table.
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("COMMIT")) 
            
            try:
                conn.execute(text("SELECT teacher_qualification_data FROM cached_schools LIMIT 1"))
                logger.info("Column 'teacher_qualification_data' already exists.")
                return
            except Exception:
                logger.info("Column 'teacher_qualification_data' missing. Adding it...")
                pass
            
            dialect = engine.dialect.name
            type_str = "JSON" if dialect == "postgresql" else "TEXT"
            
            try:
                conn.execute(text(f"ALTER TABLE cached_schools ADD COLUMN teacher_qualification_data {type_str}"))
                conn.commit()
                logger.info("Successfully added 'teacher_qualification_data' column.")
            except Exception as e:
                logger.error(f"Failed to add column: {e}")
                
    except Exception as e:
        logger.error(f"Migration error: {e}")

if __name__ == "__main__":
    add_column()
