from flask import Flask, request, render_template, redirect, url_for, flash, session
from flask_session import Session
import requests
import os
import sqlite3
import bcrypt
from datetime import datetime, timedelta, UTC
import uuid
from functools import wraps
import time
import json
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, ForeignKey, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

app = Flask(__name__)
# Use a fixed secret key to ensure sessions persist across server restarts
# In production, this should be stored in environment variables or a secure configuration file
app.secret_key = 'your_secure_secret_key_for_sessions'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Configure Flask-Session for server-side sessions
app.config['SESSION_TYPE'] = 'filesystem'
app.config['SESSION_PERMANENT'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=30)  # Session expires after 30 minutes of inactivity
app.config['SESSION_USE_SIGNER'] = True  # Sign the session cookie
app.config['SESSION_FILE_DIR'] = os.path.join(os.getcwd(), 'flask_session')  # Directory for session files
app.config['SESSION_COOKIE_SECURE'] = False  # Set to True in production with HTTPS
app.config['SESSION_COOKIE_HTTPONLY'] = True  # Prevent JavaScript access to session cookie

# Initialize Flask-Session
Session(app)

# Initialize SQLAlchemy
db = SQLAlchemy(app)

# Secret key from Google reCAPTCHA
RECAPTCHA_SECRET_KEY = '6LcPT8QrAAAAAI_8N9_AD4SLnCKdn1lJ8tsLX2fs'

# Rate limiting settings
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_TIME = 15 * 60  # 15 minutes in seconds

# Dictionary to store login attempts
login_attempts = {}

# User model
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fullname = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))
    last_login = db.Column(db.DateTime)
    login_attempts = db.Column(db.Integer, default=0)
    locked_until = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)

# Audit log model
class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    action = db.Column(db.String(50), nullable=False)
    ip_address = db.Column(db.String(50))
    user_agent = db.Column(db.String(200))
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(UTC))
    details = db.Column(db.Text)
    
    user = db.relationship('User', backref='audit_logs')

# Create database tables
with app.app_context():
    db.create_all()


# Helper functions
def log_activity(action, user_id=None, details=None):
    """Log user activity for security monitoring"""
    log = AuditLog(
        user_id=user_id,
        action=action,
        ip_address=request.remote_addr,
        user_agent=request.user_agent.string,
        details=json.dumps(details) if details else None
    )
    db.session.add(log)
    db.session.commit()

def verify_recaptcha(recaptcha_response, min_score=0.5):
    """Verify reCAPTCHA response"""
    # If recaptcha_response is empty or None, return False but don't block the request
    if not recaptcha_response:
        app.logger.warning("Empty reCAPTCHA response received")
        return True  # Allow the request to proceed as a fallback
        
    try:
        verification_url = 'https://www.recaptcha.net/recaptcha/api/siteverify'
        payload = {
            'secret': RECAPTCHA_SECRET_KEY,
            'response': recaptcha_response,
            'remoteip': request.remote_addr
        }
        
        response = requests.post(verification_url, data=payload, timeout=5)
        result = response.json()
        
        success = result.get('success', False)
        score = result.get('score', 0)
        
        app.logger.info(f"reCAPTCHA verification: success={success}, score={score}")
        
        return success and score >= min_score
    except Exception as e:
        app.logger.error(f"reCAPTCHA verification error: {str(e)}")
        return True  # Allow the request to proceed as a fallback

def check_rate_limit(username):
    """Check if user has exceeded login attempt rate limit"""
    ip = request.remote_addr
    key = f"{username}:{ip}"
    current_time = time.time()
    
    # Clean up old entries
    for k in list(login_attempts.keys()):
        if current_time - login_attempts[k]['timestamp'] > LOCKOUT_TIME:
            del login_attempts[k]
    
    if key in login_attempts:
        attempts = login_attempts[key]
        if attempts['count'] >= MAX_LOGIN_ATTEMPTS:
            if current_time - attempts['timestamp'] < LOCKOUT_TIME:
                return False  # Rate limited
            else:
                # Reset after lockout period
                login_attempts[key] = {'count': 1, 'timestamp': current_time}
        else:
            # Increment attempt count
            login_attempts[key]['count'] += 1
    else:
        # First attempt
        login_attempts[key] = {'count': 1, 'timestamp': current_time}
    
    return True

def reset_rate_limit(username):
    """Reset rate limit after successful login"""
    ip = request.remote_addr
    key = f"{username}:{ip}"
    if key in login_attempts:
        del login_attempts[key]

def login_required(f):
    """Decorator for routes that require login"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page', 'error')
            return redirect(url_for('login_page'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login')
def login_page():
    return render_template('login.html')

@app.route('/login', methods=['POST'])
def login_submit():
    username = request.form['username']
    password = request.form['password']
    recaptcha_response = request.form.get('g-recaptcha-response', '')
    
    # Log login attempt
    log_activity('login_attempt', details={'username': username})
    
    # Check rate limiting
    if not check_rate_limit(username):
        log_activity('rate_limit_exceeded', details={'username': username})
        return render_template('login.html', error='Too many login attempts. Please try again later.')
    
    # Verify reCAPTCHA - log but don't block if it fails
    recaptcha_verified = verify_recaptcha(recaptcha_response)
    if not recaptcha_verified:
        app.logger.warning(f"reCAPTCHA verification failed for user {username}")
        # We'll continue with the login process but log the failure
    
    # Find user in database
    user = User.query.filter_by(username=username).first()
    
    # Check if user exists and password is correct
    if user and user.is_active:
        # Check if account is locked
        if user.locked_until and user.locked_until > datetime.utcnow():
            log_activity('login_locked_account', user_id=user.id)
            return render_template('login.html', error='Account is temporarily locked. Please try again later.')
        
        # Verify password
        if bcrypt.checkpw(password.encode('utf-8'), user.password_hash.encode('utf-8')):
            # Reset login attempts on successful login
            user.login_attempts = 0
            user.last_login = datetime.now(UTC)
            db.session.commit()
            reset_rate_limit(username)
            
            # Set up session to persist until logout
            session.permanent = True
            session['user_id'] = user.id
            session['username'] = user.username
            session['login_time'] = datetime.now(UTC).isoformat()
            session['remember_me'] = True  # Flag to indicate persistent login
            
            # Log successful login
            log_activity('login_success', user_id=user.id)
            
            return redirect(url_for('dashboard'))
    
    # Failed login
    if user:
        # Increment login attempts
        user.login_attempts += 1
        
        # Lock account if too many attempts
        if user.login_attempts >= MAX_LOGIN_ATTEMPTS:
            user.locked_until = datetime.utcnow() + timedelta(seconds=LOCKOUT_TIME)
            log_activity('account_locked', user_id=user.id)
        
        db.session.commit()
    
    log_activity('login_failed', details={'username': username})
    return render_template('login.html', error='Invalid username or password')

@app.route('/register')
def register_page():
    return render_template('registration.html')

@app.route('/register', methods=['POST'])
def register_submit():
    fullname = request.form['fullname']
    email = request.form['email']
    username = request.form['username']
    password = request.form['password']
    confirm_password = request.form['confirm_password']
    recaptcha_response = request.form.get('g-recaptcha-response', '')
    
    # Log registration attempt
    log_activity('registration_attempt', details={'username': username, 'email': email})
    
    # Basic validation
    if password != confirm_password:
        return render_template('registration.html', error='Passwords do not match')
    
    # Verify reCAPTCHA - log but don't block if it fails
    recaptcha_verified = verify_recaptcha(recaptcha_response)
    if not recaptcha_verified:
        app.logger.warning(f"reCAPTCHA verification failed for registration: {username}, {email}")
        # We'll continue with the registration process but log the failure
    
    # Check if username or email already exists
    if User.query.filter_by(username=username).first():
        log_activity('registration_duplicate_username', details={'username': username, 'email': email})
        return render_template('registration.html', error='Username already exists')
    
    if User.query.filter_by(email=email).first():
        log_activity('registration_duplicate_email', details={'username': username, 'email': email})
        return render_template('registration.html', error='Email already exists')
    
    # Hash password with bcrypt
    password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    # Create new user
    new_user = User(
        fullname=fullname,
        email=email,
        username=username,
        password_hash=password_hash
    )
    
    # Save user to database
    db.session.add(new_user)
    db.session.commit()
    
    # Log successful registration
    log_activity('registration_success', user_id=new_user.id)
    
    return render_template('registration.html', success='Registration successful! You can now login.')

@app.route('/dashboard')
@login_required
def dashboard():
    user = db.session.get(User, session['user_id'])
    return render_template('dashboard.html', user=user)

@app.route('/keep-alive')
@login_required
def keep_alive():
    """Refresh the session timeout when user is active"""
    # Update session to refresh the timeout
    session.modified = True
    
    # Return a JSON response
    from flask import jsonify
    return jsonify({'status': 'success', 'message': 'Session refreshed'})

@app.route('/logout')
def logout():
    if 'user_id' in session:
        user_id = session['user_id']
        log_activity('logout', user_id=user_id)
    
    # Clear session
    session.clear()
    
    flash('You have been logged out', 'info')
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True, host='localhost', port=5000)
