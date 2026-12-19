"""MongoDB connection helper."""
import sys
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from .config import Config

_client = None
_db = None

def init_db(client=None):
    """Connect and create indexes. A pre-built client may be injected (used by tests)."""
    global _client, _db
    _client = client or MongoClient(Config.MONGO_URI, serverSelectionTimeoutMS=5000)
    _db = _client.get_default_database(default="wanderly")
    try:
        _db.users.create_index("email", unique=True)
        _db.chats.create_index([("user_id", 1), ("updated_at", -1)])
    except PyMongoError as e:
        print(f"\n❌ Cannot connect to MongoDB at {Config.MONGO_URI}\n   {e}\n"
              "   Start MongoDB (or set MONGO_URI to a MongoDB Atlas URL) and try again.\n")
        sys.exit(1)
    return _db

def get_db():
    return _db
