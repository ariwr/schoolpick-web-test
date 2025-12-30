
from sqlalchemy import create_engine, inspect
from app.database import SQLALCHEMY_DATABASE_URL
import os

# Ensure we use the same URL
print(f"Checking DB: {SQLALCHEMY_DATABASE_URL}")

engine = create_engine(SQLALCHEMY_DATABASE_URL)
inspector = inspect(engine)
columns = [col['name'] for col in inspector.get_columns('school_configurations')]

print("Columns in school_configurations:", columns)

if 'class_counts' in columns:
    print("SUCCESS: class_counts column exists.")
else:
    print("FAILURE: class_counts column MISSING.")
