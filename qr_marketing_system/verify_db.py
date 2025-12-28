from app import app, db
from sqlalchemy import inspect

with app.app_context():
    inspector = inspect(db.engine)
    columns = [c['name'] for c in inspector.get_columns('scan_logs')]
    print(f"ScanLog Columns: {columns}")
    
    if 'ip_address' in columns:
        print("SUCCESS: Schema updated with analytics columns.")
    else:
        print("FAILURE: Schema missing analytics columns.")
