from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.database import get_db
from app.services.school_api_service import SchoolApiService
from app.models.school_cache import SchoolCache
from app.schemas.school_data import SchoolSearchResponse # Need to define schema
# Or use generic dict for now and refine later.
from pydantic import BaseModel

router = APIRouter()
school_service = SchoolApiService()

class SchoolSearchItem(BaseModel):
    standard_code: str
    name: str
    address: Optional[str]
    edu_office_code: Optional[str]
    schul_knd_code: Optional[str]

@router.get("/search", response_model=List[SchoolSearchItem])
async def search_schools(
    query: str = Query(..., min_length=2),
    school_kind_code: str = Query("04"), # Default to High School
    db: Session = Depends(get_db)
):
    """
    Search schools by name. Cache-Through strategy.
    1. Search in School Alrimi API.
    2. Upsert results into 'cached_schools'.
    3. Return results.
    """
    # 1. Helper to parse API result
    # API key mapping: 
    # SD_SCHUL_CODE -> standard_code
    # SCHUL_NM -> name
    # ORG_RDNMA -> address
    # ATPT_OFCDC_SC_CODE -> edu_office_code
    # SCHUL_KND_SC_CODE -> schul_knd_code
    
    # Call API (School Basic Info)
    # Use the typed method which now supports school_name search
    api_results = await school_service.get_school_basic_info(school_name=query, school_kind_code=school_kind_code)
    
    results = []
    
    if api_results:
        for item in api_results:
            # Parse - Try multiple key variations for robustness
            code = item.get("SD_SCHUL_CODE") or item.get("SCHUL_CODE")
            name = item.get("SCHUL_NM") or item.get("L_SCHUL_NM")
            address = item.get("ORG_RDNMA") or item.get("SCHUL_RDNMA") or item.get("ADRES_BRKDN")
            office_code = item.get("ATPT_OFCDC_SC_CODE") or item.get("ATPT_OFCDC_ORG_CODE")
            kind_code = item.get("SCHUL_KND_SC_CODE")
            
            # Use 'query' to filter results if the API returned a bulk list (safety check)
            # API can return 2000+ results if query param is ignored or if it's a bulk fetch.
            if name and query not in name:
                continue

            if code and name:
                # 2. Upsert to DB
                # Check exist
                cached = db.query(SchoolCache).filter(SchoolCache.standard_code == code).first()
                if not cached:
                    cached = SchoolCache(
                        standard_code=code,
                        name=name,
                        address=address,
                        edu_office_code=office_code,
                        schul_knd_code=kind_code
                    )
                    db.add(cached)
                else:
                    # Update fields if needed
                    cached.name = name
                    cached.address = address
                    cached.edu_office_code = office_code
                    cached.schul_knd_code = kind_code
                
                results.append(SchoolSearchItem(
                    standard_code=code,
                    name=name,
                    address=address,
                    edu_office_code=office_code,
                    schul_knd_code=kind_code
                ))
        
        db.commit()
    
    return results
