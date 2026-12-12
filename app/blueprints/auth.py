import secrets
from datetime import datetime, timedelta
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db
from app.models import User
from app.utils.decorators import role_required
from app.utils.security import log_activity

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.home"))
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.home"))

    if request.method == "POST":
        identifier = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        if not identifier or not password:
            flash("Please enter both username/email and password.", "danger")
            return render_template("auth/login.html")

        user = User.query.filter(
            (User.username == identifier) | (User.email == identifier)
        ).first()

        if not user or not user.check_password(password):
            flash("Invalid username/email or password.", "danger")
            return render_template("auth/login.html")

        if not user.is_active:
            flash("Your account is deactivated. Please contact the administrator.", "warning")
            return render_template("auth/login.html")

        login_user(user, remember=remember)
        user.last_login = datetime.utcnow()
        log_activity("LOGIN", "Auth", target_id=user.id, details=f"User {user.username} ({user.role}) logged in.", user_id=user.id)
        db.session.commit()

        next_page = request.args.get("next")
        if next_page and next_page.startswith("/"):
            return redirect(next_page)
        return redirect(url_for("dashboard.home"))

    return render_template("auth/login.html")


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    log_activity("LOGOUT", "Auth", target_id=current_user.id, details=f"User {current_user.username} logged out.")
    db.session.commit()
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    reset_link = None
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = User.query.filter_by(email=email).first()
        if user:
            token = secrets.token_urlsafe(32)
            user.reset_token = token
            user.reset_token_expires = datetime.utcnow() + timedelta(hours=1)
            log_activity("PASSWORD_RESET_REQUEST", "Auth", target_id=user.id, details=f"Reset token issued for {user.email}.", user_id=user.id)
            db.session.commit()
            reset_link = url_for("auth.reset_password", token=token, _external=True)
        flash("If an account with that email exists, a password reset link has been generated.", "info")
    return render_template("auth/forgot_password.html", reset_link=reset_link)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    user = User.query.filter_by(reset_token=token).first()
    if not user or not user.reset_token_expires or user.reset_token_expires < datetime.utcnow():
        flash("Password reset link is invalid or has expired.", "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        new_password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        if len(new_password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("auth/reset_password.html", token=token)
        if new_password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("auth/reset_password.html", token=token)

        user.set_password(new_password)
        user.reset_token = None
        user.reset_token_expires = None
        log_activity("PASSWORD_RESET_COMPLETE", "Auth", target_id=user.id, details=f"Password reset for {user.username}.", user_id=user.id)
        db.session.commit()
        flash("Your password has been reset. You may now log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", token=token)


@auth_bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current_pw = request.form.get("current_password", "")
        new_pw = request.form.get("new_password", "")
        confirm_pw = request.form.get("confirm_password", "")

        if not current_user.check_password(current_pw):
            flash("Current password is incorrect.", "danger")
            return render_template("auth/change_password.html")
        if len(new_pw) < 6:
            flash("New password must be at least 6 characters long.", "danger")
            return render_template("auth/change_password.html")
        if new_pw != confirm_pw:
            flash("New passwords do not match.", "danger")
            return render_template("auth/change_password.html")

        current_user.set_password(new_pw)
        log_activity("CHANGE_PASSWORD", "Auth", target_id=current_user.id, details="User changed own password.")
        db.session.commit()
        flash("Password updated successfully.", "success")
        return redirect(url_for("dashboard.home"))

    return render_template("auth/change_password.html")


@auth_bp.route("/users", methods=["GET", "POST"])
@role_required("admin")
def manage_users():
    if request.method == "POST":
        action = request.form.get("action")
        user_id = request.form.get("user_id", type=int)

        if action == "create_admin":
            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            if not username or not email or len(password) < 6:
                flash("Username, valid email, and password (6+ chars) are required.", "danger")
            elif User.query.filter((User.username == username) | (User.email == email)).first():
                flash("Username or email already exists.", "danger")
            else:
                admin_user = User(username=username, email=email, role="admin", is_active=True)
                admin_user.set_password(password)
                db.session.add(admin_user)
                db.session.flush()
                log_activity("CREATE_ADMIN", "Users", target_id=admin_user.id, details=f"Created admin user {username}.")
                db.session.commit()
                flash(f"Admin user {username} created.", "success")
            return redirect(url_for("auth.manage_users"))

        target = db.session.get(User, user_id)
        if not target:
            flash("User not found.", "danger")
            return redirect(url_for("auth.manage_users"))

        if action == "toggle_status":
            if target.id == current_user.id:
                flash("You cannot deactivate your own active admin account.", "warning")
            else:
                target.is_active = not target.is_active
                state = "activated" if target.is_active else "deactivated"
                log_activity("TOGGLE_USER_STATUS", "Users", target_id=target.id, details=f"User {target.username} {state}.")
                db.session.commit()
                flash(f"Account {target.username} has been {state}.", "success")
        elif action == "reset_password":
            new_pw = request.form.get("new_password", "").strip()
            if len(new_pw) < 6:
                flash("Reset password must be at least 6 characters.", "danger")
            else:
                target.set_password(new_pw)
                log_activity("ADMIN_RESET_PASSWORD", "Users", target_id=target.id, details=f"Admin reset password for {target.username}.")
                db.session.commit()
                flash(f"Password updated for {target.username}.", "success")

        return redirect(url_for("auth.manage_users"))

    role_filter = request.args.get("role", "").strip()
    query = User.query
    if role_filter in ("admin", "faculty", "student"):
        query = query.filter_by(role=role_filter)
    users = query.order_by(User.created_at.desc()).all()
    return render_template("auth/users.html", users=users, role_filter=role_filter)
