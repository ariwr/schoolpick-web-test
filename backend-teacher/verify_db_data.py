import sys
import os
import json

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal
from app.models.school_data import SchoolDataCache
from app.models.school_cache import SchoolCache
from sqlalchemy import desc

def verify_data():
    db = SessionLocal()
    try:
        print("=== Checking SchoolDataCache (Smart Cache) ===")
        # Get latest 5 entries from SchoolDataCache
        caches = db.query(SchoolDataCache).order_by(desc(SchoolDataCache.updated_at)).limit(5).all()
        
        if not caches:
            print("No data found in SchoolDataCache.")
        else:
            for c in caches:
                data_preview = str(c.raw_json)[:100] + "..." if c.raw_json else "None"
                print(f"[{c.updated_at}] School: {c.school_code} | Cat: {c.category} | Manual: {c.is_manually_edited}")
                print(f"   Data: {data_preview}")
                print("-" * 50)

        print("\n=== Checking CachedSchools (Basic Info) ===")
        # Count total
        count = db.query(SchoolCache).count()
        print(f"Total Schools in DB: {count}")
        
        # Get latest 5 schools
        schools = db.query(SchoolCache).limit(5).all()
        if not schools:
             print("No data found in CachedSchools.")
        else:
            for s in schools:
                print(f"School: {s.name} ({s.standard_code}) | Address: {s.address}")
                
    except Exception as e:
        print(f"Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    verify_data()
