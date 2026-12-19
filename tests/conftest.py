import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ["GEMINI_API_KEY"] = ""   # tests always use the demo AI
os.environ["SMTP_HOST"] = ""

import mongomock, pytest
from wanderly import create_app
from wanderly.extensions import limiter

@pytest.fixture()
def client(monkeypatch):
    app = create_app(mongomock.MongoClient())
    limiter.enabled = False
    app.config["TESTING"] = True
    return app.test_client()
