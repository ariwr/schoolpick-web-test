import sys
import os
import asyncio
import logging
from typing import List, Dict

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal
from app.services.school_api_service import SchoolApiService
from app.models.school_cache import SchoolCache
from app.models.school_data import SchoolDataCategory, SchoolDataCache

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
CONCURRENCY_LIMIT = 5 # Reduced from 20 to prevent DB connection lost (psycopg2.OperationalError)
TOTAL_EXPECTED = 2400 
PAGE_SIZE = 1000 

# ...

        async def process_school(school_item):
            # Mapping Keys (Same logic as Debug Script)
            code = school_item.get("SD_SCHUL_CODE") or school_item.get("SCHUL_CODE")
            name = school_item.get("SCHUL_NM") or school_item.get("L_SCHUL_NM")
            kind = "04"
            
            if not code: return
            
            async with sem:
                for cat, fetch_func in categories:
                    try:
                        # Create Fresh Session per Task to avoid connection sharing issues
                        local_db = SessionLocal()
                        try:
                            # Skip if data exists and is fresh? 
                            # For bulk sync, we might want to skip if exists to save API calls on re-run.
                            # But let's rely on get_or_fetch's staleness logic (30 days).
                            
                            await service.get_or_fetch_data(
                                local_db,
                                str(code),
                                cat,
                                fetch_func,
                                school_name=name,
                                school_kind_code=kind
                            )
                        finally:
                            local_db.close()
                            
                    except Exception as e:
                        # Log but don't crash
                        pass 
                        # logger.warning(f"[SKIP] {name} ({cat.value}): {e}")

        # Create Tasks
        tasks = [process_school(s) for s in all_schools]
        
        # Progress Tracking
        total_tasks = len(tasks)
        print(f"  Queuing {total_tasks} schools for detail sync...")
        
        # Split into chunks to show progress?
        # asyncio.gather returns when ALL are done.
        # Use as_completed for progress bar effect?
        
        completed = 0
        from tqdm.asyncio import tqdm
        
        # execute
        for f in tqdm.as_completed(tasks, total=total_tasks):
            await f
            completed += 1
            
        print("\n[SUCCESS] Bulk Sync Complete!")
        
    except Exception as e:
        print(f"[FATAL] Sync Failed: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    # Check dependencies
    try:
        import tqdm
    except ImportError:
        print("Installing tqdm for progress bar...")
        os.system("pip install tqdm")
        
    asyncio.run(sync_all_high_schools())
