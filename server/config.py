import os

class Config:
    # Security
    AUTH_TOKEN = "MY_SECRET_PASSWORD_123"
    SECRET_KEY = os.urandom(24)
    
    # Server Settings
    HOST = '127.0.0.1'
    PORT = 46759
    
    # Paths
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'server_files')
    CLIENTS_DB = os.path.join(BASE_DIR, 'clients.json')
    LOGS_DIR = os.path.join(BASE_DIR, 'logs')
    
    CLIENTS_DB = os.path.join(BASE_DIR, 'c2_database.db')
    
    @staticmethod
    def init_dirs():
        """Creates necessary directories if they don't exist."""
        for path in [Config.UPLOAD_FOLDER, Config.LOGS_DIR]:
            if not os.path.exists(path):
                os.makedirs(path)