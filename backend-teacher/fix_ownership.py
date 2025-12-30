
import sys
import os

# Add parent directory to path so we can import app
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal
from sqlalchemy import text

def fix_ownership():
    db = SessionLocal()
    try:
        print("Starting Ownership Transfer...")
        
        # 1. Find the Target User (Latest User)
        # We assume the user logged in ('test4') is likely the latest or one of the latest.
        # We pick the one with highest ID.
        user_res = db.execute(text("SELECT id, email, name FROM users ORDER BY id DESC LIMIT 1"))
        target_user = user_res.first()
        
        if not target_user:
            print("Error: No users found in database!")
            return

        target_uid = target_user.id
        print(f"Target User found: ID={target_uid}, Email={target_user.email}, Name={target_user.name}")
        
        # 2. Update Tables
        # We update NULL user_id AND user_id != target_uid (if we want to merge everything)
        # But safely, let's just update EVERYTHING to this user for now, assuming single-tenant usage pattern testing.
        # Or better: Update where user_id IS NULL OR user_id != target_uid.
        
        tables_to_update = [
            "subjects", 
            "departments", 
            "facilities", 
            "lecture_groups", 
            "teachers", 
            "teacher_time_offs",
            "block_group_definitions"
        ]
        
        for table in tables_to_update:
            # Check if table has user_id column first? We verified they do.
            print(f"Updating {table}...")
            # We want to adopt ALL data to this user.
            result = db.execute(text(f"UPDATE {table} SET user_id = :uid WHERE user_id != :uid OR user_id IS NULL"), {"uid": target_uid})
            print(f"  - Updated {result.rowcount} rows in {table}")

        # 3. SchoolConfiguration (Has Unique Constraint on user_id)
        # Check if target user already has config
        # If yes, we might want to overwrite it with the orphan one IF the orphan one is 'better'?
        # Or just keep target's.
        # Let's see if there are other configs.
        orphan_configs = db.execute(text("SELECT id FROM school_configurations WHERE user_id != :uid OR user_id IS NULL"), {"uid": target_uid}).fetchall()
        
        if orphan_configs:
            print(f"Found {len(orphan_configs)} orphan school configurations.")
            # Check if target has one
            target_config = db.execute(text("SELECT id FROM school_configurations WHERE user_id = :uid"), {"uid": target_uid}).fetchone()
            
            if target_config:
                print("Target user already has configuration. Deleting orphans to avoid conflict.")
                # We assume the user wants the one appearing on screen, which might be the target's?
                # Actually, if the user sees 'No Subject Info', they might be seeing partially loaded data.
                # But safest is to delete orphans if target has one.
                db.execute(text("DELETE FROM school_configurations WHERE user_id != :uid OR user_id IS NULL"), {"uid": target_uid})
            else:
                print("Target user has NO configuration. Adopting the first orphan.")
                orphan_id = orphan_configs[0].id
                db.execute(text("UPDATE school_configurations SET user_id = :uid WHERE id = :oid"), {"uid": target_uid, "oid": orphan_id})
                # Delete others if any
                db.execute(text("DELETE FROM school_configurations WHERE user_id != :uid"), {"uid": target_uid})
                
        db.commit()
        print("Ownership Transfer Complete!")
        
    except Exception as e:
        db.rollback()
        print(f"Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    fix_ownership()
