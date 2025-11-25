# Utility functions for file processing and AI summarization
from __future__ import annotations

import json
import logging
import os
import re
import time

from django.conf import settings
from django.utils.html import strip_tags, escape


logger = logging.getLogger(__name__)


def generate_ai_summary_from_file(uploaded_file, language='ar'):
    """
    Generate summary using Google Gemini AI by sending the file directly.
    This handles PDFs, DOCX, and images with OCR capabilities.
    
    Args:
        uploaded_file: UploadedFile model instance
        language: 'ar', 'en', or 'both'
    
    Returns:
        dict with:
            - one_sentence_summary: str
            - sections: list of dicts with 'title', 'content', 'language'
    """
    # Check if API key is configured
    api_key = getattr(settings, 'GEMINI_API_KEY', '')
    
    if not api_key:
        logger.warning("No GEMINI_API_KEY configured; falling back to mock summaries.")
        return generate_mock_summary("", language)
    
    try:
        import google.generativeai as genai  # type: ignore

        # Configure Gemini
        genai.configure(api_key=api_key)
        
        # Get file path and determine MIME type
        file_path = uploaded_file.file.path
        file_type = uploaded_file.file_type.lower()
        
        # Map file extensions to MIME types
        mime_types = {
            'pdf': 'application/pdf',
            'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'txt': 'text/plain',
        }
        mime_type = mime_types.get(file_type, 'application/octet-stream')
        
        # Read file content
        with open(file_path, 'rb') as f:
            file_data = f.read()
        
        # Determine prompt focus based on category
        category_focus = ""
        category_prompt = ""
        
        # Check category (default to study_material if not set)
        category = getattr(uploaded_file, 'category', 'study_material')
        
        if category == 'book':
            category_focus = "كتاب كامل أو فصل من كتاب"
            category_prompt = """
            بما أن الملف هو كتاب:
            - ركز على تسلسل الأفكار والسردية العامة للكتاب.
            - استخرج الأفكار الرئيسية لكل فصل (أو جزء رئيسي) كقسم مستقل.
            - اهتم بالسياق العام والرسالة التي يريد الكاتب إيصالها.
            - إذا كان الكتاب كبيراً، لخص أبرز النقاط المحورية دون الغوص في التفاصيل الفرعية الدقيقة جداً.
            """
        else:  # study_material
            category_focus = "مادة دراسية / محاضرة"
            category_prompt = """
            بما أن الملف مادة دراسية:
            - ركز على المفاهيم القابلة للاختبار والنقاط الهامة للامتحانات.
            - استخرج التعريفات، القوانين، والنظريات بوضوح.
            - نظم المعلومات بشكل هيكلي يساعد الطالب على المذاكرة والحفظ.
            - تجاهل المقدمات الإنشائية وركز على المحتوى العلمي الصلب.
            """

        # Create prompt based on language
        if language == 'ar':
            prompt_text = f"""أنت مساعد ذكي متخصص في إنشاء ملخصات {category_focus} واضحة ومفيدة.

المهمة: قم بقراءة الملف المرفق وإنشاء ملخص احترافي للمحتوى.

توجيهات خاصة بنوع الملف ({category_focus}):
{category_prompt}

المتطلبات العامة:
1. ابدأ بملخص في جملة واحدة يلخص المحتوى الرئيسي بشكل شامل
2. قسّم المحتوى إلى عدد الأقسام المنطقي (من 3 إلى 8) بناءً على بنية الملف
3. لكل قسم، اكتب عنواناً واضحاً ومحتوى ملخصاً (150-250 كلمة)
4. استخدم لغة واضحة وسهلة الفهم
5. احتفظ بالمصطلحات التقنية المهمة مع شرحها

التنسيق المطلوب (JSON فقط، بدون أي نص إضافي):
{{
    "one_sentence_summary": "ملخص في جملة واحدة",
    "sections": [
        {{
            "title": "عنوان القسم",
            "content": "محتوى القسم"
        }}
    ]
}}"""
        elif language == 'en':
            eng_category_prompt = category_prompt.replace("بما أن الملف هو كتاب:", "Since this is a book:").replace("بما أن الملف مادة دراسية:", "Since this is study material:")
            
            prompt_text = f"""You are an intelligent assistant specialized in creating clear and useful summaries for {category_focus}.

Task: Read the attached file and create a professional summary of the content.

Specific Guidelines for ({category_focus}):
{eng_category_prompt}

General Requirements:
1. Start with a one-sentence summary that comprehensively summarizes the main content
2. Divide the content into logical sections (3-8 sections) based on structure
3. For each section, write a clear title and summarized content (150-250 words)
4. Focus on essential information and important concepts
5. Use clear and easy-to-understand language

Required Format (JSON only, no additional text):
{{
    "one_sentence_summary": "One sentence summary",
    "sections": [
        {{
            "title": "Section title",
            "content": "Section content"
        }}
    ]
}}"""
        else:  # both
            prompt_text = f"""You are an intelligent assistant specialized in creating clear and useful summaries.

Task: Read the attached file ({category_focus}) and create a professional summary in BOTH Arabic and English.

Guidelines:
{category_prompt}

Requirements:
1. Start with a one-sentence summary in BOTH languages
2. Divide the content into logical sections (3-8 total sections per language)
3. For each section, create TWO versions (Arabic and English)
4. Focus on essential information and important concepts

Required Format (JSON only):
{{
    "one_sentence_summary": "Summary in both languages (Arabic first, then English)",
    "sections": [
        {{
            "title": "Arabic title",
            "content": "Arabic content",
            "language": "ar"
        }},
        {{
            "title": "English title",
            "content": "English content",
            "language": "en"
        }}
    ]
}}"""
        
        # Try using the SDK first with the specified model
        try:
            model = genai.GenerativeModel('gemini-2.5-flash-preview-09-2025')
            logger.debug("Preparing Gemini request for %s (%s bytes)", file_type, len(file_data))

            file_part = {
                "mime_type": mime_type,
                "data": file_data
            }
            max_retries = getattr(settings, "AI_REQUEST_MAX_RETRIES", 2)
            response_text = ""
            for attempt in range(1, max_retries + 1):
                try:
                    response = model.generate_content(
                        [prompt_text, file_part],
                        generation_config={
                            'temperature': 0.3,
                            'top_p': 0.95,
                            'top_k': 40,
                            'max_output_tokens': 4096,  # Increased for longer summaries
                        }
                    )
                    response_text = response.text.strip()
                    break
                except Exception as sdk_error:
                    logger.warning("Gemini SDK attempt %s/%s failed: %s", attempt, max_retries, sdk_error)
                    if attempt == max_retries:
                        raise
                    time.sleep(min(2 ** attempt, 5))
        except Exception as sdk_error:
            # If SDK fails, try REST API directly
            logger.warning("Gemini SDK failed, using REST API fallback: %s", sdk_error)
            import requests
            import base64
            
            # Prepare REST API request
            api_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-09-2025:generateContent?key={api_key}"
            
            # Encode file data as base64
            file_data_b64 = base64.b64encode(file_data).decode('utf-8')
            
            # Prepare request payload
            payload = {
                "contents": [{
                    "parts": [
                        {"text": prompt_text},
                        {
                            "inline_data": {
                                "mime_type": mime_type,
                                "data": file_data_b64
                            }
                        }
                    ]
                }],
                "generationConfig": {
                    "temperature": 0.3,
                    "topP": 0.95,
                    "topK": 40,
                    "maxOutputTokens": 4096  # Increased for longer summaries
                }
            }
            
            # Make REST API call
            rest_response = requests.post(api_url, json=payload, timeout=getattr(settings, "AI_REQUEST_TIMEOUT", 60))
            rest_response.raise_for_status()
            
            # Parse REST API response
            result = rest_response.json()
            if 'candidates' in result and len(result['candidates']) > 0:
                response_text = result['candidates'][0]['content']['parts'][0]['text'].strip()
                logger.debug("Gemini REST API response received successfully")
            else:
                raise ValueError(f"Unexpected REST API response: {result}")
        
        # Try to extract JSON from response
        # The AI might wrap JSON in markdown code blocks
        if '```json' in response_text:
            json_start = response_text.find('```json') + 7
            json_end = response_text.find('```', json_start)
            response_text = response_text[json_start:json_end].strip()
        elif '```' in response_text:
            json_start = response_text.find('```') + 3
            json_end = response_text.find('```', json_start)
            if json_end > json_start:
                response_text = response_text[json_start:json_end].strip()
        
        # Parse JSON
        try:
            summary_data = json.loads(response_text)
            
            # Validate structure
            if 'one_sentence_summary' not in summary_data:
                raise ValueError("Missing one_sentence_summary")
            if 'sections' not in summary_data:
                summary_data['sections'] = []
            
            # Ensure sections have language field
            for i, section in enumerate(summary_data['sections']):
                if 'language' not in section:
                    if language == 'both':
                        # Alternate between ar and en for 'both' mode
                        section['language'] = 'ar' if i % 2 == 0 else 'en'
                    else:
                        section['language'] = language
            
            return summary_data
            
        except json.JSONDecodeError as e:
            # If JSON parsing fails, try to fix incomplete JSON or extract manually
            logger.error("JSON parsing error from Gemini response: %s", e)
            logger.debug("Response text preview (%s chars): %s", len(response_text), response_text[:500])
            
            # Try to fix incomplete JSON by closing unclosed strings/objects
            try:
                fixed_json = fix_incomplete_json(response_text)
                summary_data = json.loads(fixed_json)
                
                # Validate structure
                if 'one_sentence_summary' not in summary_data:
                    raise ValueError("Missing one_sentence_summary")
                if 'sections' not in summary_data:
                    summary_data['sections'] = []
                
                # Ensure sections have language field
                for i, section in enumerate(summary_data['sections']):
                    if 'language' not in section:
                        if language == 'both':
                            section['language'] = 'ar' if i % 2 == 0 else 'en'
                        else:
                            section['language'] = language
                
                logger.debug("Successfully fixed incomplete JSON payload from Gemini")
                return summary_data
            except:
                # If fixing fails, try to extract what we can
                return parse_text_response(response_text, language)
            
    except ImportError:
        # google-generativeai not installed, fallback to mock
        return generate_mock_summary("", language)
    except Exception as e:
        # Any other error - log and raise to show user
        error_msg = str(e)
        logger.exception("Error calling Gemini API: %s", error_msg)
        
        # Return error message instead of silent fallback
        if language == 'ar':
            return {
                'one_sentence_summary': f'حدث خطأ أثناء الاتصال بالذكاء الاصطناعي: {error_msg[:100]}',
                'sections': []
            }
        elif language == 'en':
            return {
                'one_sentence_summary': f'Error connecting to AI: {error_msg[:100]}',
                'sections': []
            }
        else:
            return {
                'one_sentence_summary': f'حدث خطأ. Error: {error_msg[:50]}',
                'sections': []
            }


def fix_incomplete_json(json_str):
    """
    Try to fix incomplete JSON by closing unclosed strings and objects.
    """
    # Count unclosed quotes (accounting for escaped quotes)
    # Simple approach: count quotes that aren't escaped
    import re
    unescaped_quotes = len(re.findall(r'(?<!\\)"', json_str))
    if unescaped_quotes % 2 != 0:
        # Unclosed string, try to close it
        if not json_str.rstrip().endswith('"'):
            json_str += '"'
    
    # Try to close unclosed objects/arrays
    open_braces = json_str.count('{') - json_str.count('}')
    open_brackets = json_str.count('[') - json_str.count(']')
    
    # Close arrays first
    json_str += ']' * open_brackets
    
    # Close objects
    json_str += '}' * open_braces
    
    return json_str


def parse_text_response(text, language):
    """
    Fallback parser if JSON parsing fails.
    Tries to extract summary information from text response.
    """
    # Try to extract one_sentence_summary and sections from text
    summary_data = {
        'one_sentence_summary': '',
        'sections': []
    }
    
    # Try to find one_sentence_summary
    if '"one_sentence_summary"' in text:
        start = text.find('"one_sentence_summary"')
        start = text.find('"', start + 20) + 1
        end = text.find('"', start)
        if end > start:
            summary_data['one_sentence_summary'] = text[start:end]
    
    # Try to find sections
    if '"sections"' in text and '"title"' in text:
        # Extract sections manually using regex
        import re
        # Find all title/content pairs
        title_pattern = r'"title"\s*:\s*"([^"]+)"'
        titles = re.findall(title_pattern, text)
        content_pattern = r'"content"\s*:\s*"([^"]+)"'
        contents = re.findall(content_pattern, text)
        
        for i, (title, content) in enumerate(zip(titles, contents)):
            summary_data['sections'].append({
                'title': title,
                'content': content[:500],  # Limit content length
                'language': language if language != 'both' else ('ar' if i % 2 == 0 else 'en')
            })
    
    # If we couldn't extract anything, use the text as summary
    if not summary_data['one_sentence_summary']:
        summary_data['one_sentence_summary'] = text[:200] + ('...' if len(text) > 200 else '')
    
    return summary_data


def generate_mock_summary(text, language='ar'):
    """
    Generate a mock summary (fallback when AI is unavailable).
    
    Args:
        text: The extracted text to summarize (not used in mock)
        language: 'ar', 'en', or 'both'
    
    Returns:
        dict with:
            - one_sentence_summary: str
            - sections: list of dicts with 'title', 'content', 'language'
    """
    if language == 'ar':
        return {
            'one_sentence_summary': 'تم إنشاء ملخص للمحتوى المرفوع. يرجى إعداد مفتاح API لاستخدام الذكاء الاصطناعي.',
            'sections': [
                {
                    'title': 'القسم 1',
                    'content': 'هذا ملخص تجريبي. يرجى إعداد مفتاح API من Google Gemini للحصول على ملخصات ذكية.',
                    'language': 'ar'
                }
            ]
        }
    elif language == 'en':
        return {
            'one_sentence_summary': 'Summary created for uploaded content. Please set up API key to use AI features.',
            'sections': [
                {
                    'title': 'Section 1',
                    'content': 'This is a mock summary. Please set up Google Gemini API key to get intelligent summaries.',
                    'language': 'en'
                }
            ]
        }
    else:  # both
        return {
            'one_sentence_summary': 'تم إنشاء ملخص للمحتوى. Summary created for content.',
            'sections': [
                {
                    'title': 'القسم 1',
                    'content': 'هذا ملخص تجريبي. This is a mock summary.',
                    'language': 'ar'
                },
                {
                    'title': 'Section 1',
                    'content': 'This is a mock summary. هذا ملخص تجريبي.',
                    'language': 'en'
                }
            ]
        }


# Main function that uses AI
def generate_summary(uploaded_file, language='ar'):
    """
    Main function to generate summary from uploaded file.
    Sends file directly to AI for processing.
    
    Args:
        uploaded_file: UploadedFile model instance
        language: 'ar', 'en', or 'both'
    
    Returns:
        dict with:
            - one_sentence_summary: str
            - sections: list of dicts with 'title', 'content', 'language'
    """
    return generate_ai_summary_from_file(uploaded_file, language)


def generate_chat_response(session, user_message):
    """
    Generate a conversational response grounded in a saved summary.
    Returns dict with keys: reply (html/markdown) and optional sections list.
    """
    summary = session.summary
    summary_context = {
        "file": summary.uploaded_file.original_filename,
        "language": summary.language,
        "one_sentence_summary": summary.one_sentence_summary,
        "sections": [
            {
                "title": section.title,
                "content": section.content,
                "language": section.language,
            }
            for section in summary.sections.order_by('order')
        ],
    }

    history_q = []
    for msg in session.messages.order_by('-created_at')[:8]:
        role = "المستخدم" if msg.is_user else "المساعد"
        history_q.append(f"{role}: {strip_tags(msg.content)}")
    history_q = list(reversed(history_q))
    history_text = "\n".join(history_q) if history_q else "لا توجد رسائل سابقة."

    api_key = getattr(settings, 'GEMINI_API_KEY', '')
    if not api_key:
        return _generate_mock_chat_response(summary_context, user_message)

    prompt = f"""
أنت مساعد دراسة عربي حديث يعمل عبر واجهة دردشة داكنة. لديك ملخص محفوظ لملف بعنوان "{summary_context['file']}".

سياق الملخص (باللغات المتوفرة):
{json.dumps(summary_context, ensure_ascii=False, indent=2)}

المحادثة حتى الآن:
{history_text}

رسالة المستخدم الجديدة:
{user_message}

التعليمات المهمة:
- قدم فقرة افتتاحية موجزة في reply (3-4 جمل) ويمكنك استخدام HTML غني (مثل <h1>, <h2>, <strong>, <p>, <ol>, <code>) أو Markdown.
- استخدم LaTeX عبر $$المعادلة$$ أو \\(inline\\) متى ما دعت الحاجة.
- أنشئ دائماً مصفوفة sections، ويتكون كل عنصر من: {{"title": "عنوان وصفي", "body": "<p>HTML منسق</p>", "collapsed": true/false, "language": "ar/en"}}.
- ضع كل التفاصيل داخل الأقسام (1 إلى 6 أقسام)، واجعل أول قسمين collapsed=false والبقية true.
- التزم باللغة التي يطلبها المستخدم صراحة (إن قال Explain in English فليكن كل النص بالإنجليزية).
- ركّز على الربط بين سؤال المستخدم وأقسام الملف، واعط عناوين جذابة وعملية.
- أعد الاستجابة بصيغة JSON صالحة فقط.
- ابدأ الرد فوراً بـ ```json ولا تضف أي نص قبله.
- تجنب تماماً إضافة أي نص تمهيدي مثل "إليك الرد" أو "01". ابدأ فوراً بالرمز البرمجي.
- تأكد من إغلاق أقواس JSON بشكل صحيح.

نموذج JSON مطلوب:
{{
  "reply": "<div>يمكن أن يحوي HTML / Markdown / LaTeX</div>",
  "sections": [
    {{"title": "عنوان", "body": "<p>تفاصيل</p>", "collapsed": true}}
  ],
  "render_mode": "rich"
}}
    """.strip()

    try:
        import google.generativeai as genai  # type: ignore

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-2.5-flash-preview-09-2025')
        max_retries = getattr(settings, "AI_REQUEST_MAX_RETRIES", 2)
        last_error: Exception | None = None
        for attempt in range(1, max_retries + 1):
            try:
                response = model.generate_content(
                    prompt,
                    generation_config={
                        'temperature': 0.35,
                        'top_p': 0.9,
                        'top_k': 40,
                        'max_output_tokens': 4096,
                    }
                )
                response_text = response.text.strip()
                parsed = _parse_structured_response(response_text)
                return _enrich_chat_payload(parsed, user_message)
            except Exception as exc:
                last_error = exc
                logger.warning("Gemini chat attempt %s/%s failed: %s", attempt, max_retries, exc)
                if attempt == max_retries:
                    raise
                time.sleep(min(2 ** attempt, 5))
        if last_error:
            raise last_error
    except Exception as exc:
        logger.warning("generate_chat_response fallback due to %s", exc)
        return _generate_mock_chat_response(summary_context, user_message)


def normalize_summary_payload(summary_data, default_language='ar'):
    payload = summary_data or {}
    payload['one_sentence_summary'] = (payload.get('one_sentence_summary') or '').strip()
    payload['sections'] = _normalize_sections(payload.get('sections', []), default_language)
    return payload


def _parse_structured_response(raw_text):
    text = raw_text.strip()
    candidates = []

    # 1. Find all JSON code blocks
    # Use regex to find content between ```json and ``` (or just ```)
    import re
    code_blocks = re.findall(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
    candidates.extend(code_blocks)

    # 2. Also consider the raw text if it looks like JSON (starts with {)
    if text.lstrip().startswith('{'):
        candidates.append(text)

    # 3. Fallback: Try to find the largest outer {} block
    start_idx = text.find('{')
    end_idx = text.rfind('}')
    if start_idx != -1 and end_idx != -1:
        candidates.append(text[start_idx:end_idx+1])

    # Try to parse each candidate, preferring the last one (as AI often self-corrects)
    # or the longest one.
    valid_data = None
    
    # Reverse iterate to find the "final" answer if multiple exist
    for candidate in reversed(candidates):
        try:
            data = _load_json_lenient(candidate)
            if data and ('reply' in data or 'sections' in data):
                valid_data = data
                break
        except:
            # Try fixing incomplete JSON
            try:
                fixed = fix_incomplete_json(candidate)
                data = _load_json_lenient(fixed)
                if data and ('reply' in data or 'sections' in data):
                    valid_data = data
                    break
            except:
                continue
    
    if valid_data:
        return {
            "reply": (valid_data.get('reply') or '').strip(),
            "sections": valid_data.get('sections') or [],
            "render_mode": valid_data.get('render_mode', 'rich')
        }

    # FALLBACK: If all parsing fails, we MUST NOT return the raw JSON/text.
    # Instead, create a generic error message or try to treat text as HTML if it's simple.
    
    # If text contains ```json, it's likely a failed parse. Return a clean error.
    if '```json' in raw_text or '```' in raw_text:
        return {
            "reply": "<p>عذراً، حدث خطأ في معالجة الاستجابة. يرجى المحاولة مرة أخرى.</p>",
            "sections": [],
            "render_mode": "rich",
        }

    # If it's just text, return it as the reply
    return {
        "reply": _text_to_html(raw_text),
        "sections": [],
        "render_mode": "rich",
    }


def _load_json_lenient(text):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        try:
            return json.loads(_escape_newlines_inside_strings(text))
        except json.JSONDecodeError:
            return None


def _escape_newlines_inside_strings(text):
    result = []
    in_string = False
    escape = False
    for ch in text:
        if ch == '"' and not escape:
            in_string = not in_string
        if ch in ('\n', '\r', '\t') and in_string:
            if ch == '\t':
                result.append('\\t')
            else:
                result.append('\\n')
        else:
            result.append(ch)
        escape = (ch == '\\' and not escape)
    return ''.join(result)


def _enrich_chat_payload(payload, user_message=None):
    payload = payload or {}
    reply = (payload.get('reply') or '').strip()
    sections = payload.get('sections') or []

    if not sections and reply:
        sections = _split_reply_into_sections(reply)
        reply = "<p>Expand the collapsible sections below for the full explanation.</p>"

    decorated_sections = []
    for idx, section in enumerate(sections):
        decorated_sections.append(_decorate_section(section, idx))

    if not decorated_sections and user_message:
        decorated_sections = [{
            "title": "Details",
            "body": _text_to_html(user_message),
            "collapsed": False,
            "language": None,
        }]

    return {
        "reply": reply or "<p>Open the sections below for the detailed answer.</p>",
        "sections": decorated_sections,
        "render_mode": payload.get('render_mode', 'rich'),
    }


def _decorate_section(section, idx):
    title = (section.get('title') or f"Section {idx + 1}").strip()
    body = section.get('body') or ''
    if '<p' not in body and '<ul' not in body and '<div' not in body:
        body = _text_to_html(body)

    collapsed = section.get('collapsed')
    if collapsed is None:
        collapsed = idx > 1

    return {
        "title": title,
        "body": body,
        "collapsed": collapsed,
        "language": section.get('language'),
    }


def _split_reply_into_sections(reply):
    plain = strip_tags(reply).strip()
    if not plain:
        return []
    chunks = [chunk.strip() for chunk in re.split(r'\n{2,}', plain) if chunk.strip()]
    if not chunks:
        chunks = [plain]

    sections = []
    for idx, chunk in enumerate(chunks[:6]):
        title = chunk.split('.')[0][:60] or f"Section {idx + 1}"
        sections.append({
            "title": title,
            "body": _text_to_html(chunk),
            "collapsed": idx > 1,
            "language": 'en',
        })
    return sections


def _normalize_sections(sections, default_language):
    normalized = []
    for idx, section in enumerate(sections or []):
        normalized.append({
            "title": (section.get('title') or f"Section {idx + 1}").strip(),
            "content": _format_section_content(section.get('content', '')),
            "language": section.get('language') or default_language,
        })
    return normalized


def _format_section_content(content):
    text = (content or '').strip()
    if not text:
        return ''

    candidate = _strip_code_fence(text)
    parsed = _load_json_lenient(candidate)
    if isinstance(parsed, (dict, list)):
        return _json_to_plain_text(parsed).strip()

    return _strip_code_fence(text)


def _strip_code_fence(text):
    stripped = text.strip()
    if stripped.startswith('```'):
        closing = stripped.rfind('```')
        if closing > 3:
            body = stripped[3:closing]
            body = body.lstrip('json').lstrip('JSON').lstrip().lstrip('\n')
            return body.strip()
    return stripped


def _json_to_plain_text(data, indent=0):
    prefix = '  ' * indent
    if isinstance(data, dict):
        lines = []
        for key, value in data.items():
            lines.append(f"{prefix}- {key}:")
            lines.append(_json_to_plain_text(value, indent + 1))
        return '\n'.join(lines)
    if isinstance(data, list):
        lines = []
        for idx, value in enumerate(data, 1):
            lines.append(f"{prefix}{idx}. {_json_to_plain_text(value, indent + 1)}")
        return '\n'.join(lines)
    if data is None:
        return f"{prefix}• —"
    return f"{prefix}• {str(data)}"


def _generate_mock_chat_response(summary_context, user_message):
    fallback_reply = (
        f"<p>تم استلام سؤالك: <strong>{user_message}</strong>. "
        "لا تتوفر حالياً واجهة الذكاء الاصطناعي المباشرة، "
        "لذا نقدّم رداً استناداً إلى الملخص المحفوظ.</p>"
        "<p>يمكنك متابعة طرح الأسئلة أو طلب تفصيل أي قسم.</p>"
    )
    sections = []
    for idx, section in enumerate(summary_context.get('sections', [])[:3]):
        sections.append({
            "title": section.get('title') or f"قسم {idx + 1}",
            "body": _text_to_html(section.get('content', '')),
            "collapsed": idx > 1,
            "language": section.get('language'),
        })

    return _enrich_chat_payload({
        "reply": fallback_reply,
        "sections": sections,
        "render_mode": "rich",
    })


def _text_to_html(text):
    paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
    if not paragraphs:
        return text
    return ''.join(f"<p>{p}</p>" for p in paragraphs)
