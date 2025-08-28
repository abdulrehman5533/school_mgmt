import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-secret-change-me"

    # ✅ Change SQLite to MySQL (XAMPP)
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or "mysql+pymysql://root:@localhost/school_mgmt"

    SQLALCHEMY_TRACK_MODIFICATIONS = False
