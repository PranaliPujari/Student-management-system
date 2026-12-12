import os
from flask import Flask, render_template

from config import Config
from app.extensions import db, login_manager
from app.seed import seed_database
from app.utils.security import generate_csrf_token, validate_csrf


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["PHOTO_UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["DOCUMENT_UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)

    # Register CSRF helper & hook
    app.jinja_env.globals["csrf_token"] = generate_csrf_token

    @app.before_request
    def _csrf_protect():
        validate_csrf()

    # Register blueprints
    from app.blueprints.auth import auth_bp
    from app.blueprints.dashboard import dashboard_bp
    from app.blueprints.students import students_bp
    from app.blueprints.faculty import faculty_bp
    from app.blueprints.academics import academics_bp
    from app.blueprints.attendance import attendance_bp
    from app.blueprints.exams import exams_bp
    from app.blueprints.fees import fees_bp
    from app.blueprints.timetable import timetable_bp
    from app.blueprints.announcements import announcements_bp
    from app.blueprints.reports import reports_bp

    for bp in (
        auth_bp,
        dashboard_bp,
        students_bp,
        faculty_bp,
        academics_bp,
        attendance_bp,
        exams_bp,
        fees_bp,
        timetable_bp,
        announcements_bp,
        reports_bp,
    ):
        app.register_blueprint(bp)

    # Error handlers
    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html", error=error), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html", error=error), 404

    @app.errorhandler(500)
    def server_error(error):
        return render_template("errors/500.html", error=error), 500

    with app.app_context():
        db.create_all()
        if not app.config.get("TESTING"):
            seed_database()

    return app
