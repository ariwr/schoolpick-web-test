import asyncio
import os
import sys
from dotenv import load_dotenv

# Add parent dir to sys path to import app
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.services.school_api_service import SchoolApiService

async def test_api():
    print("Testing School Alrimi API...")
    service = SchoolApiService()
    
    if not service.api_key:
        print("❌ Error: API Key not found!")
        return

    print(f"✅ API Key loaded: {service.api_key[:5]}...")

    # Test: Get High Schools in Seoul (Sido=11)
    # Using '04' for High School as requested.
    print("Fetching School Basic Info (High Schools in Seoul)...")
    
    # Passing Sido Code '11' (Seoul) to get some results.
    # Leaving Sgg Code empty for broader search.
    schools = await service.get_school_basic_info(school_kind_code="04", sido_code="11")
    
    if schools:
        print(f"✅ Success! Found {len(schools)} schools.")
        if len(schools) > 0:
            print("Sample School:", schools[0])
    else:
        print("❌ Failed or No Data found.")

if __name__ == "__main__":
    asyncio.run(test_api())
