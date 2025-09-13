# Secure Authentication System

## Overview
This project implements a secure user authentication system with Google reCAPTCHA v3 integration. It includes user registration, login, session management, rate limiting, and security audit logging.

## Security Features

1. **Secure Password Storage**
   - Passwords are hashed using bcrypt, a strong cryptographic hashing algorithm
   - Salt is automatically generated and incorporated into the hash

2. **Bot Prevention**
   - Google reCAPTCHA v3 integration for both login and registration
   - Score-based verification to detect suspicious activities

3. **Brute Force Protection**
   - Rate limiting for login attempts based on username and IP address
   - Account lockout after multiple failed attempts
   - Configurable lockout duration

4. **Session Management**
   - Secure session handling with Flask
   - Session timeout after 1 hour of inactivity
   - Proper session invalidation on logout

5. **Security Audit Logging**
   - Comprehensive logging of all security-related events
   - Logs include timestamps, IP addresses, user agents, and action details
   - Stored in database for persistence and analysis

6. **SQL Injection Prevention**
   - Using SQLAlchemy ORM for database operations
   - Parameterized queries prevent SQL injection attacks

## Database Schema

### User Table
- id: Primary key
- fullname: User's full name
- email: User's email address (unique)
- username: User's username (unique)
- password_hash: Bcrypt hashed password
- created_at: Account creation timestamp
- last_login: Last successful login timestamp
- login_attempts: Counter for failed login attempts
- locked_until: Timestamp until account is locked
- is_active: Account status flag

### AuditLog Table
- id: Primary key
- user_id: Foreign key to User table
- action: Type of action performed
- ip_address: IP address of the request
- user_agent: Browser/client information
- timestamp: When the action occurred
- details: JSON-encoded additional information

## Setup and Installation

1. Install required packages:
   ```
   pip install flask flask-sqlalchemy bcrypt
   ```

2. Set up Google reCAPTCHA v3:
   - Register at https://www.google.com/recaptcha/
   - Add your domain (including localhost for development)
   - Update the site key in login.html and registration.html
   - Update the secret key in app.py

3. Run the application:
   ```
   python app.py
   ```

## Usage

- Home page: http://localhost:5000/
- Registration: http://localhost:5000/register
- Login: http://localhost:5000/login
- Dashboard (authenticated): http://localhost:5000/dashboard
- Logout: http://localhost:5000/logout

## Security Best Practices

- Keep your reCAPTCHA keys secret
- Use HTTPS in production
- Regularly update dependencies
- Monitor audit logs for suspicious activities
- Consider implementing additional security measures like 2FA for production use