"""Quick test script to verify Gemini API connection"""
import os
import sys

# Add Django project to path
sys.path.insert(0, 'MolakhsAi')

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'MolakhsAi.settings')

import django
django.setup()

from django.conf import settings
import google.generativeai as genai

# Get API key
api_key = getattr(settings, 'GEMINI_API_KEY', '')
print(f"API Key found: {bool(api_key)}")
print(f"API Key length: {len(api_key) if api_key else 0}")

if not api_key:
    print("ERROR: No API key found!")
    sys.exit(1)

# Configure and test
try:
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-1.5-pro')
    
    # Simple test
    response = model.generate_content("Say 'Hello' in Arabic")
    print(f"SUCCESS! Response: {response.text}")
except Exception as e:
    print(f"ERROR: {str(e)}")
    import traceback
    traceback.print_exc()

