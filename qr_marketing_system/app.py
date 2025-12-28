import os
import urllib.parse
from datetime import datetime
from flask import Flask, render_template, request, redirect, session, send_file, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, text
import qrcode
import json
import stripe
from datetime import timedelta
from google import genai
import secrets
from fpdf import FPDF
from openpyxl import Workbook

from werkzeug.security import generate_password_hash, check_password_hash

# Stripe Configuration
STRIPE_PUBLIC_KEY = os.environ.get("STRIPE_PUBLIC_KEY", "pk_test_placeholder")
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "sk_test_placeholder")
stripe.api_key = STRIPE_SECRET_KEY

# AI Configuration (Gemini)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "AIzaSyCWV8KyrqKzUS8Ue8VXmFHbKfmgfM7VOcI")
client = genai.Client(api_key=GEMINI_API_KEY)

# ==========================================
# 1. CONFIGURATION
# ==========================================
app = Flask(__name__)
app.secret_key = 'marketing_secret_key'

# Database Config (Supabase)
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:Fouzfif%403110@db.myzjhboquwctwxtqchuo.supabase.co:5432/postgres'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    "pool_pre_ping": True,
    "pool_recycle": 300,
}

import socket

def get_local_ip():
    try:
        # Connect to a public DNS server to determine the most appropriate local IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except:
        return "127.0.0.1"

# Paths
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
QR_CODE_FOLDER = os.path.join(BASE_DIR, 'static/qr_codes')
PDF_REPORT_FOLDER = os.path.join(BASE_DIR, 'static/reports/pdf')
EXCEL_REPORT_FOLDER = os.path.join(BASE_DIR, 'static/reports/excel')

# AUTO-DETECT IP: Enables phone scanning on the same WiFi
LOCAL_IP = get_local_ip()
BASE_URL = f"http://{LOCAL_IP}:5000" 
print(f"\n -------- \n OPERATIONAL NOTE: Your Local Network IP is {LOCAL_IP} \n QR Codes will use this IP so phones can connect. \n -------- \n")

# Ensure directories exist
for folder in [QR_CODE_FOLDER, PDF_REPORT_FOLDER, EXCEL_REPORT_FOLDER]:
    os.makedirs(folder, exist_ok=True)

# Initialize Extensions
db = SQLAlchemy(app)

# ==========================================
# 2. DATABASE MODELS
# ==========================================
class Plan(db.Model):
    __tablename__ = 'plans'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False) # 'Free', 'Pro', 'Enterprise'
    price = db.Column(db.Float, default=0.0)
    stripe_price_id = db.Column(db.String(100), nullable=True) # Linked to Stripe Product
    max_campaigns = db.Column(db.Integer, default=1)
    analytics_level = db.Column(db.String(50), default='Basic') # 'Basic', 'Advanced', 'Full'
    users = db.relationship('User', backref='plan', lazy=True)

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=True) # New for SaaS
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='client')
    brand = db.Column(db.String(80), nullable=True)
    business_sector = db.Column(db.String(100), nullable=True) # e.g. 'Restaurant', 'Agency', 'Factory'
    onboarding_data = db.Column(db.JSON, nullable=True) # Store plan-specific details
    
    # Stripe Integration
    stripe_customer_id = db.Column(db.String(100), nullable=True)
    subscription_id = db.Column(db.String(100), nullable=True)
    subscription_status = db.Column(db.String(50), default='inactive') # 'active', 'trailing', 'past_due'
    
    plan_id = db.Column(db.Integer, db.ForeignKey('plans.id'), nullable=True)
    api_key = db.Column(db.String(100), unique=True, nullable=True) # Choice B: Heavy Metal API
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Campaign(db.Model):
    __tablename__ = 'campaigns'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    brand = db.Column(db.String(80), nullable=False)
    campaign = db.Column(db.String(120), nullable=False)
    platform = db.Column(db.String(50), nullable=False)
    destination_url = db.Column(db.String(500), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    bookings = db.Column(db.Integer, default=0)
    
    # Advanced SaaS Features
    ai_knowledge = db.Column(db.Text, nullable=True) # For Idea 1: AI Waiter
    pixel_id = db.Column(db.String(100), nullable=True) # For Idea 2: Ad Guy
    collect_leads = db.Column(db.Boolean, default=False) # For Idea 3: Factory
    show_verification = db.Column(db.Boolean, default=False) # For Idea 3: Factory
    
    # Growth Plan Magic: UTM Tracking
    utm_source = db.Column(db.String(100), nullable=True)
    utm_medium = db.Column(db.String(100), nullable=True)
    utm_campaign_name = db.Column(db.String(100), nullable=True)
    
    messages = db.relationship('Message', backref='campaign', lazy=True)
    scans = db.relationship('ScanLog', backref='campaign_ref', lazy=True, cascade="all, delete-orphan")
    leads = db.relationship('Lead', backref='campaign_ref', lazy=True, cascade="all, delete-orphan")
    user_rel = db.relationship('User', backref='campaigns_list', lazy=True)

class Lead(db.Model):
    __tablename__ = 'leads'
    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey('campaigns.id'), nullable=False)
    name = db.Column(db.String(100), nullable=True)
    email = db.Column(db.String(120), nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Message(db.Model):
    __tablename__ = 'messages'
    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey('campaigns.id'), nullable=False)
    sender_role = db.Column(db.String(20), nullable=False) # 'admin' or 'client'
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    is_read = db.Column(db.Boolean, default=False)

class ScanLog(db.Model):
    __tablename__ = 'scan_logs'
    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey('campaigns.id'), nullable=False)
    scanned_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Analytics
    ip_address = db.Column(db.String(50), nullable=True)
    user_agent = db.Column(db.String(500), nullable=True)
    device = db.Column(db.String(50), nullable=True)
    referrer = db.Column(db.String(500), nullable=True)

# ==========================================
# 3. HELPER FUNCTIONS
# ==========================================
def generate_whatsapp_url(phone, message, brand, campaign):
    encoded_msg = urllib.parse.quote(message)
    return (f"https://wa.me/{phone}?text={encoded_msg}%0A"
            f"Source: fouzhan_marketing%0A"
            f"Brand: {brand}%0A"
            f"Campaign: {campaign}")

def get_qr_filename(brand, campaign):
    # Sanitize to ensure valid filenames if needed, but keeping simple for compatibility with existing files
    # If users used spaces before, we must match that or rename files. 
    # Current logic seems to be direct string concatenation.
    return f"{brand}_{campaign}.png"

def create_qr_image(url, brand, campaign):
    filename = get_qr_filename(brand, campaign)
    path = os.path.join(QR_CODE_FOLDER, filename)
    qrcode.make(url).save(path)
    return filename

class PDFReport(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 15)
        self.cell(0, 10, 'Marketing Performance Report', 0, 1, 'C')
        self.ln(5)
    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

def generate_reports(brand, campaigns_data, file_type):
    timestamp = datetime.now().strftime("%Y%m%d%H")
    if file_type == 'pdf':
        filename = f"report_{brand}_{timestamp}.pdf"
        filepath = os.path.join(PDF_REPORT_FOLDER, filename)
        pdf = PDFReport()
        pdf.add_page()
        pdf.set_font("Arial", size=12)
        pdf.cell(0, 10, f"Brand: {brand}", ln=True)
        pdf.cell(0, 10, f"Date: {datetime.now().strftime('%Y-%m-%d')}", ln=True)
        pdf.ln(10)
        # Headers
        pdf.set_font("Arial", "B", 12)
        pdf.cell(60, 10, "Campaign", 1)
        pdf.cell(50, 10, "Platform", 1)
        pdf.cell(30, 10, "Scans", 1, ln=True)
        # Content
        pdf.set_font("Arial", size=12)
        total_scans = 0
        for item in campaigns_data:
            pdf.cell(60, 10, str(item['campaign']), 1)
            pdf.cell(50, 10, str(item['platform']), 1)
            pdf.cell(30, 10, str(item['scans']), 1, ln=True)
            total_scans += item['scans']
        pdf.ln(10)
        pdf.cell(0, 10, f"Total Scans: {total_scans}", ln=True)
        pdf.output(filepath)
        return filepath
    
    elif file_type == 'excel':
        filename = f"report_{brand}_{timestamp}.xlsx"
        filepath = os.path.join(EXCEL_REPORT_FOLDER, filename)
        wb = Workbook()
        ws = wb.active
        ws.title = "Marketing Report"
        ws.append(["Marketing Performance Report"])
        ws.append(["Brand", brand])
        ws.append(["Date", datetime.now().strftime("%Y-%m-%d")])
        ws.append([])
        ws.append(["Campaign", "Platform", "Scans"])
        total_scans = 0
        for item in campaigns_data:
            ws.append([item['campaign'], item['platform'], item['scans']])
            total_scans += item['scans']
        ws.append([])
        ws.append(["Total Scans", total_scans])
        wb.save(filepath)
        return filepath

# ==========================================
# 4. APP ROUTES
# ==========================================
@app.route("/")
def index():
    if "user_id" in session:
        return redirect("/dashboard")
    return render_template("landing.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session["user_id"] = user.id
            session["role"] = user.role
            session["brand"] = user.brand
            return redirect("/dashboard")
        return render_template("login.html", error="Invalid Credentials")
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    selected_plan = request.args.get('plan', 'Starter')
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = request.form["password"]
        brand = request.form.get("brand", username)
        sector = request.form.get("business_sector")
        
        # Package plan-specific details
        extra_info = {}
        for key in ["target_goal", "reach", "client_count", "volume", "api_access"]:
            if key in request.form:
                extra_info[key] = request.form[key]
        
        if User.query.filter_by(username=username).first():
            return render_template("register.html", error="Username already exists", selected_plan=selected_plan)
        
        if email and User.query.filter_by(email=email).first():
            return render_template("register.html", error="Email already registered", selected_plan=selected_plan)
            
        new_user = User(
            username=username, 
            email=email, 
            brand=brand, 
            business_sector=sector,
            onboarding_data=extra_info,
            role="client"
        )
        new_user.set_password(password)
        
        # Assign Plan
        plan = db.session.query(Plan).filter_by(name=selected_plan).first()
        if plan:
            new_user.plan_id = plan.id
            
        try:
            db.session.add(new_user)
            db.session.commit()
            
            # If paid plan, redirect to checkout
            if plan and plan.price > 0:
                session['user_id'] = new_user.id # Store temporarily for checkout
                return redirect(url_for('create_checkout_session', plan_id=plan.id))
                
            return redirect("/login")
        except Exception as e:
            db.session.rollback()
            return render_template("register.html", error=f"Registration failed: {str(e)}", selected_plan=selected_plan)
            
    return render_template("register.html", selected_plan=selected_plan)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/create-checkout-session/<int:plan_id>")
def create_checkout_session(plan_id):
    user_id = session.get('user_id')
    if not user_id:
        return redirect("/register")
    
    user = db.session.get(User, user_id)
    plan = db.session.get(Plan, plan_id)
    
    if not plan or plan.price == 0:
        return redirect("/dashboard")

    # Developer Bypass: Redirect to a dummy success page instead of Stripe
    # This allows product development to continue without real Stripe Keys
    return redirect(url_for('payment_success', dummy=True, plan_id=plan.id, user_id=user.id))

@app.route("/payment-success")
def payment_success():
    # Handle Dummy Bypass
    is_dummy = request.args.get('dummy')
    if is_dummy:
        user_id = request.args.get('user_id')
        user = db.session.get(User, user_id)
        if user:
            user.subscription_status = 'active'
            db.session.commit()
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.role
            session['brand'] = user.brand
            return render_template("success_payment.html", session_id="DEV-MODE-ACTIVE")

    # Real Stripe Logic (Kept for later)
    session_id = request.args.get('session_id')
    if session_id:
        stripe_session = stripe.checkout.Session.retrieve(session_id)
        user_id = stripe_session.metadata.get('user_id')
        user = db.session.get(User, user_id)
        if user:
            user.stripe_customer_id = stripe_session.customer
            user.subscription_status = 'active'
            db.session.commit()
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.role
            session['brand'] = user.brand
            return render_template("success_payment.html", session_id=session_id)
            
    return redirect("/login")

@app.route("/payment-cancel")
def payment_cancel():
    return render_template("cancel_payment.html")

@app.route("/pricing")
def pricing():
    plans = Plan.query.all()
    return render_template("pricing.html", plans=plans)

@app.route("/solutions/<type>")
def solutions(type):
    if type == "starter":
        return render_template("solution_starter.html")
    elif type == "professional":
        return render_template("solution_prof.html")
    elif type == "growth":
        return render_template("solution_growth.html")
    elif type == "pro":
        return render_template("solution_pro.html")
    return redirect("/pricing")

@app.route("/dashboard")
def dashboard():
    if "role" not in session: return redirect("/")
    
    # If Admin, redirect to God Mode
    if session["role"] == "admin":
        return redirect("/super-admin")
    
    brand = session["brand"]
    selected_month = request.args.get('month', datetime.now().strftime('%Y-%m'))
    
    # Calculate Date Range for Filter
    start_date = datetime.strptime(selected_month, '%Y-%m')
    # End date is start of next month
    if start_date.month == 12:
        end_date = datetime(start_date.year + 1, 1, 1)
    else:
        end_date = datetime(start_date.year, start_date.month + 1, 1)

    # 1. Overview Table Data (Campaign Attributes)
    query = db.session.query(
        Campaign.id, Campaign.brand, Campaign.campaign, Campaign.platform, 
        Campaign.bookings,
        func.count(ScanLog.id).label('scan_count')
    ).outerjoin(ScanLog, (ScanLog.campaign_id == Campaign.id) & (ScanLog.scanned_at >= start_date) & (ScanLog.scanned_at < end_date)).group_by(Campaign.id)

    if session["role"] != "admin":
        query = query.filter(Campaign.user_id == session.get("user_id"))
        
    results = query.all()
    campaigns_data = []
    for r in results:
        campaigns_data.append({
            'id': r.id,
            'brand': r.brand,
            'campaign': r.campaign,
            'platform': r.platform,
            'scans': r.scan_count,
            'bookings': r.bookings
        })

    # 2b. Fetch Leads for Enterprise/Pro users
    leads_query = Lead.query.join(Campaign).filter(
        Lead.created_at >= start_date,
        Lead.created_at < end_date
    )
    if session["role"] != "admin":
        leads_query = leads_query.filter(Campaign.user_id == session.get("user_id"))
    
    leads = leads_query.order_by(Lead.created_at.desc()).all()
    
    # Calculate Total Bookings
    total_bookings = sum(c['bookings'] for c in campaigns_data)
    total_scans = sum(c['scans'] for c in campaigns_data)
    
    conversion_rate = 0
    if total_scans > 0:
        conversion_rate = int((total_bookings / total_scans) * 100)
    elif total_bookings > 0:
        conversion_rate = 100 # If manual bookings exist but no scans tracked (edge case)

    # 3. Analytics for Charts (Filtered by Date)
    # A. Scans (Daily Timeline within selected month)
    date_query = db.session.query(
        func.date(ScanLog.scanned_at).label('date'),
        func.count(ScanLog.id)
    ).join(Campaign).filter(
        ScanLog.scanned_at >= start_date,
        ScanLog.scanned_at < end_date
    )
    
    if session["role"] != "admin":
        date_query = date_query.filter(Campaign.user_id == session.get("user_id"))
        
    date_stats = date_query.group_by(func.date(ScanLog.scanned_at)).all()
    
    dates = [str(d[0]) for d in date_stats]
    counts = [d[1] for d in date_stats]
    
    # B. Device Split (Doughnut) - Replaces Platform Split
    device_query = db.session.query(
        ScanLog.device, func.count(ScanLog.id)
    ).join(Campaign).filter(
        ScanLog.scanned_at >= start_date,
        ScanLog.scanned_at < end_date
    )
    
    if session["role"] != "admin":
        device_query = device_query.filter(Campaign.user_id == session.get("user_id"))
        
    device_query = device_query.group_by(ScanLog.device)
        
    device_stats = device_query.all()
    # Handle case where device might be None
    device_labels = [(d[0] or "Unknown") for d in device_stats]
    device_data = [d[1] for d in device_stats]

    # C. Hourly Traffic (Heatmap Data)
    # Note: 'extract' is generic, check DB compatibility. For Postgres 'extract(hour from ...)' works.
    hourly_query = db.session.query(
        func.extract('hour', ScanLog.scanned_at).label('hour'),
        func.count(ScanLog.id)
    ).join(Campaign).filter(
        ScanLog.scanned_at >= start_date,
        ScanLog.scanned_at < end_date
    )
    
    if session["role"] != "admin":
        hourly_query = hourly_query.filter(Campaign.user_id == session.get("user_id"))
    
    hourly_stats = hourly_query.group_by('hour').all()
    
    # Process into 0-23 list
    hour_map = {int(h[0]): h[1] for h in hourly_stats}
    hourly_labels = [f"{i}:00" for i in range(24)]
    hourly_data = [hour_map.get(i, 0) for i in range(24)]

    # D. Recent Scans (Live Log)
    recent_query = db.session.query(
        ScanLog.scanned_at, ScanLog.device, ScanLog.ip_address, Campaign.brand
    ).join(Campaign)
    
    if session["role"] != "admin":
        recent_query = recent_query.filter(Campaign.user_id == session.get("user_id"))
        
    recent_scans = recent_query.order_by(ScanLog.scanned_at.desc()).limit(10).all()

    chart_data = {
        "dates": json.dumps(dates),
        "counts": json.dumps(counts),
        "dev_labels": json.dumps(device_labels),
        "dev_data": json.dumps(device_data),
        "hourly_labels": json.dumps(hourly_labels),
        "hourly_data": json.dumps(hourly_data)
    }

    user = db.session.get(User, session["user_id"])
    template = "admin_dashboard.html" if session["role"] == "admin" else "client_dashboard.html"
    return render_template(template, 
                           campaigns=campaigns_data, 
                           brand=brand, 
                           user=user,
                           charts=chart_data,
                           recent_scans=recent_scans,
                           metrics={
                               "total_scans": total_scans,
                               "total_bookings": total_bookings,
                               "conversion_rate": conversion_rate
                           },
                           leads=leads,
                           plan=user.plan if user else None,
                           selected_month=selected_month)

@app.route("/super-admin")
def super_admin():
    if "role" not in session or session["role"] != "admin":
        return redirect("/")
        
    # 1. Fetch All Users with Plan Info
    users = db.session.query(User).options(db.joinedload(User.plan)).all()
    
    # 2. Calculate Global Stats
    total_users = len(users)
    active_subs = 0
    mrr_total = 0
    total_scans = db.session.query(func.count(ScanLog.id)).scalar()
    
    user_data = []
    for u in users:
        # Get scan count for this user
        scan_count = db.session.query(func.count(ScanLog.id)).join(Campaign).filter(Campaign.user_id == u.id).scalar()
        
        # Calculate Revenue if Active
        revenue = 0
        if u.subscription_status == 'active' and u.plan:
            active_subs += 1
            mrr_total += u.plan.price
            
        user_data.append({
            'username': u.username,
            'email': u.email,
            'brand': u.brand,
            'plan': u.plan,
            'subscription_status': u.subscription_status,
            'scan_count': scan_count or 0
        })
        
    return render_template("super_admin.html", 
                           users=user_data,
                           total_users=total_users,
                           active_subs=active_subs,
                           mrr_total=mrr_total,
                           total_scans=total_scans or 0)

@app.route("/update_bookings", methods=["POST"])
def update_bookings():
    if "role" not in session: return "Unauthorized", 401
    
    campaign_id = request.form.get("campaign_id")
    bookings = request.form.get("bookings")
    
    campaign = db.session.get(Campaign, campaign_id)
    if campaign:
        if session["role"] != "admin" and campaign.brand != session["brand"]:
            return "Unauthorized", 401
            
        campaign.bookings = int(bookings)
        db.session.commit()
    
    return redirect(request.referrer)

@app.route("/generate_qr", methods=["POST"])
def generate_qr():
    if "user_id" not in session: return redirect("/login")
    
    user = db.session.get(User, session["user_id"])
    if not user: return redirect("/login")
    
    # Check Plan Limits
    campaign_count = Campaign.query.filter_by(user_id=user.id).count()
    max_c = user.plan.max_campaigns if user.plan else 1
    
    if campaign_count >= max_c:
        return f"""
        <div style="font-family: sans-serif; text-align: center; padding: 50px; color: #f8fafc; background: #020617; min-h-screen;">
            <h2 style="color: #f43f5e;">Hub Limit Reached!</h2>
            <p>Your {user.plan.name if user.plan else 'Free'} plan allows only {max_c} Active Hub(s).</p>
            <br>
            <a href='/pricing' style="background: #4f46e5; color: white; padding: 10px 20px; text-decoration: none; border-radius: 8px;">Upgrade Now</a>
            <br><br>
            <a href='/dashboard' style="color: #64748b;">Back to Dashboard</a>
        </div>
        """

    brand = request.form["brand"]
    campaign_name = request.form.get("campaign_name", "Main")
    platform = "WhatsApp"
    phone = request.form.get("phone", "919999999999")
    
    # Advanced SaaS Fields
    ai_knowledge = request.form.get("ai_knowledge")
    pixel_id = request.form.get("pixel_id")
    collect_leads = 'collect_leads' in request.form
    show_verification = 'show_verification' in request.form
    
    # Growth Plan UTMs
    utm_source = request.form.get("utm_source")
    utm_medium = request.form.get("utm_medium")
    utm_campaign_name = request.form.get("utm_campaign_name")

    # 1. Create DB Entry
    whatsapp_url = generate_whatsapp_url(phone, "Hello, I'm interested!", brand, campaign_name)
    
    new_campaign = Campaign(
        user_id=user.id,
        brand=brand, 
        campaign=campaign_name, 
        platform=platform, 
        destination_url=whatsapp_url,
        ai_knowledge=ai_knowledge,
        pixel_id=pixel_id,
        collect_leads=collect_leads,
        show_verification=show_verification,
        utm_source=utm_source,
        utm_medium=utm_medium,
        utm_campaign_name=utm_campaign_name
    )
    db.session.add(new_campaign)
    db.session.commit()

    # 2. Generate Tracking URL & QR Code
    tracking_url = f"{BASE_URL}/track/{new_campaign.id}"
    filename = create_qr_image(tracking_url, brand, campaign_name)

    return f"""
    <div style="font-family: 'Outfit', sans-serif; text-align: center; padding: 100px 20px; background: #020617; color: white; min-height: 100vh;">
        <div style="background: rgba(30, 41, 59, 0.4); backdrop-filter: blur(10px); border: 1px solid rgba(255,255,255,0.1); padding: 40px; border-radius: 30px; max-width: 500px; margin: 0 auto; box-shadow: 0 25px 50px -12px rgba(0,0,0,0.5);">
            <div style="width: 60px; height: 60px; bg: #4f46e5; background: #4f46e5; border-radius: 15px; margin: 0 auto 20px; display: flex; align-items: center; justify-content: center; font-size: 30px;">✓</div>
            <h2 style="font-size: 2rem; font-weight: 800; margin-bottom: 10px;">Hub Deployed!</h2>
            <p style="color: #94a3b8; margin-bottom: 30px;">Your Intelligent Hub for {brand} is now live.</p>
            
            <div style="background: white; padding: 20px; border-radius: 20px; display: inline-block; margin-bottom: 30px;">
                <img src='/static/qr_codes/{filename}' style='width:250px;'>
            </div>
            
            <div style="display: flex; flex-direction: column; gap: 15px;">
                <a href='/static/qr_codes/{filename}' download style="background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%); color: white; padding: 15px; text-decoration: none; border-radius: 15px; font-weight: 700; box-shadow: 0 10px 15px -3px rgba(99, 102, 241, 0.4);">Download QR Code</a>
                <a href='/dashboard' style="color: #94a3b8; text-decoration: none; font-weight: 600; font-size: 0.9rem;">Return to Command Center</a>
            </div>
        </div>
    </div>
    """

@app.route("/track/<int:campaign_id>")
def track_scan(campaign_id):
    campaign = db.session.get(Campaign, campaign_id)
    if not campaign: return "Invalid QR Code", 404
    
    # 1. Analytics Capture
    ua_string = request.user_agent.string
    ip = request.remote_addr
    device = "Mobile" if any(x in ua_string.lower() for x in ['mobile', 'android', 'iphone']) else "Desktop"
    
    log = ScanLog(
        campaign_id=campaign_id,
        ip_address=ip,
        user_agent=ua_string,
        device=device,
        referrer=request.referrer
    )
    db.session.add(log)
    db.session.commit()
    
    # UTM Attribution Helper
    final_url = campaign.destination_url
    if campaign.utm_source or campaign.utm_medium or campaign.utm_campaign_name:
        params = []
        if campaign.utm_source: params.append(f"utm_source={urllib.parse.quote(campaign.utm_source)}")
        if campaign.utm_medium: params.append(f"utm_medium={urllib.parse.quote(campaign.utm_medium)}")
        if campaign.utm_campaign_name: params.append(f"utm_campaign={urllib.parse.quote(campaign.utm_campaign_name)}")
        
        sep = "&" if "?" in final_url else "?"
        final_url += sep + "&".join(params)
    
    # 2. Advanced Feature Routing
    if campaign.ai_knowledge or campaign.pixel_id or campaign.collect_leads or campaign.show_verification:
        return render_template("bridge.html", campaign=campaign, final_url=final_url)
        
    return redirect(final_url)

@app.route("/capture_lead", methods=["POST"])
def capture_lead():
    campaign_id = request.form.get("campaign_id")
    campaign = Campaign.query.get_or_404(campaign_id)
    
    new_lead = Lead(
        campaign_id=campaign_id,
        name=request.form.get("name"),
        email=request.form.get("email"),
        phone=request.form.get("phone")
    )
    db.session.add(new_lead)
    db.session.commit()
    
    # Apply UTMs to redirect after lead capture too
    final_url = campaign.destination_url
    if campaign.utm_source or campaign.utm_medium or campaign.utm_campaign_name:
        params = []
        if campaign.utm_source: params.append(f"utm_source={urllib.parse.quote(campaign.utm_source)}")
        if campaign.utm_medium: params.append(f"utm_medium={urllib.parse.quote(campaign.utm_medium)}")
        if campaign.utm_campaign_name: params.append(f"utm_campaign={urllib.parse.quote(campaign.utm_campaign_name)}")
        sep = "&" if "?" in final_url else "?"
        final_url += sep + "&".join(params)

    return redirect(final_url)

@app.route("/api/ai_chat", methods=["POST"])
def ai_chat():
    data = request.json
    campaign_id = data.get("campaign_id")
    user_message = data.get("message")
    
    campaign = Campaign.query.get_or_404(campaign_id)
    kb = campaign.ai_knowledge or "You are a helpful assistant."
    
    prompt = f"""
    You are an AI assistant for the brand: {campaign.brand}.
    Use the following business information to answer the customer:
    {kb}
    
    Customer says: {user_message}
    Answer concisely and professionally. If you don't know something, ask them to contact the shop on WhatsApp.
    """
    
    try:
        response = client.models.generate_content(
            model='gemini-1.5-flash',
            contents=prompt
        )
        return {"response": response.text}
    except Exception as e:
        return {"response": "I'm having a technical moment. Please try again or message us on WhatsApp!"}

@app.route("/generate_api_key", methods=["POST"])
def generate_api_key():
    if "user_id" not in session: return "Unauthorized", 401
    user = db.session.get(User, session["user_id"])
    
    # Only for Pro/Enterprise users
    if not user.plan or user.plan.name != "Pro/Enterprise":
        return "Upgrade to Enterprise for API Access", 403
        
    user.api_key = f"qrh_{secrets.token_hex(24)}"
    db.session.commit()
    return redirect("/dashboard")

# Choice B: Programmatic Generation API
@app.route("/api/v1/generate", methods=["POST"])
def api_generate_qr():
    key = request.headers.get("X-API-KEY")
    user = User.query.filter_by(api_key=key).first()
    if not user: return {"error": "Invalid API Key"}, 401
    
    data = request.json
    brand = data.get("brand", user.brand)
    campaign_name = data.get("campaign_name", "API_Batch")
    phone = data.get("phone")
    
    if not phone: return {"error": "Phone number required"}, 400
    
    # Logic similar to generate_qr but for bulk automation
    whatsapp_url = generate_whatsapp_url(phone, "Hello!", brand, campaign_name)
    
    new_campaign = Campaign(
        user_id=user.id,
        brand=brand,
        campaign=campaign_name,
        platform="WhatsApp",
        destination_url=whatsapp_url,
        ai_knowledge=data.get("ai_knowledge"),
        pixel_id=data.get("pixel_id"),
        collect_leads=data.get("collect_leads", False),
        show_verification=data.get("show_verification", False),
        utm_source=data.get("utm_source", "API"),
        utm_medium=data.get("utm_medium", "Programmatic"),
        utm_campaign_name=data.get("utm_campaign_name", "Automation")
    )
    db.session.add(new_campaign)
    db.session.commit()
    
    tracking_url = f"{BASE_URL}/track/{new_campaign.id}"
    return {
        "status": "success",
        "campaign_id": new_campaign.id,
        "tracking_url": tracking_url,
        "whatsapp_url": whatsapp_url
    }

@app.route("/delete_campaign/<int:campaign_id>")
def delete_campaign_route(campaign_id):
    if session.get("role") == "admin":
        campaign = db.session.get(Campaign, campaign_id)
        if campaign:
            db.session.delete(campaign)
            db.session.commit()
    return redirect("/dashboard")

@app.route("/download_report/<type>")
def download_report(type):
    if "role" not in session: return redirect("/")
    
    brand = session.get("brand") or "All_Brands"
    
    # Fetch Data
    query = db.session.query(
        Campaign.campaign, Campaign.platform, func.count(ScanLog.id).label('scan_count')
    ).outerjoin(ScanLog).group_by(Campaign.id)
    
    if session["role"] != "admin":
        query = query.filter(Campaign.user_id == session.get("user_id"))
        
    results = [{"campaign": r[0], "platform": r[1], "scans": r[2]} for r in query.all()]
    
    # Generate File
    filepath = generate_reports(brand, results, type)
    if filepath:
        return send_file(filepath, as_attachment=True)
    return "Invalid Report Type", 400

@app.route("/api/messages/<int:campaign_id>", methods=["GET"])
def get_messages(campaign_id):
    if "role" not in session: return {"error": "Unauthorized"}, 401
    
    # Security: Clients can only see their own brand's messages
    campaign = db.get_or_404(Campaign, campaign_id)
    if session["role"] != "admin" and campaign.brand != session["brand"]:
        return {"error": "Unauthorized"}, 401
        
    messages = Message.query.filter_by(campaign_id=campaign_id).order_by(Message.timestamp.asc()).all()
    
    # Mark as read if the viewer is NOT the sender
    # e.g. If Admin views, mark Client messages as read.
    viewer_role = session["role"]
    for msg in messages:
        if msg.sender_role != viewer_role and not msg.is_read:
            msg.is_read = True
    db.session.commit()
    
    return json.dumps([{
        "id": m.id,
        "sender": "Admin" if m.sender_role == "admin" else campaign.brand,
        "role": m.sender_role,
        "content": m.content,
        "timestamp": m.timestamp.strftime("%b %d, %H:%M"),
        "is_read": m.is_read
    } for m in messages])

@app.route("/api/messages/send", methods=["POST"])
def send_message():
    if "role" not in session: return {"error": "Unauthorized"}, 401
    
    data = request.json
    campaign_id = data.get("campaign_id")
    content = data.get("content")
    
    campaign = Campaign.query.get_or_404(campaign_id)
    if session["role"] != "admin" and campaign.brand != session["brand"]:
        return {"error": "Unauthorized"}, 401
        
    new_msg = Message(
        campaign_id=campaign_id,
        sender_role=session["role"],
        content=content
    )
    db.session.add(new_msg)
    db.session.commit()
    return {"status": "success"}

if __name__ == "__main__":
    with app.app_context():
        try:
            db.create_all()
            if not Plan.query.first():
                plans = [
                    Plan(name="Free", price=0, max_campaigns=1),
                    Plan(name="Starter", price=29, max_campaigns=999),
                    Plan(name="Professional", price=49, max_campaigns=999),
                    Plan(name="Growth", price=79, max_campaigns=999),
                    Plan(name="Pro/Enterprise", price=249, max_campaigns=999)
                ]
                db.session.add_all(plans)
                db.session.commit()
            
            # Auto-assign Admin to Enterprise
            admin = User.query.filter_by(role="admin").first()
            if admin:
                admin_plan = Plan.query.filter_by(name="Pro/Enterprise").first()
                if admin_plan:
                    admin.plan_id = admin_plan.id
                    db.session.commit()
            
            if not admin: # If admin user doesn't exist, create one
                admin_plan = Plan.query.filter_by(name="Pro/Enterprise").first()
                admin = User(username="admin", role="admin", brand="All_Brands", plan_id=admin_plan.id if admin_plan else None)
                admin.set_password("admin123")
                db.session.add(admin)
                db.session.commit()
        except Exception as e:
            print(f"Startup error: {e}")
    app.run(debug=True, host='0.0.0.0')