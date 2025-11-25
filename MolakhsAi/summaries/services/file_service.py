import logging

logger = logging.getLogger(__name__)

class FileService:
    @staticmethod
    def validate_file(file_obj):
        """
        Validates file size and extension.
        In a real production env, use python-magic to check MIME types.
        """
        # 10MB limit
        MAX_SIZE = 10 * 1024 * 1024 
        if file_obj.size > MAX_SIZE:
            raise ValueError("File too large. Maximum size is 10MB.")
        
        allowed_extensions = ['pdf', 'docx', 'txt']
        ext = file_obj.name.split('.')[-1].lower()
        if ext not in allowed_extensions:
            raise ValueError(f"Unsupported file extension: {ext}")
        
        return True

    @staticmethod
    def get_file_content(file_path):
        """Reads file content safely."""
        try:
            with open(file_path, 'rb') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Error reading file {file_path}: {e}")
            raise

