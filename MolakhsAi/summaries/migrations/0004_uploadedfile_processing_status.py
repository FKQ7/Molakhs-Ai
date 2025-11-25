from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('summaries', '0003_uploadedfile_category'),
    ]

    operations = [
        migrations.AddField(
            model_name='uploadedfile',
            name='processing_error',
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name='uploadedfile',
            name='processing_status',
            field=models.CharField(choices=[('pending', 'Pending'), ('processing', 'Processing'), ('complete', 'Complete'), ('failed', 'Failed')], default='pending', max_length=20),
        ),
    ]

