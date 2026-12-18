import os

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-secret-minimum-32-bytes-long-key"
os.environ["SCHEDULER_ENABLED"] = "false"
os.environ["APP_ENV"] = "test"
