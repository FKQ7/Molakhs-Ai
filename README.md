# Molakhs AI

A Django-based study summarization tool powered by Gemini AI.

## Features
- Upload PDF, DOCX, TXT files
- Automatic summarization in Arabic or English
- Interactive chat with the summarized content
- Categorization for Books and Study Materials
- Dark mode UI optimized for reading
- Per-user rate limiting, AI HTML sanitization, and processing status tracking

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Set up environment variables (create `.env` next to `manage.py`):
   ```
   DJANGO_SECRET_KEY=change-me
   DJANGO_DEBUG=True
   DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
   DJANGO_CSRF_TRUSTED_ORIGINS=http://127.0.0.1,http://localhost
   GEMINI_API_KEY=your_api_key_here
   SUMMARY_RATE_LIMIT=5
   CHAT_RATE_LIMIT=30
   THROTTLE_WINDOW_SECONDS=3600
   AI_REQUEST_TIMEOUT=60
   ```
   You can optionally add `DATABASE_URL=postgres://...` for Postgres deployments.

3. Run migrations:
   ```bash
   python MolakhsAi/manage.py migrate
   ```

4. Start server:
   ```bash
   python MolakhsAi/manage.py runserver
   ```

### Need HTTPS locally?

Use the SSL-enabled dev server that ships with the repo:

```bash
python MolakhsAi/manage.py runsslserver 0.0.0.0:8000 --certificate cert.pem --key key.pem
```

If you skip `--certificate/--key`, `runsslserver` auto-generates a self-signed cert that modern browsers let you trust once. After that you can load `https://127.0.0.1:8000` without the “only supports HTTP” warning.

