"""Employee birthday greetings API tests."""
from datetime import date, timedelta
import sqlite3
import unittest
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_finance_crud as finance
from app import app, db, Employee, BirthdayWish


class BirthdayWishesApiTest(unittest.TestCase):
    setUp = finance.FinanceCrudTest.setUp
    tearDown = finance.FinanceCrudTest.tearDown

    def setUp(self):
        self.snapshot = sqlite3.connect(":memory:")
        with app.app_context():
            db.engine.raw_connection().driver_connection.backup(self.snapshot)
        finance.FinanceCrudTest.setUp(self)
        self.sender = self.employee.employee
        self.sender_user = self.employee
        self.sender_user.token = "finance-test-employee"
        self.recipient = Employee.query.filter(
            Employee.id != self.sender.id, Employee.deleted_at.is_(None), Employee.status == "active"
        ).first()
        self.assertIsNotNone(self.recipient)
        self.recipient.dob = date.today() + timedelta(days=5)
        self.recipient.dob = self.recipient.dob.replace(year=1990)
        db.session.commit()
        self.client = app.test_client()
        self.headers = {"Authorization": "Bearer finance-test-employee"}

    def tearDown(self):
        finance.FinanceCrudTest.tearDown(self)
        with app.app_context():
            db.session.remove()
            self.snapshot.backup(db.engine.raw_connection().driver_connection)
        self.snapshot.close()

    def test_page_data_only_returns_wishes_for_the_signed_in_employee(self):
        colleague = Employee.query.filter(Employee.id.notin_([self.sender.id, self.recipient.id]),
                                          Employee.deleted_at.is_(None)).first()
        wish = BirthdayWish(recipient_employee_id=self.sender.id, sender_employee_id=colleague.id,
                            sender_user_id=self.sender_user.id, message="Have a lovely birthday!")
        db.session.add(wish)
        db.session.commit()

        response = self.client.get("/api/v1/birthday-wishes", headers=self.headers)
        self.assertEqual(response.status_code, 200, response.json)
        data = response.json["data"]
        self.assertEqual(data["employee"]["employee_id"], self.sender.id)
        self.assertEqual(data["received"][0]["message"], "Have a lovely birthday!")
        self.assertIn(self.recipient.id, {person["employee_id"] for person in data["upcoming"]})
        self.assertNotIn("dob", data["upcoming"][0])

    def test_employee_can_send_valid_wish_and_invalid_or_self_wishes_are_rejected(self):
        response = self.client.post("/api/v1/birthday-wishes", json={
            "recipient_employee_id": self.recipient.id, "message": "Wishing you a wonderful day!"
        }, headers=self.headers)
        self.assertEqual(response.status_code, 201, response.json)
        saved = db.session.get(BirthdayWish, response.json["data"]["id"])
        self.assertEqual(saved.sender_employee_id, self.sender.id)
        self.assertEqual(saved.recipient_employee_id, self.recipient.id)

        self.assertEqual(self.client.post("/api/v1/birthday-wishes", json={
            "recipient_employee_id": self.sender.id, "message": "Happy birthday!"
        }, headers=self.headers).status_code, 400)
        self.assertEqual(self.client.post("/api/v1/birthday-wishes", json={
            "recipient_employee_id": self.recipient.id, "message": "x"
        }, headers=self.headers).status_code, 400)

    def test_wish_cannot_be_sent_more_than_30_days_early(self):
        self.recipient.dob = date.today() + timedelta(days=60)
        self.recipient.dob = self.recipient.dob.replace(year=1990)
        db.session.commit()
        response = self.client.post("/api/v1/birthday-wishes", json={
            "recipient_employee_id": self.recipient.id, "message": "Happy birthday!"
        }, headers=self.headers)
        self.assertEqual(response.status_code, 409, response.json)


if __name__ == "__main__":
    unittest.main()
