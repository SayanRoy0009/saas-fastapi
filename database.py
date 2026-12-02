from typing import Optional
import mysql.connector
from config import DB_HOST, DB_USER, DB_PASS, DB_NAME, DEFAULT_SETTINGS


def get_db():
    """Create and return a MySQL connection using configured environment settings."""
    return mysql.connector.connect(
        host=DB_HOST,
        user=DB_USER,
        passwd=DB_PASS,
        db=DB_NAME,
    )


def serialize_row(row: Optional[dict]) -> Optional[dict]:
    """Convert Decimal and datetime values in a dictionary row to JSON-safe types."""
    if not row:
        return row
    result = {}
    for key, val in row.items():
        if hasattr(val, "isoformat"):
            result[key] = val.isoformat()
        elif hasattr(val, "__float__"):
            result[key] = float(val)
        else:
            result[key] = val
    return result


def serialize_rows(rows: list) -> list:
    """Serialize a list of dictionary rows for JSON responses."""
    return [serialize_row(r) for r in rows]


def ensure_extended_tables(cursor) -> None:
    """Create feature tables (invoices, activity_logs, app_settings) if missing."""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS invoices (
            id INT AUTO_INCREMENT PRIMARY KEY,
            invoice_number VARCHAR(32) NOT NULL UNIQUE,
            user_id INT NOT NULL,
            subscription_id INT NULL,
            plan_name VARCHAR(100) NOT NULL,
            amount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
            status ENUM('paid', 'pending', 'overdue', 'refunded') DEFAULT 'paid',
            issued_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            due_date DATETIME NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (subscription_id) REFERENCES subscriptions(id) ON DELETE SET NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS activity_logs (
            id INT AUTO_INCREMENT PRIMARY KEY,
            actor VARCHAR(50) NOT NULL,
            action VARCHAR(100) NOT NULL,
            target VARCHAR(120) NULL,
            details TEXT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS app_settings (
            setting_key VARCHAR(100) PRIMARY KEY,
            setting_value VARCHAR(255) NOT NULL,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
    """)

    for key, val in DEFAULT_SETTINGS.items():
        cursor.execute(
            "INSERT IGNORE INTO app_settings (setting_key, setting_value) VALUES (%s, %s)",
            (key, val),
        )


def log_activity(
    cursor,
    actor: str,
    action: str,
    target: Optional[str] = None,
    details: Optional[str] = None,
) -> None:
    """Safely record an audit log entry without interrupting primary workflows."""
    try:
        cursor.execute(
            "INSERT INTO activity_logs (actor, action, target, details) VALUES (%s, %s, %s, %s)",
            (actor, action, target, details),
        )
    except Exception:
        pass


def fetch_app_settings(cursor) -> dict:
    """Load portal settings from app_settings, falling back to DEFAULT_SETTINGS."""
    settings = dict(DEFAULT_SETTINGS)
    try:
        cursor.execute("SELECT setting_key, setting_value FROM app_settings")
        for row in cursor.fetchall():
            if isinstance(row, dict):
                settings[row["setting_key"]] = row["setting_value"]
            else:
                settings[row[0]] = row[1]
    except Exception:
        pass
    return settings
