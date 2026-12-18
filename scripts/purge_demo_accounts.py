#!/usr/bin/env python3
"""
LabLine Database Cleanup & 3-Module Account Provisioning Script
Wipes all existing user credentials and activity logs, then provisions the
exact three authorized module accounts:
1. Patient / User:  arya16@gmail.com / 12345678
2. Technician:      yashasrao67@gmail.com / 12345678
3. Administrator:   nithinshetty1166@gmail.com / 12345678
"""

import os
import sys

# Add backend directory to sys.path
backend_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import SessionLocal, engine, Base
import models
from auth import hash_password
from config import settings


def run_purge():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        print("[1/4] Detaching historical bookings and wiping all existing user credentials...")
        db.query(models.Booking).update({models.Booking.user_id: None}, synchronize_session=False)
        act_deleted = db.query(models.UserActivity).delete(synchronize_session=False)
        users_deleted = db.query(models.User).delete(synchronize_session=False)
        db.commit()
        print(f"      Wiped {users_deleted} user account(s) and {act_deleted} activity log(s).")

        print("[2/4] Updating legacy phlebotomist entries...")
        phlebs = db.query(models.Phlebotomist).filter(models.Phlebotomist.name == "Varshith Gowda").all()
        for p in phlebs:
            p.name = "Vijay Nair"
        db.commit()
        print(f"      Updated {len(phlebs)} phlebotomist record(s).")

        print("[3/4] Provisioning the three module accounts...")
        patient_email = settings.PATIENT_EMAIL.strip().lower()
        tech_email = settings.TECH_EMAIL.strip().lower()
        admin_email = settings.ADMIN_EMAIL.strip().lower()

        accounts = [
            models.User(
                name="Arya",
                email=patient_email,
                hashed_password=hash_password(settings.PATIENT_PASSWORD),
                role=models.UserRole.patient,
                phone="+91 98450 77889",
            ),
            models.User(
                name="Lead Technologist (Yashas Rao)",
                email=tech_email,
                hashed_password=hash_password(settings.TECH_PASSWORD),
                role=models.UserRole.technician,
                phone="+91 98450 44556",
                station="Station 1 - Central Diagnostics & Hematology",
            ),
            models.User(
                name="System Administrator",
                email=admin_email,
                hashed_password=hash_password(settings.ADMIN_PASSWORD),
                role=models.UserRole.admin,
                phone="+91 98450 11223",
                station="Central Diagnostic Laboratory",
            ),
        ]
        db.add_all(accounts)
        db.commit()

        print("[4/4] Verifying final user directory...")
        all_users = db.query(models.User).order_by(models.User.id.asc()).all()
        for u in all_users:
            print(f"      - [{u.role.value}] {u.email} (name: {u.name})")

        print("\nSUCCESS: Database wiped and 3 module accounts provisioned.")

    except Exception as e:
        db.rollback()
        print(f"\nERROR: Failed to reset accounts: {e}")
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    run_purge()
