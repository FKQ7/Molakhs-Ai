# Mulakhas AI - Setup Instructions

## Installation Steps

1. **Install Python Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set Up AI API Key (Optional but Recommended)**
   - See `AI_SETUP.md` for detailed instructions
   - Get your free API key from: https://makersuite.google.com/app/apikey
   - Set it as environment variable: `GEMINI_API_KEY`
   - Without API key, the system will use a mock summarizer

2. **Run Database Migrations**
   ```bash
   cd MolakhsAi
   python manage.py makemigrations summaries
   python manage.py migrate
   ```

3. **Create a Superuser (Optional, for admin access)**
   ```bash
   python manage.py createsuperuser
   ```

4. **Run the Development Server**
   ```bash
   python manage.py runserver
   ```

5. **Access the Application**
   - Open your browser and go to: http://127.0.0.1:8000/
   - Register a new account or use the admin panel to create a user

## Features Implemented

- ✅ User authentication (registration and login)
- ✅ File upload (PDF, DOCX, TXT)
- ✅ Text extraction from uploaded files
- ✅ Language selection (Arabic, English, Both)
- ✅ Mock summary generation
- ✅ Card-based summary display
- ✅ My Summaries page with pagination
- ✅ Arabic-first RTL interface
- ✅ Responsive mobile-first design

## Testing Checklist

1. **File Upload**
   - Upload PDF file
   - Upload DOCX file
   - Upload TXT file
   - Test invalid file types (should be rejected)
   - Test file size limits (max 10MB)

2. **Text Extraction**
   - Verify text is extracted correctly from each file type
   - Check that extracted text is displayed in language selection

3. **Language Selection**
   - Select Arabic only
   - Select English only
   - Select Both languages
   - Verify summary generation for each option

4. **Summary Display**
   - Check one-sentence summary appears
   - Verify sections display correctly
   - Test "both" language display
   - Test responsive design on mobile/tablet/desktop

5. **Authentication**
   - Register new user
   - Login with credentials
   - Logout
   - Access protected pages without login (should redirect)

## Notes

- **AI Integration**: The app uses Google Gemini Pro for real AI summarization
  - Set `GEMINI_API_KEY` environment variable to enable AI features
  - Without API key, falls back to mock summarizer
  - See `AI_SETUP.md` for setup instructions
- All user-facing text is in Arabic
- Media files are stored in `MolakhsAi/media/uploads/`
- Database is SQLite (default Django setup)

