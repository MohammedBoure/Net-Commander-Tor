from functools import wraps
from flask import request, jsonify
from .config import Config

def require_auth(f):
    """
    Decorator to protect API endpoints using X-Auth-Token.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        # Allow OPTIONS for CORS preflight
        if request.method == 'OPTIONS':
            return jsonify({"status": "ok"}), 200

        # Check Token
        token = request.headers.get('X-Auth-Token') or request.args.get('token')
        
        if token == Config.AUTH_TOKEN:
            return f(*args, **kwargs)
        
        return jsonify({"error": "Unauthorized: Invalid Token"}), 401
    return decorated