# AI Integration Setup - Google Gemini

## Getting Your API Key

1. **Visit Google AI Studio**
   - Go to: https://makersuite.google.com/app/apikey
   - Sign in with your Google account

2. **Create API Key**
   - Click "Create API Key"
   - Choose "Create API key in new project" or select an existing project
   - Copy your API key (it will look like: `AIzaSy...`)

3. **Set the API Key**

   **Option 1: Environment Variable (Recommended)**
   
   **Windows (PowerShell):**
   ```powershell
   $env:GEMINI_API_KEY="your-api-key-here"
   ```
   
   **Windows (Command Prompt):**
   ```cmd
   set GEMINI_API_KEY=your-api-key-here
   ```
   
   **Linux/Mac:**
   ```bash
   export GEMINI_API_KEY="your-api-key-here"
   ```
   
   **Option 2: Add to settings.py (Not Recommended for Production)**
   
   In `MolakhsAi/MolakhsAi/settings.py`, replace:
   ```python
   GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')
   ```
   
   With:
   ```python
   GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', 'your-api-key-here')
   ```

## Installation & Environment

After setting the API key, create a `.env` file (same folder as `manage.py`) and add:

```
DJANGO_SECRET_KEY=change-me
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
DJANGO_CSRF_TRUSTED_ORIGINS=http://127.0.0.1,http://localhost
SUMMARY_RATE_LIMIT=5
CHAT_RATE_LIMIT=30
THROTTLE_WINDOW_SECONDS=3600
AI_REQUEST_TIMEOUT=60
GEMINI_API_KEY=your-api-key-here
```

Install the required packages:

```bash
pip install google-generativeai
```

Or install all requirements:

```bash
pip install -r requirements.txt
```

## How It Works

1. **Text Extraction**: The uploaded file (PDF/DOCX/TXT) is parsed to extract text
2. **AI Processing**: The extracted text is sent to Google Gemini Pro with a specialized prompt
3. **Summary Generation**: Gemini creates:
   - A one-sentence summary
   - 3-6 logical sections with titles and content
   - In the selected language (Arabic, English, or Both)
4. **Display**: The summary is displayed in a card-based layout

## Prompt Design

The AI uses a carefully crafted prompt that:
- Instructs the model to create study-focused summaries
- Requests structured JSON output
- Emphasizes clarity and educational value
- Handles Arabic and English content
- Focuses on key concepts and important information

## Fallback Behavior

If the API key is not set or there's an error:
- The system automatically falls back to a mock summarizer
- Users will still get summaries (though less sophisticated)
- No errors will be shown to users
- Responses are sanitized before rendering to prevent malicious HTML
- Timeouts and retry limits protect against runaway API calls

## API Limits

Google Gemini Free Tier:
- 60 requests per minute
- 1,500 requests per day
- Sufficient for MVP testing

For production, consider:
- Implementing rate limiting
- Caching summaries
- Using paid tier for higher limits

## Testing

1. Set your API key
2. Upload a test file (PDF, DOCX, or TXT)
3. Select your preferred language
4. Generate summary
5. Verify the AI-generated content appears correctly

## Troubleshooting

**"No API key" error:**
- Make sure you've set the GEMINI_API_KEY environment variable
- Restart your Django development server after setting the variable

**"Import error" for google.generativeai:**
- Run: `pip install google-generativeai`

**API errors:**
- Check your API key is valid
- Verify you have internet connection
- Check Google AI Studio for API status

