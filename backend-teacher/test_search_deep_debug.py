import asyncio
import os
import httpx
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("SCHOOL_INFO_API_KEY")
BASE_URL = "https://www.schoolinfo.go.kr/openApi.do"

async def test_search():
    print(f"Testing... Key: {API_KEY[:5]}...")
    
    query = "경기고등학교" # Exact name often helps
    
    async with httpx.AsyncClient() as client:
        # Scenario 1a: Search with pbanYr=2024 (Should WORK now)
        print("\n--- [1a] Search with pbanYr=2024 (Fix Verification) ---")
        p1 = {"apiKey": API_KEY, "apiType": "0", "schulNm": query, "pbanYr": "2024", "schulKndCode": "04"}
        try:
            resp = await client.post(BASE_URL, params=p1)
            print(f"Status: {resp.status_code}")
            items = resp.json().get("list", [])
            print(f"Count: {len(items)}")
            if items: print(f"First: {items[0].get('SCHUL_NM')}")
        except Exception as e: print(e)
        
        # Scenario 2: Student Count API (Type 09)
        print("\n--- [2] Student Count API (Type 09) ---")
        # Need correct school name. '울산여자고등학교'
        p_count = {"apiKey": API_KEY, "apiType": "09", "pbanYr": "2024", "schulKndCode": "04", "schulNm": "울산여자고등학교"}
        try:
            resp = await client.post(BASE_URL, params=p_count)
            print(f"Status: {resp.status_code}")
            data = resp.json()
            items = data.get("list", [])
            print(f"Count: {len(items)}")
            if items: 
                print(f"Sample: Grade{items[0].get('GRADE')} Class{items[0].get('CLASS_NM')} Count:{items[0].get('STDNT_CO')}")
        except Exception as e: print(e)
        
        # Scenario 3: Class Hours API (Type 08)
        print("\n--- [3] Class Hours API (Type 08) ---")
        p_hours = {"apiKey": API_KEY, "apiType": "08", "pbanYr": "2024", "schulKndCode": "04", "schulNm": "울산여자고등학교"}
        try:
            resp = await client.post(BASE_URL, params=p_hours)
            print(f"Status: {resp.status_code}")
            data = resp.json()
            items = data.get("list", [])
            print(f"Count: {len(items)}")
            if items:
                print(f"Sample: Grade{items[0].get('GRADE')} Hours: {items[0].get('CLSS_DYS')} days, {items[0].get('CLSS_HORS')} hours")
        except Exception as e: print(e)
        
        # Scenario 4: Teacher Stats API (Type 24)
        print("\n--- [4] Teacher Stats API (Type 24) ---")
        p_teacher = {
            "apiKey": API_KEY, "apiType": "24", "pbanYr": "2024", 
            "schulKndCode": "04", "schulNm": "울산여자고등학교", "depthNo": "20"
        }
        try:
            resp = await client.post(BASE_URL, params=p_teacher)
            print(f"Status: {resp.status_code}")
            items = resp.json().get("list", [])
            print(f"Count: {len(items)}")
            if items:
                print(f"Sample: Subject {items[0].get('SBJCT_NM')} Count: {items[0].get('TCHER_CNT')}")
        except Exception as e: print(e)
        
        # Scenario 5: Teacher Qualification API (Type 64)
        print("\n--- [5] Teacher Qual API (Type 64) ---")
        p_qual = {
            "apiKey": API_KEY, "apiType": "64", "pbanYr": "2024", 
            "schulKndCode": "04", "schulNm": "울산여자고등학교"
        }
        try:
            resp = await client.post(BASE_URL, params=p_qual)
            print(f"Status: {resp.status_code}")
            items = resp.json().get("list", [])
            print(f"Count: {len(items)}")
            if items:
                # Based on docs or common pattern: QLFC_NM(qualification name), TCHER_M_CNT/TCHER_F_CNT ?
                # Let's verify inspecting key
                print(f"Keys: {items[0].keys()}")
        except Exception as e: print(e)
        
        # Scenario 6: School Status API (Type 62)
        print("\n--- [6] School Status API (Type 62) ---")
        p_status = {
            "apiKey": API_KEY, "apiType": "62", "pbanYr": "2024", 
            "schulKndCode": "04", "schulNm": "울산여자고등학교"
        }
        try:
            resp = await client.post(BASE_URL, params=p_status)
            print(f"Status: {resp.status_code}")
            items = resp.json().get("list", [])
            print(f"Count: {len(items)}")
            if items:
                 print(f"Stats: {list(items[0].keys())}")
        except Exception as e: print(e)

        # Scenario 2: Add pbanYr=2024
        print("\n--- [2] Add pbanYr=2024 ---")
        p2 = p1.copy()
        p2["pbanYr"] = "2024"
        try:
            resp = await client.post(BASE_URL, params=p2)
            print(f"Status: {resp.status_code}")
            print(f"Raw: {resp.text[:300]}")
        except Exception as e: print(e)
        
        # Scenario 3: Add pbanYr=2025
        print("\n--- [3] Add pbanYr=2025 ---")
        p3 = p1.copy()
        p3["pbanYr"] = "2025"
        try:
            resp = await client.post(BASE_URL, params=p3)
            print(f"Status: {resp.status_code}")
            print(f"Raw: {resp.text[:300]}")
        except Exception as e: print(e)

        # Scenario 4: Try without SchulKndCode
        print("\n--- [4] No SchulKndCode ---")
        p4 = {"apiKey": API_KEY, "apiType": "0", "schulNm": query}
        try:
            resp = await client.post(BASE_URL, params=p4)
            print(f"Status: {resp.status_code}")
            print(f"Raw: {resp.text[:300]}")
        except Exception as e: print(e)
        
        # Scenario 5: Try apiType="schoolInfo" (Common mistake check)
        print("\n--- [5] Try apiType='schoolInfo' ---")
        p5 = {"apiKey": API_KEY, "apiType": "schoolInfo", "schulNm": query}
        try:
            resp = await client.post(BASE_URL, params=p5)
            print(f"Status: {resp.status_code}")
            print(f"Raw: {resp.text[:300]}")
        except Exception as e: print(e)
        
        # Scenario 7: Integrated Smart Cache Sync
        print("\n--- [7] Smart Cache Sync (Endpoint) ---")
        try:
             # Basic Info Search to get Standard Code
             p1 = {"apiKey": API_KEY, "apiType": "0", "schulNm": "울산여자고등학교", "pbanYr": "2024", "schulKndCode": "04"}
             resp = await client.post(BASE_URL, params=p1)
             item = resp.json().get("list", [])[0]
             std_code = item.get("SD_SCHUL_CODE")
             print(f"School Code: {std_code}")
             
             # Call Sync Endpoint (Localhost)
             sync_url = "http://localhost:8000/api/school-search/sync-details-direct"
             payload = {
                 "standard_code": std_code,
                 "school_name": "울산여자고등학교",
                 "school_kind_code": "04"
             }
             resp_sync = await client.post(sync_url, json=payload)
             print(f"Sync Status: {resp_sync.status_code}")
             print(f"Sync Result: {resp_sync.json()}")
        except Exception as e:
            print(f"Sync Test Failed: {e}")

if __name__ == "__main__":
    asyncio.run(test_search())
