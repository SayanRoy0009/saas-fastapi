import os
import random
from datetime import datetime, timedelta
from faker import Faker
import mysql.connector
from dotenv import load_dotenv

from database import ensure_extended_tables

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_USER = os.getenv("DB_USER", "root")
DB_PASS = os.getenv("DB_PASS", "")
DB_NAME = os.getenv("DB_NAME", "saas_fastapi")

fake = Faker()


def _unique_username(existing_usernames: set) -> str:
    for _ in range(10):
        candidate = fake.user_name()[:40]
        if candidate not in existing_usernames:
            existing_usernames.add(candidate)
            return candidate
    fallback = f"user_{random.randint(10000, 999999)}"
    existing_usernames.add(fallback)
    return fallback


def _unique_email(existing_emails: set) -> str:
    for _ in range(10):
        candidate = fake.email()
        if candidate not in existing_emails:
            existing_emails.add(candidate)
            return candidate
    fallback = f"customer_{random.randint(10000, 999999)}@example.com"
    existing_emails.add(fallback)
    return fallback


def seed(num_users: int = 50):
    print(f"Connecting to database '{DB_NAME}' as '{DB_USER}'...")
    db = mysql.connector.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASS,
        database=DB_NAME,
    )
    cursor = db.cursor()

    # Ensure extended tables (invoices, activity_logs, app_settings) exist even on older DBs
    ensure_extended_tables(cursor)

    # Get plan IDs and prices
    cursor.execute("SELECT id, name, price FROM plans")
    plan_rows = cursor.fetchall()
    if not plan_rows:
        print("No plans found in database! Please run init_db.py first.")
        cursor.close()
        db.close()
        return

    plan_map = {name: (pid, float(price)) for pid, name, price in plan_rows}
    available_plan_names = list(plan_map.keys()) or ["Free", "Basic", "Pro", "Premium"]

    # Track existing usernames/emails/invoice numbers to prevent collisions on repeat runs
    cursor.execute("SELECT username, email FROM users")
    existing_rows = cursor.fetchall()
    existing_usernames = {row[0] for row in existing_rows}
    existing_emails = {row[1] for row in existing_rows}

    cursor.execute("SELECT COUNT(*) FROM invoices")
    invoice_seq = cursor.fetchone()[0] + 1

    print(f"Generating {num_users} mock customers, subscriptions, invoices, and activity logs...")
    created_invoices = 0
    created_logs = 0

    activity_samples = []

    for idx in range(num_users):
        username = _unique_username(existing_usernames)
        email = _unique_email(existing_emails)
        password = "dummy_hashed_password"
        created_at = fake.date_time_between(start_date="-6M", end_date="now")

        cursor.execute(
            "INSERT INTO users (username, email, password, created_at, role) VALUES (%s, %s, %s, %s, %s)",
            (username, email, password, created_at, "customer"),
        )
        user_id = cursor.lastrowid

        plan_name = random.choice(available_plan_names)
        plan_id, plan_price = plan_map.get(plan_name, (None, 0.0))
        if plan_name.lower() == "free":
            plan_id = None
            plan_price = 0.0

        start_date = created_at + timedelta(days=random.randint(1, 10))
        cursor.execute(
            "INSERT INTO subscriptions (user_id, plan_id, start_date) VALUES (%s, %s, %s)",
            (user_id, plan_id, start_date),
        )
        subscription_id = cursor.lastrowid

        # Generate 1-2 invoices per user so the Invoices & Customer Detail pages have rich data
        num_invoices = 1 if plan_id is None else random.choice([1, 2])
        for inv_offset in range(num_invoices):
            issued_at = start_date + timedelta(days=30 * inv_offset)
            if issued_at > datetime.now():
                issued_at = datetime.now() - timedelta(days=random.randint(0, 5))
            due_date = issued_at + timedelta(days=14)
            inv_number = f"INV-{issued_at.year}-{invoice_seq:05d}"
            invoice_seq += 1

            if plan_price == 0.0:
                inv_status = "paid"
            else:
                inv_status = random.choices(
                    ["paid", "pending", "overdue", "refunded"],
                    weights=[70, 15, 10, 5],
                    k=1,
                )[0]

            cursor.execute(
                """
                INSERT INTO invoices
                    (invoice_number, user_id, subscription_id, plan_name, amount, status, issued_at, due_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (inv_number, user_id, subscription_id, plan_name, plan_price, inv_status, issued_at, due_date),
            )
            created_invoices += 1

            if idx < 12:
                activity_samples.append((
                    username,
                    "USER_REGISTERED",
                    email,
                    f"Signed up on {plan_name} plan",
                    created_at,
                ))
                if inv_status == "paid" and plan_price > 0:
                    activity_samples.append((
                        "billing-bot",
                        "INVOICE_PAID",
                        inv_number,
                        f"Collected ${plan_price:.2f} for {plan_name} ({username})",
                        issued_at,
                    ))

    # Add realistic admin & system audit entries so /activity is immediately populated
    now = datetime.now()
    admin_events = [
        ("admin", "USER_LOGIN", "portal", "Signed in to admin portal", now - timedelta(hours=1)),
        ("admin", "SETTINGS_UPDATED", "app_settings", "Configured currency to USD and page size 10", now - timedelta(hours=5)),
        ("admin", "PLAN_UPDATED", "Pro", "Adjusted team quota to 50 members ($24.99/mo)", now - timedelta(days=1)),
        ("admin", "CSV_EXPORT", "customers.csv", "Exported customer directory report", now - timedelta(days=2)),
        ("admin", "PLAN_CREATED", "Premium", "Published enterprise tier ($49.99/mo)", now - timedelta(days=4)),
        ("system", "SEED_COMPLETED", DB_NAME, f"Seeded {num_users} customers and {created_invoices} invoices", now),
    ]
    activity_samples.extend(admin_events)

    cursor.executemany(
        """
        INSERT INTO activity_logs (actor, action, target, details, created_at)
        VALUES (%s, %s, %s, %s, %s)
        """,
        activity_samples,
    )
    created_logs = len(activity_samples)

    db.commit()
    cursor.close()
    db.close()
    print(
        f"Successfully added {num_users} customers, {num_users} subscriptions, "
        f"{created_invoices} invoices, and {created_logs} activity logs into '{DB_NAME}'!"
    )


if __name__ == "__main__":
    seed(50)
