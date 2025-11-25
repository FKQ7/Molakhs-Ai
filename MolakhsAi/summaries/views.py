from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.contrib import messages
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from .models import UploadedFile, Summary, SummarySection, ChatSession, ChatMessage
from .forms import FileUploadForm, LanguageSelectionForm
from .services.ai_service import AIService
from .services.text_utils import normalize_summary_payload
import json
import logging
import threading

logger = logging.getLogger(__name__)

def home(request):
    """Home page with upload form and recent summaries."""
    recent_summaries = None
    if request.user.is_authenticated:
        recent_summaries = Summary.objects.filter(
            uploaded_file__user=request.user
        )[:10]
    
    context = {
        'recent_summaries': recent_summaries,
    }
    return render(request, 'summaries/home.html', context)


@login_required
def upload_file(request):
    """Handle file upload."""
    if request.method == 'POST':
        form = FileUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = form.save(commit=False)
            uploaded_file.user = request.user
            uploaded_file.original_filename = uploaded_file.file.name
            
            # Determine file type
            ext = uploaded_file.file.name.split('.')[-1].lower()
            uploaded_file.file_type = ext
            uploaded_file.file_size = uploaded_file.file.size
            
            uploaded_file.save()
            
            return redirect('select_language', file_id=uploaded_file.id)
        else:
            messages.error(request, 'يرجى التحقق من الملف المرفوع')
    else:
        form = FileUploadForm()
    
    return render(request, 'summaries/upload.html', {'form': form})


@login_required
def select_language(request, file_id):
    """Language selection page."""
    uploaded_file = get_object_or_404(UploadedFile, id=file_id, user=request.user)
    
    if request.method == 'POST':
        form = LanguageSelectionForm(request.POST)
        if form.is_valid():
            language = form.cleaned_data['language']
            return redirect('process_summary', file_id=file_id, language=language)
    else:
        form = LanguageSelectionForm()
    
    context = {
        'uploaded_file': uploaded_file,
        'form': form,
    }
    return render(request, 'summaries/select_language.html', context)

@login_required
def process_summary_view(request, file_id, language):
    """
    Renders the processing page with typing animation and
    kicks off the background thread to generate the summary.
    """
    uploaded_file = get_object_or_404(UploadedFile, id=file_id, user=request.user)
    
    # Check if summary already exists
    if hasattr(uploaded_file, 'summary'):
        return redirect('summary_detail', summary_id=uploaded_file.summary.id)
        
    # Reset status if failed previously so user can retry
    if uploaded_file.processing_status == 'failed':
        uploaded_file.processing_status = 'pending'
        uploaded_file.processing_error = ''
        uploaded_file.save()

    # Start background thread if not already processing
    # In production with Celery, this would be: generate_summary_task.delay(...)
    if uploaded_file.processing_status == 'pending':
        uploaded_file.processing_status = 'processing'
        uploaded_file.save()
        thread = threading.Thread(target=_run_summary_generation, args=(file_id, language))
        thread.start()

    return render(request, 'summaries/processing.html', {'file_id': file_id})


def _run_summary_generation(file_id, language):
    """
    Background worker function (simulating Celery task).
    """
    # Re-fetch to avoid race conditions / stale objects
    try:
        uploaded_file = UploadedFile.objects.get(id=file_id)
    except UploadedFile.DoesNotExist:
        logger.error(f"File {file_id} not found in background task")
        return

    try:
        logger.info(f"Starting summary generation for file {file_id}")
        summary_data = AIService.generate_summary(uploaded_file, language)
        summary_data = normalize_summary_payload(summary_data, language)
        
        # Create Summary object
        summary = Summary.objects.create(
            uploaded_file=uploaded_file,
            language=language,
            one_sentence_summary=summary_data['one_sentence_summary']
        )
        
        for order, section_data in enumerate(summary_data['sections'], 1):
            SummarySection.objects.create(
                summary=summary,
                title=section_data.get('title', f'قسم {order}'),
                content=section_data.get('content', ''),
                order=order,
                language=section_data.get('language', language)
            )
        
        _ensure_chat_session(summary, summary_data)
        
        # Mark complete
        uploaded_file.processing_status = 'complete'
        uploaded_file.save()
        logger.info(f"Summary generation complete for file {file_id}")

    except Exception as e:
        logger.error(f"Background summary failed: {e}", exc_info=True)
        uploaded_file.processing_status = 'failed'
        uploaded_file.processing_error = str(e)
        uploaded_file.save()


@login_required
def check_summary_status(request, file_id):
    """API endpoint for frontend polling."""
    uploaded_file = get_object_or_404(UploadedFile, id=file_id, user=request.user)
    
    response = {
        'status': uploaded_file.processing_status,
    }
    
    if uploaded_file.processing_status == 'complete' and hasattr(uploaded_file, 'summary'):
        response['summary_id'] = uploaded_file.summary.id
    elif uploaded_file.processing_status == 'failed':
        response['error'] = uploaded_file.processing_error or "Unknown error"
        
    return JsonResponse(response)


@login_required
def generate_summary(request, file_id, language):
    """
    Legacy View: Redirects to new processing view to ensure backward compatibility
    if user hits this URL directly.
    """
    return redirect('process_summary', file_id=file_id, language=language)


@login_required
def summary_detail(request, summary_id):
    """Display summary in card-based layout."""
    summary = get_object_or_404(Summary, id=summary_id)
    
    if summary.uploaded_file.user != request.user:
        messages.error(request, 'ليس لديك صلاحية لعرض هذا الملخص')
        return redirect('home')
    
    sections = summary.sections.all()
    _ensure_chat_session(summary)
    has_chat = True
    
    context = {
        'summary': summary,
        'sections': sections,
        'has_chat': has_chat,
    }
    return render(request, 'summaries/summary_detail.html', context)

@login_required
@require_POST
def delete_summary(request, summary_id):
    """Delete a summary and its associated file."""
    summary = get_object_or_404(Summary, id=summary_id)
    
    if summary.uploaded_file.user != request.user:
        messages.error(request, 'ليس لديك صلاحية لحذف هذا الملخص')
        return redirect('my_summaries')
    
    # Deleting the file will cascade delete the summary
    summary.uploaded_file.delete()
    
    messages.success(request, 'تم حذف الملخص بنجاح')
    return redirect('my_summaries')


@login_required
def my_summaries(request):
    """List all user's summaries."""
    summaries = Summary.objects.filter(uploaded_file__user=request.user)
    
    paginator = Paginator(summaries, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    for summary in page_obj:
        _ensure_chat_session(summary)

    context = {
        'page_obj': page_obj,
    }
    return render(request, 'summaries/my_summaries.html', context)


def register(request):
    """User registration."""
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'تم إنشاء الحساب بنجاح!')
            return redirect('home')
        else:
            messages.error(request, 'يرجى تصحيح الأخطاء في النموذج')
    else:
        form = UserCreationForm()
    
    return render(request, 'summaries/registration.html', {'form': form})


@login_required
def summary_chat(request, summary_id):
    summary = get_object_or_404(Summary, id=summary_id)
    if summary.uploaded_file.user != request.user:
        messages.error(request, 'ليس لديك صلاحية للوصول لهذه الدردشة')
        return redirect('home')

    session = _ensure_chat_session(summary)
    chat_messages = session.messages.all()
    context = {
        'summary': summary,
        'session': session,
        'chat_messages': chat_messages,
    }
    return render(request, 'summaries/chat.html', context)


@login_required
@require_POST
def summary_chat_reply(request, summary_id):
    summary = get_object_or_404(Summary, id=summary_id)
    if summary.uploaded_file.user != request.user:
        return JsonResponse({'error': 'لا تملك صلاحية لهذه المحادثة'}, status=403)

    session = _ensure_chat_session(summary)

    try:
        payload = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'error': 'تنسيق غير صحيح'}, status=400)

    user_message = (payload.get('message') or '').strip()
    if not user_message:
        return JsonResponse({'error': 'يرجى كتابة رسالة'}, status=400)

    ChatMessage.objects.create(
        session=session,
        is_user=True,
        content=user_message,
        render_mode='plain'
    )

    # Use AIService
    ai_payload = AIService.generate_chat_response(session, user_message)
    
    assistant_message = ChatMessage.objects.create(
        session=session,
        is_user=False,
        content=ai_payload.get('reply', ''),
        sections=ai_payload.get('sections', []),
        render_mode=ai_payload.get('render_mode', 'rich')
    )

    return JsonResponse({'message': _serialize_message(assistant_message)})


def _ensure_chat_session(summary, summary_payload=None):
    session, created = ChatSession.objects.get_or_create(
        summary=summary,
        defaults={'title': summary.uploaded_file.original_filename}
    )
    if session.messages.filter(is_user=False).exists():
        return session

    if summary_payload is None:
        summary_payload = {
            'one_sentence_summary': summary.one_sentence_summary,
            'sections': list(summary.sections.order_by('order').values('title', 'content', 'language'))
        }

    sections = _build_section_payload(summary_payload.get('sections', []), summary.language)
    intro_html = _build_intro_html(summary_payload.get('one_sentence_summary', summary.one_sentence_summary), len(sections))
    ChatMessage.objects.create(
        session=session,
        is_user=False,
        content=intro_html,
        sections=sections,
        render_mode='rich'
    )
    return session


def _build_section_payload(sections, default_language):
    structured = []
    for idx, section in enumerate(sections):
        structured.append({
            "title": section.get('title') or f"قسم {idx + 1}",
            "body": _format_section_body(section.get('content', '')),
            "language": section.get('language', default_language),
            "collapsed": idx > 1,
        })
    return structured


def _build_intro_html(one_sentence_summary, sections_count):
    return (
        "<div>"
        "<h1>الملخص التنفيذي</h1>"
        f"<p>{one_sentence_summary}</p>"
        f"<p class=\"text-sm text-[var(--text-secondary)]\">يحتوي هذا الملف على {sections_count} قسم يمكن فتحه وإغلاقه للدردشة التفصيلية.</p>"
        "<p>اسألني عن أي جزء، اطلب تفسيرات بالـ LaTeX، أو اطلب تنسيق HTML.</p>"
        "</div>"
    )


def _format_section_body(text):
    paragraphs = [p.strip() for p in (text or '').split('\n') if p.strip()]
    if not paragraphs:
        return text
    return ''.join(f"<p>{p}</p>" for p in paragraphs)


def _serialize_message(message):
    return {
        'id': message.id,
        'is_user': message.is_user,
        'content': message.content,
        'render_mode': message.render_mode,
        'sections': message.sections or [],
        'timestamp': message.created_at.isoformat(),
    }
