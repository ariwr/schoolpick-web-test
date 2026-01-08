from typing import List, Dict, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class StudentCountTransformer:
    """학급 데이터 변환 서비스"""
    
    @staticmethod
    def transform(raw_data: List[Dict], school_code: str, school_name: str = None) -> List[Dict]:
        """
        학교알리미 API 학생 수 데이터를 학급 정보로 변환
        
        Args:
            raw_data: API 응답 데이터
            school_code: 필터링할 학교 코드 (Standard Code)
            school_name: 필터링할 학교 이름 (코드 불일치 시 사용)
        """
        if not raw_data:
            logger.warning(f"StudentCountTransformer: raw_data is empty or None")
            return []
        
        logger.info(f"StudentCountTransformer: Processing {len(raw_data)} raw items, target: {school_name} ({school_code})")
        
        classes = []
        school_data = None
        
        # 1. 학교 코드로 필터링 시도
        for item in raw_data:
            if item.get('SCHUL_CODE') == school_code:
                school_data = item
                # print(f"   ✅ Found by CODE: {item.get('SCHUL_NM')}")
                break
                
        # 2. 코드로 못 찾았으면 이름으로 찾기 (서울 등 코드 체계가 다른 경우)
        if not school_data and school_name:
            # print(f"   ⚠️ Code match failed. Trying name match for '{school_name}'...")
            for item in raw_data:
                if item.get('SCHUL_NM') == school_name:
                    school_data = item
                    # print(f"   ✅ Found by NAME: {item.get('SCHUL_NM')} ({item.get('SCHUL_CODE')})")
                    break
        
        if not school_data:
            logger.warning(f"School {school_name} ({school_code}) not found in data")
            return []
        
        # 피벗 테이블 형식 데이터를 개별 학급으로 변환
        # COL_C1/C2/C3: 학년별 학급 수
        # COL_S1/S2/S3: 학년별 총 학생 수
        for grade in [1, 2, 3]:
            class_count_key = f'COL_C{grade}'
            student_count_key = f'COL_S{grade}'
            
            class_count = school_data.get(class_count_key, 0)
            total_students = school_data.get(student_count_key, 0)
            
            # 숫자로 변환 (문자열일 수 있음)
            try:
                class_count = int(class_count) if class_count else 0
                total_students = int(total_students) if total_students else 0
            except (ValueError, TypeError):
                print(f"   ⚠️ Invalid data for grade {grade}: class_count={class_count}, students={total_students}")
                continue
            
            if class_count > 0:
                # 학생 수를 반에 균등 분배 + 나머지 처리
                avg_students = total_students // class_count
                remainder = total_students % class_count
                
                print(f"   📊 Grade {grade}: {class_count} classes, {total_students} students (avg: {avg_students})")
                
                for class_num in range(1, class_count + 1):
                    # 나머지를 앞 반에 1명씩 분배
                    students = avg_students + (1 if class_num <= remainder else 0)
                    
                    classes.append({
                        "grade": grade,
                        "class_num": class_num,
                        "student_count": students
                    })
        
        # 학년, 반 순서로 정렬
        classes.sort(key=lambda x: (x['grade'], x['class_num']))
        
        logger.info(f"StudentCountTransformer: Created {len(classes)} classes for school {school_code}")
        print(f"🔍 StudentCountTransformer: Result - {len(classes)} classes extracted")
        return classes


class ClassHoursTransformer:
    """과목 시수 데이터 변환 서비스"""
    
    @staticmethod
    def transform(raw_data: List[Dict], school_code: str, school_name: str = None) -> List[Dict]:
        """
        학교알리미 API 수업시수 데이터를 과목 정보로 변환
        
        Args:
            raw_data: API 응답 데이터
            school_code: 필터링할 학교 코드
            school_name: 필터링할 학교 이름
        """
        if not raw_data:
            logger.warning(f"ClassHoursTransformer: raw_data is empty or None")
            return []
        
        logger.info(f"ClassHoursTransformer: Processing {len(raw_data)} raw items")
        
        subjects = []
        seen_subjects = set()
        
        for item in raw_data:
            # 학교 코드 또는 이름으로 필터링
            matched = False
            item_code = item.get('SCHUL_CODE')
            item_name = item.get('SCHUL_NM')
            
            if item_code == school_code:
                matched = True
            elif school_name and item_name == school_name:
                matched = True
            
            if not matched:
                continue
            
            subject_name = item.get('SBJT_NM')
            if not subject_name or subject_name in seen_subjects:
                continue
            
            try:
                total_hours = int(float(item.get('SUM_CNT', 0)))
                grade_1_hours = int(float(item.get('COL_1', 0)))
                grade_2_hours = int(float(item.get('COL_2', 0)))
                grade_3_hours = int(float(item.get('COL_3', 0)))
                
                subjects.append({
                    "name": subject_name,
                    "total_hours": total_hours,
                    "grade_hours": {
                        "1": grade_1_hours,
                        "2": grade_2_hours,
                        "3": grade_3_hours
                    }
                })
                seen_subjects.add(subject_name)
                
            except (ValueError, TypeError) as e:
                logger.warning(f"Invalid class hours data for {subject_name}: {e}")
                continue
        
        logger.info(f"ClassHoursTransformer: Filtered out {filtered_out_count} items, kept {len(subjects)} subjects for school {school_code}")
        return subjects


class TeacherStatsTransformer:
    """교사 통계 데이터 변환 서비스"""
    
    @staticmethod
    def transform(raw_data: List[Dict], school_code: str, school_name: str = None) -> Tuple[List[Dict], List[Dict], List[Dict]]:
        """
        학교알리미 API 교사 통계 데이터를 교과군, 교사, 과목 정보로 변환
        
        Args:
            raw_data: API 응답 데이터
            school_code: 필터링할 학교 코드
            school_name: 필터링할 학교 이름
        """
        departments = []
        teachers = []
        subjects = []
        dept_map = {}
        dept_counter = 1
        
        for item in raw_data:
            # 학교 코드 또는 이름으로 필터링
            matched = False
            item_code = item.get('SCHUL_CODE')
            item_name = item.get('SCHUL_NM')
            
            if item_code == school_code:
                matched = True
            elif school_name and item_name == school_name:
                matched = True
            
            if not matched:
                continue
            
            subj_name = item.get('SBJT_NM')
            
            try:
                teacher_count = int(float(str(item.get('SUM_CNT', 0))))
                if teacher_count < 0:
                    teacher_count = 0
            except (ValueError, TypeError) as e:
                logger.warning(f"Invalid teacher count for {subj_name}: {e}")
                teacher_count = 0
            
            if not subj_name or teacher_count == 0:
                continue
            
            # 교과군 생성
            dept_name = f"{subj_name}과"
            if dept_name not in dept_map:
                dept_map[dept_name] = dept_counter
                departments.append({
                    "name": dept_name,
                    "description": f"Auto-generated from {subj_name}"
                })
                dept_counter += 1
            
            # 교사 생성
            for i in range(1, teacher_count + 1):
                teachers.append({
                    "name": f"{subj_name}선생님{i}",
                    "department_name": dept_name,
                    "max_hours_per_week": 16
                })
            
            # 과목 생성 (기본 시수 사용)
            subjects.append({
                "sbjt_nm": subj_name, # Renamed to match API/DB
                "department_name": dept_name,
                "total_hours": 3,
                "grade_hours": {"1": 3, "2": 3, "3": 3}
            })
        
        logger.info(f"Transformed {len(departments)} departments, {len(teachers)} teachers, and {len(subjects)} subjects for school {school_code}")
        return departments, teachers, subjects
