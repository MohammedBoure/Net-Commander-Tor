import os
from werkzeug.utils import secure_filename

class FileManager:
    """
    Handles File I/O operations safely.
    """
    def __init__(self, upload_folder):
        self.upload_folder = upload_folder

    def save_upload(self, file_obj):
        if not file_obj or file_obj.filename == '':
            return False, "No file selected"
        
        filename = secure_filename(file_obj.filename)
        save_path = os.path.join(self.upload_folder, filename)
        try:
            file_obj.save(save_path)
            return True, "Uploaded successfully"
        except Exception as e:
            return False, str(e)