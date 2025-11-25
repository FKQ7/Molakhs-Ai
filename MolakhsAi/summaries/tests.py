from django.conf import settings
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from .forms import FileUploadForm
from .safety import clean_ai_html
from .throttle import ThrottleError, throttle_action


class FileUploadFormTests(TestCase):
    def test_rejects_large_files(self):
        with self.settings(MAX_UPLOAD_SIZE_BYTES=10):
            oversized = SimpleUploadedFile(
                "huge.pdf",
                b"x" * 11,
                content_type="application/pdf",
            )
            form = FileUploadForm(data={'category': 'book'}, files={'file': oversized})
            self.assertFalse(form.is_valid())
            self.assertIn('حجم الملف', str(form.errors))

    def test_rejects_invalid_mime(self):
        malicious = SimpleUploadedFile(
            "fake.pdf",
            b"data",
            content_type="application/octet-stream",
        )
        form = FileUploadForm(data={'category': 'book'}, files={'file': malicious})
        self.assertFalse(form.is_valid())
        self.assertIn('نوع الملف غير معتمد', str(form.errors))


class ThrottleTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_throttle_blocks_after_limit(self):
        limit = 2
        for _ in range(limit):
            throttle_action(user_id=1, scope='test', limit=limit, window_seconds=60)
        with self.assertRaises(ThrottleError):
            throttle_action(user_id=1, scope='test', limit=limit, window_seconds=60)


class SafetyTests(TestCase):
    def test_clean_ai_html_strips_scripts(self):
        dirty = '<script>alert(1)</script><p>safe</p>'
        cleaned = clean_ai_html(dirty)
        self.assertIn('<p>safe</p>', cleaned)
        self.assertNotIn('<script>', cleaned)
