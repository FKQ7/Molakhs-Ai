from django import forms
from .models import UploadedFile


class FileUploadForm(forms.ModelForm):
    class Meta:
        model = UploadedFile
        fields = ['file', 'category']
        widgets = {
            'file': forms.FileInput(attrs={
                'accept': '.pdf,.docx,.txt',
                'class': 'block w-full text-sm text-gray-900 border border-gray-300 rounded-lg cursor-pointer bg-gray-50 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500',
            }),
            'category': forms.RadioSelect(attrs={
                'class': 'category-radio gap-4'
            })
        }
    
    def clean_file(self):
        file = self.cleaned_data.get('file')
        if not file:
            raise forms.ValidationError('يرجى اختيار ملف للرفع')
        
        # Check file size (max 10MB)
        max_size = 10 * 1024 * 1024  # 10MB
        if file.size > max_size:
            raise forms.ValidationError('حجم الملف كبير جداً. الحد الأقصى هو 10 ميجابايت')
        
        # Check file extension
        ext = file.name.split('.')[-1].lower()
        if ext not in ['pdf', 'docx', 'txt']:
            raise forms.ValidationError('نوع الملف غير مدعوم. يرجى رفع ملف PDF أو DOCX أو TXT')
        
        return file


class LanguageSelectionForm(forms.Form):
    LANGUAGE_CHOICES = [
        ('ar', 'عربي فقط'),
        ('en', 'English Only'),
        ('both', 'عربي وإنجليزي'),
    ]
    
    language = forms.ChoiceField(
        choices=LANGUAGE_CHOICES,
        widget=forms.RadioSelect(attrs={
            'class': 'language-radio'
        }),
        label='اختر لغة الملخص'
    )
