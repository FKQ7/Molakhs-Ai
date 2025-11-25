# Molakhs AI

A Django-based study summarization tool powered by Gemini AI.

## Features
- Upload PDF, DOCX, TXT files
- Automatic summarization in Arabic or English
- Interactive chat with the summarized content
- Categorization for Books and Study Materials
- Dark mode UI optimized for reading

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Set up environment variables:
   Create a `.env` file in the root directory and add your Gemini API key:
   ```
   GEMINI_API_KEY=your_api_key_here
   ```

3. Run migrations:
   ```bash
   python MolakhsAi/manage.py migrate
   ```

4. Start server:
   ```bash
   python MolakhsAi/manage.py runserver
   ```

