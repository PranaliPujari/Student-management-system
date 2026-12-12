import unittest
from datetime import date

from config import TestingConfig
from app import create_app
from app.extensions import db
from app.models import (
    ActivityLog,
    Announcement,
    Attendance,
    Course,
    Department,
    Enrollment,
    Examination,
    Faculty,
    Fee,
    Payment,
    Result,
    Student,
    Subject,
    Timetable,
    User,
)
from app.utils.helpers import compute_student_attendance_stats, compute_student_fee_summary


class SISTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestingConfig)
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        self._populate_fixtures()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def _populate_fixtures(self):
        self.admin = User(username="admin", email="admin@test.edu", role="admin", is_active=True)
        self.admin.set_password("Admin@123")
        db.session.add(self.admin)

        self.dept = Department(code="CS", name="Computer Science", head_of_department="Dr. Vance")
        db.session.add(self.dept)
        db.session.flush()

        self.course = Course(code="BSCS", name="B.Sc. CS", department_id=self.dept.id, duration_semesters=6)
        db.session.add(self.course)
        db.session.flush()

        self.fac_user = User(username="faculty1", email="fac1@test.edu", role="faculty", is_active=True)
        self.fac_user.set_password("Faculty@123")
        db.session.add(self.fac_user)
        db.session.flush()

        self.faculty = Faculty(
            user_id=self.fac_user.id,
            employee_id="FAC-2026-001",
            first_name="Elena",
            last_name="Vance",
            email="fac1@test.edu",
            department_id=self.dept.id,
        )
        db.session.add(self.faculty)
        db.session.flush()

        self.subject = Subject(
            code="CS101",
            name="Intro to Programming",
            course_id=self.course.id,
            semester=1,
            credits=4,
            faculty_id=self.faculty.id,
            max_marks=100,
            pass_marks=40,
        )
        db.session.add(self.subject)
        db.session.flush()

        self.stu_user = User(username="student1", email="stu1@test.edu", role="student", is_active=True)
        self.stu_user.set_password("Student@123")
        db.session.add(self.stu_user)
        db.session.flush()

        self.student = Student(
            user_id=self.stu_user.id,
            registration_id="SIS-2026-0001",
            first_name="Aarav",
            last_name="Sharma",
            email="stu1@test.edu",
            department_id=self.dept.id,
            course_id=self.course.id,
            current_semester=1,
            status="active",
        )
        db.session.add(self.student)
        db.session.flush()

        db.session.add(Enrollment(
            student_id=self.student.id,
            course_id=self.course.id,
            subject_id=self.subject.id,
            semester=1,
        ))
        db.session.commit()

    def login(self, username, password):
        return self.client.post(
            "/login",
            data={"username": username, "password": password},
            follow_redirects=True,
        )

    def logout(self):
        return self.client.post("/logout", follow_redirects=True)

    def test_authentication_and_rbac(self):
        # Invalid login
        resp = self.login("admin", "wrong-password")
        self.assertIn(b"Invalid username/email or password", resp.data)

        # Student login & RBAC checks
        resp = self.login("student1", "Student@123")
        self.assertIn(b"Student Dashboard", resp.data)
        self.assertEqual(self.client.get("/students/").status_code, 403)
        self.assertEqual(self.client.get("/academics/departments").status_code, 403)
        self.assertEqual(self.client.get("/reports/logs").status_code, 403)
        self.logout()

        # Faculty login & RBAC checks
        resp = self.login("faculty1", "Faculty@123")
        self.assertIn(b"Faculty Dashboard", resp.data)
        self.assertEqual(self.client.get("/students/create").status_code, 403)
        self.assertEqual(self.client.get("/fees/structures").status_code, 403)
        self.logout()

        # Admin login
        resp = self.login("admin", "Admin@123")
        self.assertIn(b"Administrator Dashboard", resp.data)

    def test_student_registration_unique_id_and_auto_enrollment(self):
        self.login("admin", "Admin@123")
        resp = self.client.post(
            "/students/create",
            data={
                "first_name": "Sophia",
                "last_name": "Chen",
                "email": "sophia@test.edu",
                "department_id": self.dept.id,
                "course_id": self.course.id,
                "current_semester": 1,
                "academic_year": "2026-2027",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        new_student = Student.query.filter_by(email="sophia@test.edu").first()
        self.assertIsNotNone(new_student)
        self.assertEqual(new_student.registration_id, "SIS-2026-0002")
        # Auto-enrolled in CS101
        enr = Enrollment.query.filter_by(student_id=new_student.id, subject_id=self.subject.id).first()
        self.assertIsNotNone(enr)

    def test_attendance_marking_and_percentage_calculation(self):
        self.login("faculty1", "Faculty@123")
        for idx, st_val in enumerate(["Present", "Present", "Absent", "Present"]):
            d = f"2026-10-0{idx + 1}"
            resp = self.client.post(
                "/attendance/mark",
                data={
                    "subject_id": self.subject.id,
                    "date": d,
                    f"status_{self.student.id}": st_val,
                    f"remarks_{self.student.id}": "test",
                },
                follow_redirects=True,
            )
            self.assertEqual(resp.status_code, 200)

        stats = compute_student_attendance_stats(self.student.id, self.subject.id)
        self.assertEqual(stats["total"], 4)
        self.assertEqual(stats["present"], 3)
        self.assertEqual(stats["absent"], 1)
        self.assertEqual(stats["percentage"], 75.0)

    def test_exam_marks_grading_and_publish_visibility(self):
        self.login("faculty1", "Faculty@123")
        resp = self.client.post(
            "/exams/create",
            data={
                "title": "Midterm CS101",
                "exam_type": "Midterm",
                "subject_id": self.subject.id,
                "exam_date": "2026-11-01",
                "max_marks": 100,
                "pass_marks": 40,
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        exam = Examination.query.filter_by(title="Midterm CS101").first()
        self.assertIsNotNone(exam)
        self.assertFalse(exam.is_published)

        # Enter marks
        self.client.post(
            f"/exams/{exam.id}/marks",
            data={f"marks_{self.student.id}": "85"},
            follow_redirects=True,
        )
        res = Result.query.filter_by(examination_id=exam.id, student_id=self.student.id).first()
        self.assertEqual(res.grade, "A")
        self.assertEqual(res.status, "Pass")
        self.logout()

        # Student should NOT see unpublished results
        self.login("student1", "Student@123")
        resp = self.client.get("/exams/results")
        self.assertNotIn(b"Midterm CS101", resp.data)
        self.logout()

        # Faculty publishes results
        self.login("faculty1", "Faculty@123")
        self.client.post(f"/exams/{exam.id}/toggle-publish", follow_redirects=True)
        self.logout()

        # Student now sees published results
        self.login("student1", "Student@123")
        resp = self.client.get("/exams/results")
        self.assertIn(b"Midterm CS101", resp.data)
        self.assertIn(b"85.0", resp.data)

    def test_fee_structure_payment_receipt_and_reports(self):
        self.login("admin", "Admin@123")
        self.client.post(
            "/fees/structures",
            data={
                "course_id": self.course.id,
                "semester": 1,
                "title": "Sem 1 Tuition",
                "amount": "2000",
                "academic_year": "2026-2027",
            },
            follow_redirects=True,
        )
        fee = Fee.query.filter_by(title="Sem 1 Tuition").first()
        self.assertIsNotNone(fee)

        resp = self.client.post(
            "/fees/payments",
            data={
                "student_id": self.student.id,
                "fee_id": fee.id,
                "amount_paid": "1200",
                "payment_method": "Bank Transfer",
                "payment_date": date.today().isoformat(),
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"RCP-", resp.data)

        summary = compute_student_fee_summary(self.student)
        self.assertEqual(summary["total_due"], 2000.0)
        self.assertEqual(summary["total_paid"], 1200.0)
        self.assertEqual(summary["total_pending"], 800.0)

        # Reports & CSV Export & Backup & Activity Logs
        self.assertEqual(self.client.get("/reports/").status_code, 200)
        csv_resp = self.client.get("/reports/export/students")
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn(b"SIS-2026-0001", csv_resp.data)

        backup_resp = self.client.get("/reports/backup")
        self.assertEqual(backup_resp.status_code, 200)
        self.assertIn(b"SIS-2026-0001", backup_resp.data)

        self.assertGreater(ActivityLog.query.count(), 0)

    def test_timetable_announcements_password_reset_and_all_pages(self):
        # Password reset flow
        self.client.post("/forgot-password", data={"email": "stu1@test.edu"})
        db.session.refresh(self.stu_user)
        self.assertIsNotNone(self.stu_user.reset_token)
        resp = self.client.post(
            f"/reset-password/{self.stu_user.reset_token}",
            data={"password": "NewPassword@123", "confirm_password": "NewPassword@123"},
            follow_redirects=True,
        )
        self.assertIn(b"Your password has been reset", resp.data)
        self.assertTrue(self.stu_user.check_password("NewPassword@123"))

        # Admin routes & mutations
        self.login("admin", "Admin@123")
        self.client.post(
            "/timetable/",
            data={
                "action": "create",
                "subject_id": self.subject.id,
                "day_of_week": "Monday",
                "start_time": "09:00",
                "end_time": "10:30",
                "classroom": "Room 101",
            },
            follow_redirects=True,
        )
        self.assertEqual(Timetable.query.count(), 1)

        self.client.post(
            "/announcements/",
            data={
                "action": "create",
                "title": "Welcome Notice",
                "content": "Semester starts Monday.",
                "category": "General",
                "target_role": "all",
            },
            follow_redirects=True,
        )
        self.assertEqual(Announcement.query.count(), 1)

        admin_pages = [
            "/dashboard/",
            "/students/",
            "/students/create",
            f"/students/{self.student.id}",
            f"/students/{self.student.id}/edit",
            "/faculty/",
            "/faculty/create",
            f"/faculty/{self.faculty.id}",
            f"/faculty/{self.faculty.id}/edit",
            "/academics/departments",
            "/academics/courses",
            "/academics/subjects",
            "/academics/enrollments",
            "/attendance/mark",
            "/attendance/view",
            "/exams/",
            "/exams/create",
            "/exams/results",
            "/fees/structures",
            "/fees/payments",
            "/timetable/",
            "/announcements/",
            "/reports/",
            "/reports/logs",
            "/users",
            "/change-password",
        ]
        for path in admin_pages:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, f"Admin page failed: {path}")
        self.logout()

        # Faculty routes
        self.login("faculty1", "Faculty@123")
        for path in ["/dashboard/", "/students/", "/faculty/", "/attendance/mark", "/attendance/view", "/exams/", "/exams/results", "/timetable/", "/announcements/", "/reports/"]:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, f"Faculty page failed: {path}")
        self.logout()

        # Student routes
        self.login("student1", "NewPassword@123")
        for path in ["/dashboard/", f"/students/{self.student.id}", "/attendance/view", "/exams/", "/exams/results", "/fees/payments", "/timetable/", "/announcements/"]:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, f"Student page failed: {path}")

    def test_seed_database_populates_all_roles_and_dashboards(self):
        from app.seed import seed_database
        db.drop_all()
        db.create_all()
        seed_database()
        self.assertGreaterEqual(Student.query.count(), 5)
        self.assertGreaterEqual(Faculty.query.count(), 3)
        self.assertGreaterEqual(Timetable.query.count(), 8)

        # Verify all 3 seeded demo accounts can log in and load their dashboards
        for uname, pw, expected in [
            ("admin", "Admin@123", b"Administrator Dashboard"),
            ("elena.vance", "Faculty@123", b"Faculty Dashboard"),
            ("aarav.sharma", "Student@123", b"Student Dashboard"),
        ]:
            resp = self.login(uname, pw)
            self.assertEqual(resp.status_code, 200)
            self.assertIn(expected, resp.data)
            self.logout()

    def test_csrf_protection_enforced_when_enabled(self):
        import re
        self.app.config["CSRF_ENABLED"] = True
        r1 = self.client.get("/login")
        match = re.search(r'name="csrf_token" value="([^"]+)"', r1.data.decode("utf-8"))
        self.assertIsNotNone(match)

        # Missing CSRF token on POST is rejected with 403
        blocked = self.client.post("/login", data={"username": "admin", "password": "Admin@123"})
        self.assertEqual(blocked.status_code, 403)

        # Valid CSRF token succeeds
        ok = self.client.post(
            "/login",
            data={"username": "admin", "password": "Admin@123", "csrf_token": match.group(1)},
            follow_redirects=True,
        )
        self.assertEqual(ok.status_code, 200)
        self.assertIn(b"Administrator Dashboard", ok.data)


if __name__ == "__main__":
    unittest.main()
