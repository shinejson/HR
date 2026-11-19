"""Self-registration API tests (in-memory database).

Run with:  python -m unittest tests.test_self_register -v
"""
import unittest
from datetime import datetime
from unittest.mock import patch, MagicMock

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash

original_init = SQLAlchemy.init_app


def memory_init(self, application):
    application.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    return original_init(self, application)


with patch.object(SQLAlchemy, "init_app", memory_init):
    from app import app, db, User, Employee, Role, Department, Designation


class SelfRegisterTest(unittest.TestCase):
    def setUp(self):
        self.mail_patcher1 = patch("modules.messaging.send_email", return_value={"ok": True, "status": "sent", "error": None})
        self.mail_patcher2 = patch("app.messaging.send_email", return_value={"ok": True, "status": "sent", "error": None})
        self.mail_patcher1.start()
        self.mail_patcher2.start()

        self.ctx = app.app_context()
        self.ctx.push()
        self.client = app.test_client()

        dept = Department.query.filter_by(name="Front Desk").first()
        if not dept:
            dept = Department(name="Front Desk", code="FD", status="active")
            db.session.add(dept)
            db.session.commit()
        self.dept = dept

        desig = Designation.query.filter_by(title="Receptionist").first()
        if not desig:
            desig = Designation(title="Receptionist", department_id=dept.id)
            db.session.add(desig)
            db.session.commit()
        self.desig = desig

    def tearDown(self):
        self.mail_patcher2.stop()
        self.mail_patcher1.stop()
        db.session.remove()
        self.ctx.pop()

    def post_register(self, payload):
        return self.client.post("/api/v1/auth/register", json=payload)

    def test_registration_options_endpoint_returns_departments_and_designations(self):
        res = self.client.get("/api/v1/auth/registration-options")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertIn("departments", data)
        self.assertIn("designations", data)
        dept_names = [d["name"] for d in data["departments"]]
        self.assertIn("Front Desk", dept_names)

    def test_register_creates_employee_with_department_and_optional_designation(self):
        role = Role.query.filter_by(slug="employee").first()
        self.assertIsNotNone(role, "employee role must be seeded")

        res = self.post_register({
            "first_name": "Kwame",
            "last_name": "Osei",
            "email": "kwame.osei.selfreg@example.com",
            "department_id": self.dept.id,
            "designation_id": self.desig.id,
        })
        self.assertEqual(res.status_code, 200, res.get_data(as_text=True))
        data = res.get_json()["data"]
        self.assertTrue(data.get("registered"), "account should be registered")
        self.assertEqual(data.get("email"), "kwame.osei.selfreg@example.com")
        self.assertEqual(data.get("department"), "Front Desk")
        self.assertEqual(data.get("designation"), "Receptionist")
        self.assertTrue("temporary password" in data.get("message", "").lower())

        user = User.query.filter_by(email="kwame.osei.selfreg@example.com").first()
        self.assertIsNotNone(user)
        self.assertEqual(user.role_id, role.id)
        self.assertEqual(user.employee_id, user.employee.id)
        self.assertEqual(user.employee.first_name, "Kwame")
        self.assertEqual(user.employee.last_name, "Osei")
        self.assertEqual(user.employee.department_id, self.dept.id)
        self.assertEqual(user.employee.designation_id, self.desig.id)
        self.assertTrue(user.employee.employee_no, "employee number should be auto-generated")
        self.assertEqual(user.employee.status, "active")
        self.assertTrue(user.must_change_password, "must_change_password must be true for generated password")
        self.assertTrue(user.password_hash and len(user.password_hash) > 20)

    def test_register_allows_optional_designation_to_be_omitted(self):
        res = self.post_register({
            "first_name": "Kofi",
            "last_name": "Mensah",
            "email": "kofi.mensah.nodesig@example.com",
            "department_id": self.dept.id,
        })
        self.assertEqual(res.status_code, 200)
        emp = Employee.query.filter_by(email="kofi.mensah.nodesig@example.com").first()
        self.assertIsNotNone(emp)
        self.assertEqual(emp.department_id, self.dept.id)
        self.assertIsNone(emp.designation_id)

    def test_register_allows_empty_string_designation_id(self):
        res = self.post_register({
            "first_name": "Ama",
            "last_name": "Serwaa",
            "email": "ama.serwaa.emptydesig@example.com",
            "department_id": self.dept.id,
            "designation_id": "",
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertIsNone(data.get("designation"))
        emp = Employee.query.filter_by(email="ama.serwaa.emptydesig@example.com").first()
        self.assertIsNotNone(emp)
        self.assertEqual(emp.department_id, self.dept.id)
        self.assertIsNone(emp.designation_id)

    def test_register_rejects_missing_department(self):
        res = self.post_register({
            "first_name": "Kwame",
            "last_name": "Osei",
            "email": "valid.nodep@example.com",
        })
        self.assertEqual(res.status_code, 422)
        msg = (res.get_json().get("message") or res.get_json().get("error") or "").lower()
        self.assertIn("department", msg)

    def test_register_rejects_incomplete_required_fields(self):
        res = self.post_register({"first_name": "Kwame"})
        self.assertEqual(res.status_code, 422)

        res = self.post_register({
            "first_name": "Kwame", "last_name": "Osei",
            "email": "invalid-email-address",
            "department_id": self.dept.id,
        })
        self.assertEqual(res.status_code, 422)

    def test_register_rejects_duplicate_email(self):
        self.post_register({
            "first_name": "Kwame", "last_name": "Osei",
            "email": "dup.selfreg@example.com",
            "department_id": self.dept.id,
        })
        res = self.post_register({
            "first_name": "Kwame", "last_name": "Osei",
            "email": "dup.selfreg@example.com",
            "department_id": self.dept.id,
        })
        self.assertEqual(res.status_code, 409)

    def test_register_succeeds_after_employee_deleted(self):
        email = "rehire.deleted@example.com"
        # 1. Register employee
        res1 = self.post_register({
            "first_name": "Ama", "last_name": "Kofi",
            "email": email,
            "department_id": self.dept.id,
        })
        self.assertEqual(res1.status_code, 200)

        # 2. Soft-delete employee and linked user (as done by DELETE /employees/<id>)
        emp = Employee.query.filter_by(email=email).first()
        self.assertIsNotNone(emp)
        emp.deleted_at = datetime.utcnow()
        emp.status = "inactive"
        user = User.query.filter_by(employee_id=emp.id).first()
        if user:
            user.deleted_at = datetime.utcnow()
            user.status = "inactive"
        db.session.commit()

        # 3. Employee registers again with the same email
        res2 = self.post_register({
            "first_name": "Ama", "last_name": "Kofi",
            "email": email,
            "department_id": self.dept.id,
            "phone": "0240001111",
        })
        self.assertEqual(res2.status_code, 200)
        data = res2.get_json()["data"]
        self.assertTrue(data.get("registered"))

        # 4. Verify employee and user are active and deleted_at is cleared
        emp_restored = Employee.query.filter_by(email=email).first()
        self.assertIsNotNone(emp_restored)
        self.assertIsNone(emp_restored.deleted_at)
        self.assertEqual(emp_restored.status, "active")

        user_restored = User.query.filter_by(email=email).first()
        self.assertIsNotNone(user_restored)
        self.assertIsNone(user_restored.deleted_at)
        self.assertEqual(user_restored.status, "active")


if __name__ == "__main__":
    unittest.main()
