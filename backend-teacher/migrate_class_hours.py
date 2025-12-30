from app.database import engine, SessionLocal
from sqlalchemy import text
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def add_column():
    """
    Add 'class_hours_data' column to 'cached_schools' table if it doesn't exist.
    """
    # SQLite/Postgres syntax difference check?
    # User is on Windows, likely using PostgreSQL based on `psycopg2` in logs/code?
    # Or SQLite?
    # Looking at `app/config.py` or connection string would confirm.
    # But usually `ALTER TABLE ... ADD COLUMN ...` is standard.
    # For JSON type:
    # Postgres: JSON or JSONB
    # SQLite: TEXT (SQLAlchemy handles JSON serialization)
    
    # Let's try flexible approach.
    try:
        with engine.connect() as conn:
            conn.execute(text("COMMIT")) # Ensure no transaction is active (for some DBs)
            
            # Check if column exists (Naive approach: Try selecting it)
            try:
                conn.execute(text("SELECT class_hours_data FROM cached_schools LIMIT 1"))
                logger.info("Column 'class_hours_data' already exists.")
                return
            except Exception:
                logger.info("Column 'class_hours_data' missing. Adding it...")
                pass
            
            # Add column
            # Check dialect
            dialect = engine.dialect.name
            type_str = "JSON" if dialect == "postgresql" else "TEXT" # Fallback for SQLite
            
            try:
                conn.execute(text(f"ALTER TABLE cached_schools ADD COLUMN class_hours_data {type_str}"))
                conn.commit()
                logger.info("Successfully added 'class_hours_data' column.")
            except Exception as e:
                logger.error(f"Failed to add column: {e}")
                
    except Exception as e:
        logger.error(f"Migration error: {e}")

if __name__ == "__main__":
    add_column()
