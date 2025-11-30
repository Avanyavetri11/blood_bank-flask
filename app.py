import os
from datetime import datetime, date
from functools import wraps
import smtplib
from email.mime.text import MIMEText

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, jsonify, abort
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

from config import Config

app = Flask(__name__)
app.config.from_object(Config)
db = SQLAlchemy(app)

BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]

# Models
class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

class Donor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    weight = db.Column(db.Float, nullable=False)
    blood_group = db.Column(db.String(4), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    address = db.Column(db.Text, nullable=True)
    last_donation_date = db.Column(db.Date, nullable=True)
    donations = db.relationship("Donation", backref="donor", cascade="all, delete-orphan")

class Donation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    donor_id = db.Column(db.Integer, db.ForeignKey("donor.id"), nullable=False)
    units = db.Column(db.Integer, nullable=False, default=1)
    donated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

class BloodStock(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    blood_group = db.Column(db.String(4), unique=True, nullable=False)
    units = db.Column(db.Integer, nullable=False, default=0)

class EmergencyRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), nullable=True)
    phone = db.Column(db.String(20), nullable=False)
    blood_group = db.Column(db.String(4), nullable=False)
    units = db.Column(db.Integer, nullable=False, default=1)
    status = db.Column(db.String(20), nullable=False, default="pending")  # pending/approved/rejected
    request_date = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

# Utility
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "admin_id" not in session:
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    return wrapper

def init_db_and_seed():
    db.create_all()
    # Seed stock groups
    if BloodStock.query.count() == 0:
        for g in BLOOD_GROUPS:
            db.session.add(BloodStock(blood_group=g, units=0))
        db.session.commit()
    # Seed admin
    if Admin.query.count() == 0:
        admin = Admin(
            username=app.config["DEFAULT_ADMIN_USERNAME"],
            full_name=app.config["DEFAULT_ADMIN_NAME"],
            password_hash=generate_password_hash(app.config["DEFAULT_ADMIN_PASSWORD"])
        )
        db.session.add(admin)
        db.session.commit()
        print(f"[Init] Admin created -> username: {admin.username} / password: {app.config['DEFAULT_ADMIN_PASSWORD']} (change after login!)")

@app.before_request
def ensure_db():
    # Create tables on first request (safe to call repeatedly)
    if not hasattr(app, "_db_inited"):
        init_db_and_seed()
        app._db_inited = True

def adjust_stock(blood_group: str, delta: int) -> bool:
    stock = BloodStock.query.filter_by(blood_group=blood_group).first()
    if not stock:
        return False
    if delta < 0 and stock.units + delta < 0:
        return False
    stock.units += delta
    db.session.commit()
    return True

def low_stock_groups():
    threshold = app.config["LOW_STOCK_THRESHOLD"]
    low = BloodStock.query.filter(BloodStock.units < threshold).all()
    return low

def send_email_if_enabled(to_email: str, subject: str, body: str):
    if not app.config["ENABLE_EMAIL_NOTIFICATIONS"]:
        return
    if not to_email:
        return
    host = app.config["SMTP_HOST"]
    user = app.config["SMTP_USER"]
    pwd = app.config["SMTP_PASSWORD"]
    port = app.config["SMTP_PORT"]
    use_tls = app.config["SMTP_USE_TLS"]
    if not host or not user or not pwd:
        print("[Email] SMTP not configured. Skipping.")
        return
    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = user
        msg["To"] = to_email
        server = smtplib.SMTP(host, port)
        if use_tls:
            server.starttls()
        server.login(user, pwd)
        server.sendmail(user, [to_email], msg.as_string())
        server.quit()
        print(f"[Email] Sent to {to_email}")
    except Exception as e:
        print(f"[Email] Failed: {e}")

# Routes: Auth
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","")
        admin = Admin.query.filter_by(username=username).first()
        if admin and check_password_hash(admin.password_hash, password):
            session["admin_id"] = admin.id
            session["admin_name"] = admin.full_name
            flash("Welcome back!", "success")
            return redirect(request.args.get("next") or url_for("dashboard"))
        flash("Invalid credentials", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out", "info")
    return redirect(url_for("login"))

# Routes: Dashboard
@app.route("/")
@login_required
def dashboard():
    total_donors = Donor.query.count()
    pending_requests = EmergencyRequest.query.filter_by(status="pending").count()
    stock = BloodStock.query.order_by(BloodStock.blood_group).all()
    low = low_stock_groups()
    chart_labels = [s.blood_group for s in stock]
    chart_values = [s.units for s in stock]
    return render_template(
        "dashboard.html",
        total_donors=total_donors,
        pending_requests=pending_requests,
        stock=stock,
        low=low,
        chart_labels=chart_labels,
        chart_values=chart_values
    )

# Routes: Donors
@app.route("/donors")
@login_required
def donors():
    q = request.args.get("q", "").strip()
    donors = Donor.query
    if q:
        donors = donors.filter(
            (Donor.name.ilike(f"%{q}%")) |
            (Donor.phone.ilike(f"%{q}%")) |
            (Donor.blood_group.ilike(f"%{q}%"))
        )
    donors = donors.order_by(Donor.name.asc()).all()
    return render_template("donors.html", donors=donors, q=q)

@app.route("/donors/add", methods=["GET","POST"])
@login_required
def donor_add():
    if request.method == "POST":
        name = request.form.get("name","").strip()
        age = int(request.form.get("age") or 0)
        weight = float(request.form.get("weight") or 0)
        blood_group = request.form.get("blood_group")
        phone = request.form.get("phone","").strip()
        address = request.form.get("address","").strip()
        # Validations
        if age < 18 or age > 60:
            flash("Age must be between 18 and 60.", "warning")
            return render_template("donor_add.html", BLOOD_GROUPS=BLOOD_GROUPS)
        if weight <= 50:
            flash("Weight must be greater than 50 kg.", "warning")
            return render_template("donor_add.html", BLOOD_GROUPS=BLOOD_GROUPS)
        if blood_group not in BLOOD_GROUPS:
            flash("Invalid blood group.", "warning")
            return render_template("donor_add.html", BLOOD_GROUPS=BLOOD_GROUPS)
        donor = Donor(
            name=name, age=age, weight=weight,
            blood_group=blood_group, phone=phone, address=address
        )
        db.session.add(donor)
        db.session.commit()
        flash("Donor added.", "success")
        return redirect(url_for("donors"))
    return render_template("donor_add.html", BLOOD_GROUPS=BLOOD_GROUPS)

@app.route("/donors/<int:donor_id>/edit", methods=["GET","POST"])
@login_required
def donor_edit(donor_id):
    donor = Donor.query.get_or_404(donor_id)
    if request.method == "POST":
        donor.name = request.form.get("name","").strip()
        donor.age = int(request.form.get("age") or donor.age)
        donor.weight = float(request.form.get("weight") or donor.weight)
        donor.blood_group = request.form.get("blood_group") or donor.blood_group
        donor.phone = request.form.get("phone","").strip()
        donor.address = request.form.get("address","").strip()
        if donor.age < 18 or donor.age > 60:
            flash("Age must be between 18 and 60.", "warning")
            return render_template("donor_edit.html", donor=donor, BLOOD_GROUPS=BLOOD_GROUPS)
        if donor.weight <= 50:
            flash("Weight must be greater than 50 kg.", "warning")
            return render_template("donor_edit.html", donor=donor, BLOOD_GROUPS=BLOOD_GROUPS)
        if donor.blood_group not in BLOOD_GROUPS:
            flash("Invalid blood group.", "warning")
            return render_template("donor_edit.html", donor=donor, BLOOD_GROUPS=BLOOD_GROUPS)
        db.session.commit()
        flash("Donor updated.", "success")
        return redirect(url_for("donors"))
    return render_template("donor_edit.html", donor=donor, BLOOD_GROUPS=BLOOD_GROUPS)

@app.route("/donors/<int:donor_id>/delete", methods=["POST"])
@login_required
def donor_delete(donor_id):
    donor = Donor.query.get_or_404(donor_id)
    db.session.delete(donor)
    db.session.commit()
    flash("Donor deleted.", "info")
    return redirect(url_for("donors"))

@app.route("/donors/<int:donor_id>")
@login_required
def donor_view(donor_id):
    donor = Donor.query.get_or_404(donor_id)
    donations = Donation.query.filter_by(donor_id=donor.id).order_by(Donation.donated_at.desc()).all()
    return render_template("donor_view.html", donor=donor, donations=donations)

@app.route("/donors/<int:donor_id>/donate", methods=["POST"])
@login_required
def donor_donate(donor_id):
    donor = Donor.query.get_or_404(donor_id)
    units = int(request.form.get("units") or 1)
    date_str = request.form.get("date")
    donated_at = datetime.utcnow()
    if date_str:
        try:
            donated_at = datetime.strptime(date_str, "%Y-%m-%d")
        except:
            pass
    if units <= 0:
        flash("Units must be positive.", "warning")
        return redirect(url_for("donor_view", donor_id=donor_id))
    # Add donation
    donation = Donation(donor_id=donor.id, units=units, donated_at=donated_at)
    donor.last_donation_date = donated_at.date()
    db.session.add(donation)
    # Increase stock
    if not adjust_stock(donor.blood_group, units):
        db.session.rollback()
        flash("Failed to update stock.", "danger")
        return redirect(url_for("donor_view", donor_id=donor_id))
    db.session.commit()
    flash("Donation recorded and stock updated.", "success")
    return redirect(url_for("donor_view", donor_id=donor_id))

# Routes: Stock
@app.route("/stock")
@login_required
def stock():
    stock = BloodStock.query.order_by(BloodStock.blood_group).all()
    threshold = app.config["LOW_STOCK_THRESHOLD"]
    return render_template("stock.html", stock=stock, threshold=threshold)

@app.route("/stock/<int:stock_id>/edit", methods=["GET","POST"])
@login_required
def stock_edit(stock_id):
    s = BloodStock.query.get_or_404(stock_id)
    if request.method == "POST":
        action = request.form.get("action")
        units = int(request.form.get("units") or 0)
        if units <= 0:
            flash("Units must be positive.", "warning")
            return render_template("stock_edit.html", s=s)
        delta = units if action == "add" else -units
        if not adjust_stock(s.blood_group, delta):
            flash("Insufficient stock to reduce.", "danger")
            return render_template("stock_edit.html", s=s)
        flash("Stock updated.", "success")
        return redirect(url_for("stock"))
    return render_template("stock_edit.html", s=s)

# Routes: Emergency
@app.route("/emergency")
@login_required
def emergency():
    status = request.args.get("status", "pending")
    q = EmergencyRequest.query
    if status in ["pending","approved","rejected"]:
        q = q.filter_by(status=status)
    requests_ = q.order_by(EmergencyRequest.request_date.desc()).all()
    return render_template("emergency.html", reqs=requests_, current_status=status)

@app.route("/emergency/<int:req_id>", methods=["GET","POST"])
@login_required
def emergency_view(req_id):
    req = EmergencyRequest.query.get_or_404(req_id)
    if request.method == "POST":
        action = request.form.get("action")
        if action == "approve":
            # Check stock
            stock = BloodStock.query.filter_by(blood_group=req.blood_group).first()
            if not stock or stock.units < req.units:
                flash("Not enough stock to approve this request.", "danger")
                return render_template("emergency_view.html", req=req)
            # Reduce stock + mark approved
            if adjust_stock(req.blood_group, -req.units):
                req.status = "approved"
                db.session.commit()
                # Notify (optional)
                send_email_if_enabled(
                    req.email,
                    "Blood Request Approved",
                    f"Your request for {req.units} units of {req.blood_group} has been approved."
                )
                flash("Request approved. Stock updated.", "success")
            else:
                flash("Failed to update stock.", "danger")
        elif action == "reject":
            req.status = "rejected"
            db.session.commit()
            send_email_if_enabled(
                req.email,
                "Blood Request Rejected",
                f"Unfortunately your request for {req.units} units of {req.blood_group} has been rejected."
            )
            flash("Request rejected.", "info")
        elif action == "pending":
            req.status = "pending"
            db.session.commit()
            flash("Request set to pending.", "secondary")
        return redirect(url_for("emergency_view", req_id=req.id))
    return render_template("emergency_view.html", req=req)

# Public request form
@app.route("/request-blood", methods=["GET","POST"])
def request_blood_public():
    if request.method == "POST":
        name = request.form.get("name","").strip()
        phone = request.form.get("phone","").strip()
        email = request.form.get("email","").strip()
        blood_group = request.form.get("blood_group")
        units = int(request.form.get("units") or 1)
        if not name or not phone or blood_group not in BLOOD_GROUPS or units <= 0:
            flash("Please fill all required fields correctly.", "warning")
            return render_template("emergency_request_public.html", BLOOD_GROUPS=BLOOD_GROUPS)
        req = EmergencyRequest(
            name=name, phone=phone, email=email,
            blood_group=blood_group, units=units, status="pending"
        )
        db.session.add(req)
        db.session.commit()
        flash("Request submitted. We will notify you soon.", "success")
        return redirect(url_for("request_blood_public"))
    return render_template("emergency_request_public.html", BLOOD_GROUPS=BLOOD_GROUPS)

# API Endpoints (basic)
@app.route("/api/stock")
def api_stock():
    stock = BloodStock.query.order_by(BloodStock.blood_group).all()
    return jsonify([
        {"blood_group": s.blood_group, "units": s.units} for s in stock
    ])

@app.route("/api/donors/count")
def api_donors_count():
    return jsonify({"total_donors": Donor.query.count()})

@app.route("/api/emergency/pending")
def api_emergency_pending():
    return jsonify({"pending_requests": EmergencyRequest.query.filter_by(status="pending").count()})

@app.route("/health")
def health():
    return "ok", 200

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0")