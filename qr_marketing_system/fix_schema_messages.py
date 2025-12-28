from app import app, db
from sqlalchemy import text

commands = [
    """
    CREATE TABLE IF NOT EXISTS messages (
        id SERIAL PRIMARY KEY,
        campaign_id INTEGER NOT NULL REFERENCES campaigns(id),
        sender_role VARCHAR(20) NOT NULL,
        content TEXT NOT NULL,
        timestamp TIMESTAMP WITHOUT TIME ZONE DEFAULT (now() at time zone 'utc'),
        is_read BOOLEAN DEFAULT FALSE
    )
    """
]

with app.app_context():
    for cmd in commands:
        try:
            db.session.execute(text(cmd))
            db.session.commit()
            print(f"Executed: {cmd[:50]}...")
        except Exception as e:
            print(f"Error: {e}")
            db.session.rollback()
            
print("Schema update complete.")
