from app.database import engine
from sqlalchemy import text
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_table():
    """
    Create 'school_data_caches' table.
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("COMMIT"))
            
            # Check if table exists
            try:
                conn.execute(text("SELECT 1 FROM school_data_caches LIMIT 1"))
                logger.info("Table 'school_data_caches' already exists.")
                return
            except Exception:
                pass
            
            # Create Table
            # Note: We use basic SQL fitting for SQLite/Postgres hybrid (IF NOT EXISTS)
            # But specific types like JSON might vary. 
            # SQLAlchemy Base.metadata.create_all(engine) is better if we can import the model.
            pass

    except Exception as e:
        logger.error(f"Error checking table: {e}")

    # Raw SQL Creation for strict control
    try:
        from app.database import engine
        
        # Check dialect
        dialect = engine.dialect.name
        logger.info(f"Dialect: {dialect}")
        
        sql = ""
        if dialect == "postgresql":
            sql = """
            CREATE TABLE IF NOT EXISTS school_data_caches (
                id SERIAL PRIMARY KEY,
                school_code VARCHAR(20) NOT NULL,
                category VARCHAR(50) NOT NULL,
                raw_json JSON,
                is_manually_edited BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                CONSTRAINT school_data_caches_school_code_fkey FOREIGN KEY (school_code) REFERENCES cached_schools (standard_code) ON DELETE CASCADE
            );
            """
        else:
             # SQLite fallback
             sql = """
            CREATE TABLE IF NOT EXISTS school_data_caches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                school_code VARCHAR(20) NOT NULL,
                category VARCHAR(50) NOT NULL,
                raw_json TEXT,
                is_manually_edited BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (school_code) REFERENCES cached_schools (standard_code) ON DELETE CASCADE
            );
            """
        
        if sql:
            with engine.connect() as conn:
                conn.execute(text("COMMIT"))
                conn.execute(text(sql))
                conn.execute(text("COMMIT"))
                logger.info(f"Table 'school_data_caches' created ({dialect}).")
            
    except Exception as e:
        logger.error(f"Failed to create table (Raw SQL): {e}")

if __name__ == "__main__":
    create_table()
