from django.db import models
from django.contrib.auth.models import User


class UploadedFile(models.Model):
    CATEGORY_CHOICES = [
        ('book', 'كتاب (Book)'),
        ('study_material', 'مادة دراسية (Study Material)'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='uploaded_files')
    file = models.FileField(upload_to='uploads/%Y/%m/%d/')
    original_filename = models.CharField(max_length=255)
    file_type = models.CharField(max_length=10)  # 'pdf', 'docx', 'txt'
    file_size = models.IntegerField()  # in bytes
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='study_material')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    extracted_text = models.TextField(blank=True)  # Store parsed text
    
    class Meta:
        ordering = ['-uploaded_at']
        verbose_name = 'ملف مرفوع'
        verbose_name_plural = 'الملفات المرفوعة'
    
    def __str__(self):
        return self.original_filename


class Summary(models.Model):
    LANGUAGE_CHOICES = [
        ('ar', 'عربي'),
        ('en', 'English'),
        ('both', 'عربي وإنجليزي'),
    ]
    
    uploaded_file = models.OneToOneField(UploadedFile, on_delete=models.CASCADE, related_name='summary')
    language = models.CharField(max_length=5, choices=LANGUAGE_CHOICES)
    one_sentence_summary = models.TextField()  # Main summary sentence
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'ملخص'
        verbose_name_plural = 'الملخصات'
    
    def __str__(self):
        return f"ملخص {self.uploaded_file.original_filename}"


class SummarySection(models.Model):
    summary = models.ForeignKey(Summary, on_delete=models.CASCADE, related_name='sections')
    title = models.CharField(max_length=200)  # Section title
    content = models.TextField()  # Section content
    order = models.PositiveIntegerField(default=0)  # For ordering sections
    language = models.CharField(max_length=5)  # 'ar' or 'en' if both languages
    
    class Meta:
        ordering = ['order', 'id']
        verbose_name = 'قسم الملخص'
        verbose_name_plural = 'أقسام الملخص'
    
    def __str__(self):
        return self.title


class ChatSession(models.Model):
    summary = models.OneToOneField(Summary, on_delete=models.CASCADE, related_name='chat_session')
    title = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title or f"جلسة {self.summary.id}"


class ChatMessage(models.Model):
    RENDER_MODES = [
        ('plain', 'Plain'),
        ('markdown', 'Markdown'),
        ('rich', 'Rich HTML'),
    ]

    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name='messages')
    is_user = models.BooleanField(default=False)
    content = models.TextField()
    sections = models.JSONField(null=True, blank=True)
    render_mode = models.CharField(max_length=20, choices=RENDER_MODES, default='rich')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        role = 'مستخدم' if self.is_user else 'مساعد'
        return f"{role} - {self.created_at:%Y-%m-%d %H:%M}"
