import httpx
import os
import logging
from typing import Optional, Dict, List, Any
from dotenv import load_dotenv
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timedelta
from app.models.school_data import SchoolDataCache, SchoolDataCategory
import json
from app.models.school_cache import SchoolCache

# Ensure env vars are loaded
load_dotenv()

logger = logging.getLogger(__name__)

# 학교 코드 접두사 → 시도코드 매핑 (sido_sggCode.csv 기반)
SCHOOL_PREFIX_TO_SIDO = {
    'B': '11',  # 서울특별시
    'C': '41',  # 경기도
    'D': '26',  # 부산광역시
    'E': '27',  # 대구광역시
    'F': '28',  # 인천광역시
    'G': '29',  # 광주광역시
    'H': '30',  # 대전광역시
    'S': '31',  # 울산광역시
    'P': '36',  # 세종특별자치시
    'I': '51',  # 강원특별자치도
    'J': '43',  # 충청북도
    'K': '44',  # 충청남도
    'L': '52',  # 전북특별자치도
    'M': '46',  # 전라남도
    'N': '47',  # 경상북도
    'O': '48',  # 경상남도
    'Q': '50',  # 제주특별자치도
}

class SchoolApiService:
    BASE_URL = "https://www.schoolinfo.go.kr/openApi.do"
    
    def __init__(self):
        self.api_key = os.getenv("SCHOOL_INFO_API_KEY")
        if not self.api_key:
            logger.warning("SCHOOL_INFO_API_KEY is not set in environment variables.")

    async def get_or_fetch_data(
        self, 
        db: Session, 
        school_code: str, 
        category: SchoolDataCategory, 
        fetch_func, 
        school_name: str = None,
        **fetch_kwargs
    ) -> Optional[List[Dict]]:
        """
        Smart Read-Through Cache Logic.
        1. Check DB for data.
        2. If manually edited, return DB data.
        3. If missing or stale (>30 days), fetch from API using 'fetch_func'.
        4. Upsert to DB.
        5. Return data.
        """
        # 1. Check DB
        cache_entry = db.query(SchoolDataCache).filter(
            SchoolDataCache.school_code == school_code,
            SchoolDataCache.category == category.value
        ).first()

        # 2. Check Manual Override & Staleness
        is_fresh = False
        if cache_entry:
            if cache_entry.is_manually_edited:
                logger.info(f"Returning manually edited data for {category} (School: {school_code})")
                return cache_entry.raw_json
            
            # Stale check (e.g., 30 days)
            if cache_entry.updated_at and (datetime.now(cache_entry.updated_at.tzinfo) - cache_entry.updated_at).days < 30:
                is_fresh = True

        if is_fresh and cache_entry.raw_json:
            return cache_entry.raw_json

        # 3. Fetch from API
        logger.info(f"Fetching fresh data for {category} (School: {school_code})")
        api_data = await fetch_func(**fetch_kwargs)
        
        if api_data is not None:
            # 4. Upsert
            # 4.0 Ensure Parent SchoolCache Exists
            parent = db.query(SchoolCache).filter(SchoolCache.standard_code == school_code).first()
            if not parent:
                parent = SchoolCache(
                    standard_code=school_code,
                    name=school_name if school_name else "Unknown School",
                    schul_knd_code="04" # Default High School
                )
                db.add(parent)
                db.flush()

            if not cache_entry:
                cache_entry = SchoolDataCache(
                    school_code=school_code,
                    category=category.value,
                    raw_json=api_data,
                    is_manually_edited=False
                )
                db.add(cache_entry)
            else:
                cache_entry.raw_json = api_data
                cache_entry.updated_at = func.now()
            
            try:
                db.commit()
                db.refresh(cache_entry)
            except Exception as e:
                logger.error(f"DB Save Failed: {e}")
                db.rollback()
                
            return api_data
        
        # Fallback to stale cache if API fails
        if cache_entry and cache_entry.raw_json:
             logger.warning(f"API failed, returning stale cache for {category}.")
             return cache_entry.raw_json
             
        return None

    async def fetch_school_data(self, api_type: str, params: Dict[str, Any] = None) -> Optional[List[Dict]]:
        """
        Generic fetching method for School Alrimi API.
        
        Args:
            api_type (str): The specific API type code (e.g., 'schoolInfo', etc. Check docs for codes).
            params (dict): Additional parameters (e.g., schulRndCode, pbanYr, etc.).
        
        Returns:
            list: List of data dictionaries if successful, None otherwise.
        """
        if not self.api_key:
            logger.error("Cannot fetch school data: API Key missing")
            return None

        # Build Default Params
        request_params = {
            "apiKey": self.api_key,
            "apiType": api_type,
        }
        
        # Merge additional params
        if params:
            request_params.update(params)

        try:
            async with httpx.AsyncClient() as client:
                # The guide suggests POST, with params often sent as query or body.
                # `client.post(url, params=...)` sends query params. 
                # `client.post(url, data=...)` sends form body.
                # The user request mentioned `response = await client.post(self.BASE_URL, params=params)`
                # Let's stick to that as per user suggestion, though standard POST usually puts data in body.
                # If it fails, we can try `data=params`.
                
                response = await client.post(self.BASE_URL, params=request_params)
                
                if response.status_code == 200:
                    data = response.json()
                    if data.get("resultCode") != "success":
                         # Log failure if resultCode is present and distinct from HTTP 200
                         logger.warning(f"API Logic Error: {data.get('resultCode')} - {data.get('resultMsg')}")
                    
                    # 'list' is the standard key for the array of results
                    return data.get("list", []) 
                else:
                    logger.error(f"API Request Failed: {response.status_code}")
                    return None
        except Exception as e:
            import traceback
            logger.error(f"Error fetching school data: {str(e)}")
            logger.error(traceback.format_exc())
            return None

    async def get_school_basic_info(self, school_kind_code: str = "04", sido_code: Optional[str] = None, sgg_code: Optional[str] = None, school_name: Optional[str] = None) -> Optional[List[Dict]]:
        """
        Fetch 'School Basic Info' (학교기본정보).
        
        Args:
            school_kind_code (str): School Level Code (02:Elem, 03:Middle, 04:High, 05:Special). Default '04'.
            sido_code (str, optional): City/Province Code (e.g. '11' for Seoul).
            sgg_code (str, optional): District Code.
            school_name (str, optional): Search by school name.
            
        Returns:
            list: List of school basic info entries.
        """
        params = {
            "schulKndCode": school_kind_code,
            "pbanYr": "2024" # Mandatory parameter
        }
        if sido_code:
            params["sidoCode"] = sido_code
        if sgg_code:
            params["sggCode"] = sgg_code
        if school_name:
            params["schulNm"] = school_name
            
        # Support pagination injection via kwargs (quick fix to allow script to pass it)
        # We need a cleaner way, but for now, let's trust the caller to pass it in params if needed.
        # Actually, get_school_basic_info signature doesn't accept **kwargs.
        # Let's Modify the method signature.
        return await self.fetch_school_data(api_type="0", params=params)

    async def get_student_count_by_grade_class(self, db: Session, school_code: str, school_name: str = None) -> Optional[List[Dict]]:
        """
        Fetch 'Student Count by Grade/Class' (학년별·학급별 학생수).
        apiType: 09
        """
        async def fetcher(**kwargs):
            params = {
                "apiType": "09",
                "pbanYr": "2024",
                "schulKndCode": "04", # Default High School
            }
            if school_code:
                params["SD_SCHUL_CODE"] = school_code
                # 2026-01-01 이후 필수: 시/도 코드 매핑
                # 학교 코드 접두사로 실제 행정구역 시도코드 찾기
                # 예: S070000106 -> S -> 31 (울산광역시)
                if len(school_code) >= 1:
                    prefix = school_code[0]
                    if prefix in SCHOOL_PREFIX_TO_SIDO:
                        params["sidoCode"] = SCHOOL_PREFIX_TO_SIDO[prefix]
            if school_name:
                params["schulNm"] = school_name
            
            return await self.fetch_school_data(api_type="09", params=params)

        return await self.get_or_fetch_data(
            db=db,
            school_code=school_code,
            category=SchoolDataCategory.STUDENT_COUNT,
            fetch_func=fetcher,
            school_name=school_name
        )

    async def get_class_hours_status(self, db: Session, school_code: str, school_name: str = None) -> Optional[List[Dict]]:
        """
        Fetch 'Class Days and Hours Status' (수업일수 및 수업시수 현황).
        apiType: 08
        """
        async def fetcher(**kwargs):
            params = {
                "apiType": "08",
                "pbanYr": "2024",
                "schulKndCode": "04",
            }
            if school_code:
                params["SD_SCHUL_CODE"] = school_code
                # 2026-01-01 이후 필수: 시/도 코드 매핑
                if len(school_code) >= 1:
                    prefix = school_code[0]
                    if prefix in SCHOOL_PREFIX_TO_SIDO:
                        params["sidoCode"] = SCHOOL_PREFIX_TO_SIDO[prefix]
            if school_name:
                params["schulNm"] = school_name
            return await self.fetch_school_data(api_type="08", params=params)

        return await self.get_or_fetch_data(
            db=db,
            school_code=school_code,
            category=SchoolDataCategory.CLASS_HOURS,
            fetch_func=fetcher,
            school_name=school_name
        )

    async def get_teacher_stats_by_subject(self, db: Session, school_code: str, school_name: str = None, depth_no: str = "20") -> Optional[List[Dict]]:
        """
        Fetch 'Teacher Status by Subject' (표시과목별 교원 현황).
        apiType: 24
        """
        async def fetcher(**kwargs):
            params = {
                "apiType": "24",
                "pbanYr": "2024",
                "schulKndCode": "04",
                "depthNo": depth_no
            }
            if school_code:
                params["SD_SCHUL_CODE"] = school_code
            if school_name:
                params["schulNm"] = school_name
            return await self.fetch_school_data(api_type="24", params=params)

        return await self.get_or_fetch_data(
            db=db,
            school_code=school_code,
            category=SchoolDataCategory.TEACHER_STATS,
            fetch_func=fetcher,
            school_name=school_name
        )

    async def get_teacher_stats_by_qualification(self, db: Session, school_code: str, school_name: str = None) -> Optional[List[Dict]]:
        """
        Fetch 'Teacher Status by Qualification' (자격종별 교원 현황).
        apiType: 64
        """
        async def fetcher(**kwargs):
            params = {
                "apiType": "64",
                "pbanYr": "2024",
                "schulKndCode": "04",
            }
            if school_code:
                params["SD_SCHUL_CODE"] = school_code
            if school_name:
                params["schulNm"] = school_name
            return await self.fetch_school_data(api_type="64", params=params)

        return await self.get_or_fetch_data(
            db=db,
            school_code=school_code,
            category=SchoolDataCategory.TEACHER_QUAL,
            fetch_func=fetcher,
            school_name=school_name
        )

    async def get_school_status(self, db: Session, school_code: str, school_name: str = None) -> Optional[List[Dict]]:
        """
        Fetch 'School Status' (학교 현황).
        apiType: 62
        """
        async def fetcher(**kwargs):
            params = {
                "apiType": "62",
                "pbanYr": "2024",
                "schulKndCode": "04",
            }
            if school_code:
                params["SD_SCHUL_CODE"] = school_code
            if school_name:
                params["schulNm"] = school_name
            return await self.fetch_school_data(api_type="62", params=params)

        return await self.get_or_fetch_data(
            db=db,
            school_code=school_code,
            category=SchoolDataCategory.SCHOOL_STATUS,
            fetch_func=fetcher,
            school_name=school_name
        )
