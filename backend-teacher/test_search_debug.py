import asyncio
import os
import httpx
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("SCHOOL_INFO_API_KEY")
BASE_URL = "https://www.schoolinfo.go.kr/openApi.do"

async def test_search():
    print(f"Testing... Key: {API_KEY[:5]}")
    
    queries = ["경기고", "울산여자고등학교"]
    
    async with httpx.AsyncClient() as client:
        for q in queries:
            print(f"\n--- Searching for: {q} ---")
            
            # Method A: Query Params + KndCode 04
            p1 = {"apiKey": API_KEY, "apiType": "0", "schulNm": q, "schulKndCode": "04"}
            resp1 = await client.post(BASE_URL, params=p1)
            items1 = resp1.json().get("list", [])
            print(f"[QueryParam + 04] Found: {len(items1)}")
            
            # Method B: Body Data + KndCode 04
            resp2 = await client.post(BASE_URL, data=p1)
            items2 = resp2.json().get("list", [])
            print(f"[Body + 04] Found: {len(items2)}")

            # Method C: Query Params + NO KndCode
            p3 = {"apiKey": API_KEY, "apiType": "0", "schulNm": q}
            resp3 = await client.post(BASE_URL, params=p3)
            items3 = resp3.json().get("list", [])
            print(f"[QueryParam + NoCode] Found: {len(items3)}")

if __name__ == "__main__":
    asyncio.run(test_search())
load_dotenv()

API_KEY = os.getenv("SCHOOL_INFO_API_KEY")
BASE_URL = "https://www.schoolinfo.go.kr/openApi.do"

async def test_search():
    print(f"Testing with API KEY: {API_KEY[:5]}...")
    
    # Logic from school_search.py / school_api_service.py
    params = {
        "apiKey": API_KEY,
        "apiType": "0",
        "schulNm": "울산여자고등학교",
        "schulKndCode": "04"
    }

    async with httpx.AsyncClient() as client:
        # Test 1: POST with Params (Query String) - Current Implementation
        print("\n[Test 1] POST with Params (Query String)")
        try:
            resp = await client.post(BASE_URL, params=params)
            print(f"Status: {resp.status_code}")
            data = resp.json()
            items = data.get("list", [])
            print(f"List count: {len(items)}")
            if items:
                print(f"First Item: {items[0].get('SCHUL_NM')}")
        except Exception as e:
            print(f"Error: {e}")

        # Test 2: POST with Data (Form Body)
        print("\n[Test 2] POST with Data (Form Body)")
        try:
            resp = await client.post(BASE_URL, data=params)
             # Note: httpx uses 'data' for form-encoded body
            print(f"Status: {resp.status_code}")
            data = resp.json()
            items = data.get("list", [])
            print(f"List count: {len(items)}")
        except Exception as e:
             print(f"Error: {e}")

        # Test 3: POST without SchulKndCode
        print("\n[Test 3] POST without SchulKndCode (Query String)")
        params_no_knd = params.copy()
        if "schulKndCode" in params_no_knd:
            del params_no_knd["schulKndCode"]
            
        try:
            resp = await client.post(BASE_URL, params=params_no_knd)
            print(f"Status: {resp.status_code}")
            data = resp.json()
            items = data.get("list", [])
            print(f"List count: {len(items)}")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_search())
