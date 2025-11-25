import os
import json
import logging
import base64
import requests
import re
from django.conf import settings
from django.utils.html import strip_tags

logger = logging.getLogger(__name__)

class AIService:
    @staticmethod
    def get_api_key():
        api_key = getattr(settings, 'GEMINI_API_KEY', '')
        if not api_key:
            logger.warning("GEMINI_API_KEY not found in settings.")
        return api_key

    @staticmethod
    def generate_summary(uploaded_file, language='ar'):
        """
        Orchestrates the summary generation process.
        """
        api_key = AIService.get_api_key()
        if not api_key:
            return AIService._generate_mock_summary(language)

        try:
            return AIService._call_gemini_for_summary(uploaded_file, language, api_key)
        except Exception as e:
            logger.error(f"AI Summary Generation failed: {e}", exc_info=True)
            return AIService._generate_error_summary(str(e), language)

    @staticmethod
    def _call_gemini_for_summary(uploaded_file, language, api_key):
        import google.generativeai as genai
        
        genai.configure(api_key=api_key)
        
        file_path = uploaded_file.file.path
        file_type = uploaded_file.file_type.lower()
        
        mime_types = {
            'pdf': 'application/pdf',
            'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'txt': 'text/plain',
        }
        mime_type = mime_types.get(file_type, 'application/octet-stream')
        
        with open(file_path, 'rb') as f:
            file_data = f.read()

        category = getattr(uploaded_file, 'category', 'study_material')
        prompt_text = AIService._build_summary_prompt(category, language)

        try:
            model = genai.GenerativeModel('gemini-2.5-flash-preview-09-2025')
            
            file_part = {
                "mime_type": mime_type,
                "data": file_data
            }
            
            response = model.generate_content(
                [prompt_text, file_part],
                generation_config={
                    'temperature': 0.3,
                    'top_p': 0.95,
                    'top_k': 40,
                    'max_output_tokens': 4096,
                }
            )
            response_text = response.text.strip()
            return AIService._parse_json_response(response_text, language)

        except Exception as sdk_error:
            logger.warning(f"SDK failed, attempting REST fallback: {sdk_error}")
            return AIService._call_gemini_rest_fallback(prompt_text, file_data, mime_type, api_key, language)

    @staticmethod
    def _call_gemini_rest_fallback(prompt_text, file_data, mime_type, api_key, language):
        api_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-09-2025:generateContent?key={api_key}"
        file_data_b64 = base64.b64encode(file_data).decode('utf-8')
        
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
                "maxOutputTokens": 4096
            }
        }
        
        resp = requests.post(api_url, json=payload)
        resp.raise_for_status()
        result = resp.json()
        
        if 'candidates' in result and len(result['candidates']) > 0:
            response_text = result['candidates'][0]['content']['parts'][0]['text'].strip()
            return AIService._parse_json_response(response_text, language)
        raise ValueError("Invalid REST response from Gemini")

    @staticmethod
    def _build_summary_prompt(category, language):
        if category == 'book':
            cat_focus = "كتاب كامل أو فصل من كتاب" if language == 'ar' else "Book or Chapter"
            cat_prompt = """
            - Focus on narrative flow and main ideas.
            - Extract key themes for each chapter.
            - Capture the author's core message.
            """ if language != 'ar' else """
            - ركز على تسلسل الأفكار والسردية العامة للكتاب.
            - استخرج الأفكار الرئيسية لكل فصل (أو جزء رئيسي) كقسم مستقل.
            - اهتم بالسياق العام والرسالة التي يريد الكاتب إيصالها.
            """
        else:
            cat_focus = "مادة دراسية" if language == 'ar' else "Study Material"
            cat_prompt = """
            - Focus on testable concepts and definitions.
            - Extract laws, theories, and key terms clearly.
            - Structure for studying/memorization.
            """ if language != 'ar' else """
            - ركز على المفاهيم القابلة للاختبار والنقاط الهامة للامتحانات.
            - استخرج التعريفات، القوانين، والنظريات بوضوح.
            - نظم المعلومات بشكل هيكلي يساعد الطالب على المذاكرة والحفظ.
            """

        json_structure = """
        {
            "one_sentence_summary": "...",
            "sections": [
                { "title": "...", "content": "..." }
            ]
        }
        """

        if language == 'ar':
            return f"""
            أنت مساعد ذكي.
            المهمة: تلخيص {cat_focus}.
            التوجيهات: {cat_prompt}
            المخرجات: JSON فقط.
            {json_structure}
            """
        elif language == 'en':
            return f"""
            You are a smart assistant.
            Task: Summarize {cat_focus}.
            Guidelines: {cat_prompt}
            Output: JSON only.
            {json_structure}
            """
        else:
            return f"""
            Task: Summarize in BOTH Arabic and English.
            Output JSON:
            {{
                "one_sentence_summary": "Ar first then En",
                "sections": [
                    {{ "title": "Ar Title", "content": "Ar Content", "language": "ar" }},
                    {{ "title": "En Title", "content": "En Content", "language": "en" }}
                ]
            }}
            """

    @staticmethod
    def _parse_json_response(text, language):
        # Pre-cleaning: Strip Markdown code blocks using regex
        # This handles ```json ... ```, ``` ... ```, and purely indented blocks better
        cleaned_text = text.strip()
        
        # Regex to find content inside ```json ... ``` or just ``` ... ```
        # The re.DOTALL flag allows . to match newlines
        json_block_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', cleaned_text, re.DOTALL)
        if json_block_match:
            cleaned_text = json_block_match.group(1)
        
        try:
            return json.loads(cleaned_text)
        except json.JSONDecodeError:
            # If first attempt fails, try the repair utility
            # Log as INFO or WARNING, not ERROR, since we have a fallback
            logger.info(f"Initial JSON parse failed, attempting repair on response: {cleaned_text[:50]}...")
            
            try:
                from summaries.services.text_utils import fix_incomplete_json
            except ModuleNotFoundError:
                from MolakhsAi.summaries.services.text_utils import fix_incomplete_json  # type: ignore
            try:
                repaired_text = fix_incomplete_json(cleaned_text)
                return json.loads(repaired_text)
            except Exception as e:
                # Only log ERROR if the repair ALSO fails
                logger.error(f"Final JSON parsing failed after repair attempt: {e}")
                return AIService._generate_error_summary("JSON Parse Error", language)

    @staticmethod
    def _generate_mock_summary(language):
        return {
            "one_sentence_summary": "Mock Summary (No API Key)",
            "sections": [{"title": "Mock Section", "content": "Please configure API Key.", "language": language}]
        }

    @staticmethod
    def _generate_error_summary(error_msg, language):
         return {
            "one_sentence_summary": f"Error: {error_msg}",
            "sections": []
        }

    @staticmethod
    def generate_chat_response(session, user_message):
        api_key = AIService.get_api_key()
        summary = session.summary
        
        context = {
            "file": summary.uploaded_file.original_filename,
            "summary": summary.one_sentence_summary,
            "sections": list(summary.sections.values('title', 'content', 'language'))
        }
        
        if not api_key:
            return AIService._generate_mock_chat_response(user_message)

        prompt = f"""
        Context: {json.dumps(context, ensure_ascii=False)}
        User Message: {user_message}
        
        Return JSON:
        {{
            "reply": "HTML response",
            "sections": [OPTIONAL detailed sections]
        }}
        """
        
        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel('gemini-2.5-flash-preview-09-2025')
            response = model.generate_content(prompt)
            
            try:
                from summaries.services.text_utils import parse_structured_response
            except ModuleNotFoundError:
                from MolakhsAi.summaries.services.text_utils import parse_structured_response  # type: ignore
            return parse_structured_response(response.text)
        except Exception as e:
            logger.error(f"Chat Gen Error: {e}")
            return AIService._generate_mock_chat_response(user_message)

    @staticmethod
    def _generate_mock_chat_response(user_message):
        return {
            "reply": f"<p>Mock reply to: {user_message}</p>",
            "sections": [],
            "render_mode": "rich"
        }
