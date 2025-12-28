from app import app, db
from sqlalchemy import text

def migrate():
    with app.app_context():
        print("Migrating database schema...")
        try:
            # PostgreSQL syntax to add columns if they don't exist
            commands = [
                "ALTER TABLE scan_logs ADD COLUMN IF NOT EXISTS ip_address VARCHAR(50)",
                "ALTER TABLE scan_logs ADD COLUMN IF NOT EXISTS user_agent VARCHAR(500)",
                "ALTER TABLE scan_logs ADD COLUMN IF NOT EXISTS device VARCHAR(50)",
                "ALTER TABLE scan_logs ADD COLUMN IF NOT EXISTS referrer VARCHAR(500)",
                "ALTER TABLE campaigns ADD COLUMN IF NOT EXISTS bookings INTEGER DEFAULT 0"
            ]
            
            with db.engine.connect() as conn:
                for cmd in commands:
                    print(f"Executing: {cmd}")
                    conn.execute(text(cmd))
                    conn.commit()
            
            print("Migration successful! Missing columns added.")
        except Exception as e:
            print(f"Migration failed or columns already exist: {e}")

if __name__ == "__main__":
    migrate()
