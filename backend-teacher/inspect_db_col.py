from app.database import engine
from sqlalchemy import inspect
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def inspect_col():
    inspector = inspect(engine)
    cols = inspector.get_columns("cached_schools")
    for c in cols:
        if c['name'] == 'standard_code':
            logger.info(f"Column 'standard_code': {c['type']}")
            try:
                # Try to print length if available
                logger.info(f"Length: {c['type'].length}")
            except:
                pass

if __name__ == "__main__":
    inspect_col()
