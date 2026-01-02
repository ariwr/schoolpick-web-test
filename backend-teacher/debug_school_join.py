from sqlalchemy.orm import Session, joinedload
from app.database import SessionLocal
from app.models.existing_db import User, Teacher
from app.models.school_cache import SchoolCache

def debug_join():
    db = SessionLocal()
    email = "test4@gmail.com"
    
    print(f"--- Debugging User: {email} ---")
    
    # 1. Fetch User and Teachers
    user = db.query(User).filter(User.email == email).first()
    if not user:
        print("User not found!")
        return
        
    print(f"User ID: {user.id}, Name: {user.name}")
    
    teachers = db.query(Teacher).filter(Teacher.user_id == user.id).all()
    if not teachers:
        print("No teacher record found for user.")
        return
        
    teacher = teachers[0]
    print(f"Teacher ID: {teacher.id}")
    print(f"Teacher School Code: '{teacher.school_code}' (Type: {type(teacher.school_code)})")
    
    # 2. Check SchoolCache directly
    if teacher.school_code:
        school = db.query(SchoolCache).filter(SchoolCache.standard_code == teacher.school_code).first()
        if school:
            print(f"Found SchoolCache! Name: '{school.name}', Code: '{school.standard_code}'")
        else:
            print(f"CRITICAL: SchoolCache NOT found for code '{teacher.school_code}'")
            
            # 2.1 Check if any school exists (maybe formatting issue?)
            any_school = db.query(SchoolCache).first()
            if any_school:
                print(f"Sample School in DB: '{any_school.standard_code}' (Type: {type(any_school.standard_code)})")
    else:
        print("Teacher has no school_code set.")

    # 3. Check Relationship Loading
    print("\n--- Checking Relationship Loading ---")
    # Reload with joinedload
    user_full = db.query(User).options(
        joinedload(User.teachers).joinedload(Teacher.school_info)
    ).filter(User.email == email).first()
    
    t_full = user_full.teachers[0]
    print(f"Loaded Teacher School Info: {t_full.school_info}")
    if t_full.school_info:
        print(f"School Info Name: {t_full.school_info.name}")
    else:
        print("School Info is None.")

if __name__ == "__main__":
    debug_join()
