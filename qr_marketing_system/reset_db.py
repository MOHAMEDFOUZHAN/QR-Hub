from app import app, db, User, Plan
from sqlalchemy import text

def reset_database():
    with app.app_context():
        print("--- DATABASE RESET START ---")
        try:
            print("1. Dropping all tables using CASCADE...")
            # For Postgres, standard drop_all might miss things if there are complex dependencies
            db.drop_all()
            db.session.commit()
            print("   SUCCESS: Tables dropped.")
        except Exception as e:
            print(f"   WARNING: drop_all encountered an issue: {e}")
            print("   Attempting raw SQL cleanup...")
            try:
                db.session.execute(text("DROP TABLE IF EXISTS scan_logs CASCADE;"))
                db.session.execute(text("DROP TABLE IF EXISTS messages CASCADE;"))
                db.session.execute(text("DROP TABLE IF EXISTS campaigns CASCADE;"))
                db.session.execute(text("DROP TABLE IF EXISTS users CASCADE;"))
                db.session.execute(text("DROP TABLE IF EXISTS plans CASCADE;"))
                db.session.commit()
                print("   SUCCESS: Raw SQL cleanup done.")
            except Exception as e2:
                print(f"   ERROR: Raw SQL cleanup failed: {e2}")

        try:
            print("2. Recreating all tables...")
            db.create_all()
            db.session.commit()
            print("   SUCCESS: Schema created.")
        except Exception as e:
            print(f"   CRITICAL ERROR: Failed to create schema: {e}")
            return

        try:
            print("3. Seeding plans...")
            # 1. Create Plans
            plans = [
                Plan(name="Free", price=0, max_campaigns=1, stripe_price_id=None),
                Plan(name="Starter", price=29, max_campaigns=999999, stripe_price_id="price_starter_placeholder"),
                Plan(name="Professional", price=49, max_campaigns=999999, stripe_price_id="price_prof_placeholder"),
                Plan(name="Growth", price=79, max_campaigns=999999, stripe_price_id="price_growth_placeholder"),
                Plan(name="Pro/Enterprise", price=249, max_campaigns=999999, stripe_price_id="price_enterprise_placeholder")
            ]
            db.session.add_all(plans)
            db.session.commit()
            print(f"   SUCCESS: 5 Plans seeded")

            print("4. Seeding users...")
            # 2. Create Sample Users
            admin = User(username="admin", email="admin@qrhub.ai", brand="QRHub Admin", role="admin", subscription_status='active')
            admin.set_password("admin123")
            admin.plan_id = plans[4].id # Pro/Enterprise
            
            mark = User(username="mark", email="mark@retail.com", brand="Mark's Gear", role="client", subscription_status='active')
            mark.set_password("mark123")
            mark.plan_id = plans[1].id # Starter (Now with Unlimited Hubs)
            
            db.session.add_all([admin, mark])
            db.session.commit()
            print("   SUCCESS: Sample Users seeded.")
            
        except Exception as e:
            print(f"   ERROR: Seeding failed: {e}")
            db.session.rollback()

        print("--- DATABASE RESET COMPLETE ---")

if __name__ == "__main__":
    reset_database()
