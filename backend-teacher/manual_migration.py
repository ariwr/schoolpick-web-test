
import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from app.database import engine
from sqlalchemy import text

print("Starting Manual Migration...")

try:
    with engine.connect() as conn:
        print("Connected to DB.")
        # Attempt data definition update
        conn.execute(text("ALTER TABLE school_configurations ADD COLUMN IF NOT EXISTS class_counts TEXT"))
        conn.commit()
        print("Migration Success: class_counts column added (if acceptable).")
except Exception as e:
    print(f"Migration Failed: {e}")
