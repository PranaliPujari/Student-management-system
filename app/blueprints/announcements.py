from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Announcement
from app.utils.security import log_activity

announcements_bp = Blueprint("announcements", __name__, url_prefix="/announcements")


@announcements_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST":
        if current_user.role not in ("admin", "faculty"):
            return redirect(url_for("announcements.index"))
        action = request.form.get("action", "create")
        if action == "toggle":
            ann_id = request.form.get("ann_id", type=int)
            ann = db.session.get(Announcement, ann_id)
            if ann:
                ann.is_active = not ann.is_active
                log_activity("TOGGLE_ANNOUNCEMENT", "Announcements", target_id=ann.id, details=f"Set active={ann.is_active}.")
                db.session.commit()
                flash("Announcement visibility updated.", "success")
            return redirect(url_for("announcements.index"))

        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        category = request.form.get("category", "General").strip()
        target_role = request.form.get("target_role", "all").strip()

        if not title or not content:
            flash("Title and message content are required.", "danger")
        else:
            ann = Announcement(
                title=title,
                content=content,
                category=category,
                target_role=target_role if target_role in ("all", "admin", "faculty", "student") else "all",
                created_by=current_user.id,
                is_active=True,
            )
            db.session.add(ann)
            db.session.flush()
            log_activity("CREATE_ANNOUNCEMENT", "Announcements", target_id=ann.id, details=f"Published announcement '{title}'.")
            db.session.commit()
            flash("Announcement published.", "success")
        return redirect(url_for("announcements.index"))

    query = Announcement.query
    if current_user.role != "admin":
        query = query.filter(
            Announcement.is_active.is_(True),
            Announcement.target_role.in_(["all", current_user.role]),
        )
    items = query.order_by(Announcement.created_at.desc()).all()
    return render_template("announcements/index.html", announcements=items)
