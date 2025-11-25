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
from .utils import (
    generate_summary as generate_ai_summary,
    generate_chat_response,
    normalize_summary_payload,
)
import json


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
            
            # No text extraction needed - AI will read the file directly
            # Redirect to language selection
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
            return redirect('generate_summary', file_id=file_id, language=language)
    else:
        form = LanguageSelectionForm()
    
    # Show file info instead of text preview
    context = {
        'uploaded_file': uploaded_file,
        'form': form,
    }
    return render(request, 'summaries/select_language.html', context)


@login_required
def generate_summary(request, file_id, language):
    """Generate summary and redirect to detail page."""
    if request.method != 'GET':
        messages.error(request, 'طريقة غير صحيحة')
        return redirect('select_language', file_id=file_id)
    
    uploaded_file = get_object_or_404(UploadedFile, id=file_id, user=request.user)
    
    # Check if summary already exists
    if hasattr(uploaded_file, 'summary'):
        return redirect('summary_detail', summary_id=uploaded_file.summary.id)
    
    # Generate AI summary - pass the file object directly
    try:
        summary_data = generate_ai_summary(uploaded_file, language)
        summary_data = normalize_summary_payload(summary_data, language)
        
        # Create Summary object
        summary = Summary.objects.create(
            uploaded_file=uploaded_file,
            language=language,
            one_sentence_summary=summary_data['one_sentence_summary']
        )
        
        # Create SummarySection objects
        for order, section_data in enumerate(summary_data['sections'], 1):
            SummarySection.objects.create(
                summary=summary,
                title=section_data['title'],
                content=section_data['content'],
                order=order,
                language=section_data['language']
            )
        _ensure_chat_session(summary, summary_data)
        messages.success(request, 'تم إنشاء الملخص بنجاح!')
        return redirect('summary_detail', summary_id=summary.id)
    
    except Exception as e:
        messages.error(request, f'حدث خطأ أثناء إنشاء الملخص: {str(e)}')
        return redirect('select_language', file_id=file_id)


@login_required
def summary_detail(request, summary_id):
    """Display summary in card-based layout."""
    summary = get_object_or_404(Summary, id=summary_id)
    
    # Check if user owns this summary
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
def my_summaries(request):
    """List all user's summaries."""
    summaries = Summary.objects.filter(uploaded_file__user=request.user)
    
    # Pagination
    paginator = Paginator(summaries, 12)  # 12 per page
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

    ai_payload = generate_chat_response(session, user_message)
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
