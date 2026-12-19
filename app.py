"""Wanderly entry point. Run with:  python app.py"""
from wanderly import create_app
from wanderly.config import Config

app = create_app()

if __name__ == "__main__":
    print(f"🚀 Wanderly running on http://localhost:{Config.PORT}")
    if not Config.GEMINI_API_KEY:
        print("ℹ️  GEMINI_API_KEY not set — using demo answers.")
    if not (Config.SMTP_HOST and Config.SMTP_USER and Config.SMTP_PASS):
        print("ℹ️  SMTP not configured — reset links print to this console.")
    if Config.JWT_SECRET == "dev-secret-change-me" or Config.JWT_SECRET.startswith("change-this"):
        print("⚠️  JWT_SECRET is a placeholder — set a long random value in .env before deploying.")
    app.run(host="0.0.0.0", port=Config.PORT, debug=False, threaded=True)
