import re
import json

def fix_incomplete_json(json_str):
    """
    Try to fix incomplete JSON by closing unclosed strings and objects.
    """
    json_str = json_str.strip()
    
    # Simple quote balancing
    unescaped_quotes = len(re.findall(r'(?<!\\)"', json_str))
    if unescaped_quotes % 2 != 0:
        if not json_str.endswith('"'):
            json_str += '"'
    
    # Brace balancing
    open_braces = json_str.count('{') - json_str.count('}')
    open_brackets = json_str.count('[') - json_str.count(']')
    
    json_str += ']' * open_brackets
    json_str += '}' * open_braces
    
    return json_str

def parse_structured_response(raw_text):
    """
    Extracts JSON from AI response text.
    """
    text = raw_text.strip()
    
    # Extract JSON block
    if '```json' in text:
        match = re.search(r'```json\s*(\{.*?\})\s*```', text, re.DOTALL)
        if match:
            text = match.group(1)
    elif '```' in text:
        match = re.search(r'```\s*(\{.*?\})\s*```', text, re.DOTALL)
        if match:
            text = match.group(1)
            
    try:
        return json.loads(text)
    except:
        # Fallback to lenient parsing or plain text wrapper
        return {
            "reply": _text_to_html(raw_text),
            "sections": [],
            "render_mode": "rich"
        }

def _text_to_html(text):
    return "".join(f"<p>{p}</p>" for p in text.split('\n') if p.strip())

def normalize_summary_payload(payload, default_language='ar'):
    if not payload: 
        payload = {}
    
    # Ensure defaults
    if 'one_sentence_summary' not in payload:
        payload['one_sentence_summary'] = ""
    if 'sections' not in payload:
        payload['sections'] = []
        
    # Normalize sections
    for section in payload.get('sections', []):
        if 'language' not in section:
            section['language'] = default_language
            
    return payload
