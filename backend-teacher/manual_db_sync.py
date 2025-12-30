from app.database import engine, Base
from app.models.existing_db import Teacher
from app.models.school_cache import SchoolCache
from sqlalchemy import text
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def sync_db():
    try:
        logger.info("Starting manual DB sync...")
        
        # Create new tables
        logger.info("Creating 'cached_schools' table if not exists...")
        SchoolCache.__table__.create(bind=engine, checkfirst=True)
        
        # Add column to existing table (teachers)
        # Check if 'school_code' exists
        with engine.connect() as conn:
            # Check for PostgreSQL
            result = conn.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name='teachers' AND column_name='school_code'"))
            if not result.fetchone():
                logger.info("Adding 'school_code' column to 'teachers' table...")
                conn.execute(text("ALTER TABLE teachers ADD COLUMN school_code VARCHAR(20) REFERENCES cached_schools(standard_code)"))
                conn.commit()
            else:
                logger.info("'school_code' column already exists.")

        logger.info("DB Sync Complete!")
    except Exception as e:
        logger.error(f"DB Sync Failed: {e}")

if __name__ == "__main__":
    sync_db()
