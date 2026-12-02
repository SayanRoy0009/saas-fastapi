import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

APP_TITLE = os.getenv("APP_TITLE", "SaaS Admin Portal")
SECRET_KEY = os.getenv("SECRET_KEY", "secretkey")

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_USER = os.getenv("DB_USER", "root")
DB_PASS = os.getenv("DB_PASS", "")
DB_NAME = os.getenv("DB_NAME", "saas_fastapi")

DEFAULT_SETTINGS = {
    "company_name": "MySaaS",
    "support_email": "support@mysaas.local",
    "currency": "USD",
    "items_per_page": "10",
    "maintenance_mode": "false",
}
