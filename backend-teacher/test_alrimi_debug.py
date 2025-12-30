import sys
import os
import asyncio
import logging

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal
from app.services.school_api_service import SchoolApiService
from app.models.school_data import SchoolDataCategory
from app.models.school_cache import SchoolCache
from sqlalchemy import text

# Configure Logging (Disable SQL noise)
logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

async def debug_school_api():
    print("=== Starting School API Debug (Clean Mode) ===")
    
    # 1. Check API Key
    service = SchoolApiService()
    if not service.api_key:
        print("[ERROR] API Key is MISSING in environment variables!")
        return
    print(f"[INFO] API Key loaded: {service.api_key[:5]}...")

    # 2. Test School Search (Basic Info)
    print("\n--- Testing Search (Basic Info) ---")
    search_query = "하나고등학교"
    print(f"Searching for: {search_query}")
    
    try:
        # Pass correct kind code
        results = await service.get_school_basic_info(school_name=search_query, school_kind_code="04")
        
        if results:
            print(f"[SUCCESS] Received {len(results)} items from API.")
            
            target_school = None
            for school in results:
                s_name = school.get("SCHUL_NM") or school.get("L_SCHUL_NM")
                if s_name and search_query in s_name:
                    target_school = school
                    print(f"[MATCH] Found: {s_name}")
                    break
            
            if not target_school:
                print(f"[WARN] Could not find '{search_query}' in results.")
                print("First 3 items for reference:")
                import json
                print(json.dumps(results[:3], indent=2, ensure_ascii=False))
                return

            print("\n" + "="*50)
            print("!!! DEBUG: TARGET SCHOOL KEYS !!!")
            print(list(target_school.keys()))
            print("-" * 30)
            print("!!! DEBUG: TARGET SCHOOL CONTENT !!!")
            import json
            print(json.dumps(target_school, indent=2, ensure_ascii=False))
            print("="*50 + "\n")
            
            # Map Keys using standard logic
            target_code = target_school.get("SD_SCHUL_CODE") or target_school.get("SCHUL_CODE")
            target_name = target_school.get("SCHUL_NM") or target_school.get("L_SCHUL_NM")
            target_addr = target_school.get("ORG_RDNMA") or target_school.get("SCHUL_RDNMA") or target_school.get("ADRES_BRKDN")
            target_office = target_school.get("ATPT_OFCDC_SC_CODE") or target_school.get("ATPT_OFCDC_ORG_CODE") or "unknown"
            target_kind = target_school.get("SCHUL_KND_SC_CODE") or "04"
            
            print(f"   [PRE-SAVE CHECK]")
            print(f"   Code (PK): {target_code}")
            print(f"   Name:      {target_name}")
            print(f"   Address:   {target_addr}")
            
            if not target_code:
                print("[ERROR] Standard Code is missing! Cannot save.")
                return

            # 3. Save to DB
            db = SessionLocal()
            try:
                # Upsert CachedSchool
                cache = SchoolCache(
                    standard_code=str(target_code), # Force string
                    name=target_name,
                    address=target_addr or "Unknown",
                    edu_office_code=target_office,
                    schul_knd_code=target_kind
                )
                db.merge(cache)
                db.commit()
                print(f"[INFO] Saved {target_name} ({target_code}) to cached_schools.")
                
                # 4. Test Detail Fetch (Student Count)
                print("\n--- Testing Detail Fetch (Student Count) ---")
                data_records = await service.get_or_fetch_data(
                    db,
                    str(target_code),
                    SchoolDataCategory.STUDENT_COUNT,
                    service.get_student_count_by_grade_class,
                    school_name=target_name,
                    school_kind_code=target_kind
                )
                
                if data_records:
                     print(f"[SUCCESS] Fetched {len(data_records)} student count records.")
                else:
                     print("[WARN] No student count data returned.")

            except Exception as e:
                print(f"[ERROR] DB Operation Failed: {e}")
                db.rollback()
            finally:
                db.close()
            
            # 3. Save to DB (Simulate Cache-Through)
            db = SessionLocal()
            try:
                # Upsert CachedSchool
                cache = SchoolCache(
                    standard_code=target_code,
                    name=target_name,
                    address=first_school.get('ORG_RDNMA') or "Unknown",
                    edu_office_code=first_school.get('ATPT_OFCDC_SC_CODE'),
                    schul_knd_code=first_school.get('SCHUL_KND_SC_CODE')
                )
                db.merge(cache)
                db.commit()
                print(f"[INFO] Saved {target_name} to cached_schools.")
                
                # 4. Test Detail Fetch (Student Count)
                print("\n--- Testing Detail Fetch (Student Count) ---")
                data_records = await service.get_or_fetch_data(
                    db,
                    target_code,
                    SchoolDataCategory.STUDENT_COUNT,
                    service.get_student_count_by_grade_class,
                    school_name=target_name,
                    school_kind_code="04"
                )
                
                if data_records:
                     print(f"[SUCCESS] Fetched {len(data_records)} student count records.")
                     print(f"   Sample: {data_records[0]}")
                else:
                     print("[WARN] No student count data returned.")

            except Exception as e:
                print(f"[ERROR] DB Operation Failed: {e}")
                db.rollback()
            finally:
                db.close()
                
        else:
            print("[WARN] Search returned NO results.")
            print("   Possible reasons: Invalid API Key, Wrong Parameters, or IP Blocking.")
            
    except Exception as e:
        print(f"[ERROR] API Call Failed: {e}")

if __name__ == "__main__":
    asyncio.run(debug_school_api())
