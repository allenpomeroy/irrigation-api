#!/usr/bin/env python3
#
# irrigation-api.py
#
# v1.0 2025/10/20
# - initial rough version
#

"""
Irrigation REST API Server with Token Authentication and HTTPS
Debian Bookworm (12) compatible
"""

from flask import Flask, request, jsonify
import subprocess
import json
import os
import sys
from functools import wraps

app = Flask(__name__)

# Configuration
API_TOKEN = os.environ.get('IRRIGATION_API_TOKEN', 'your-secret-token-change-me')
IRRIGATION_SCRIPT = '/opt/garden/bin/irrigation.py'
VALID_RELAYS = ['farbed', 'nearbed', 'mag', 'plants', 'valve5', 'pump1', 'pump2', 'all']
VALID_ACTIONS = ['on', 'off', 'status']
CERTFILE = '/opt/garden/irrigation-api/server.crt'
KEYFILE  = '/opt/garden/irrigation-api/server.key'

def require_token(f):
    """Decorator to require token authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = request.headers.get('Authorization')
        
        if not token:
            print(f"[{request.method}] {request.url} - 401", flush=True)
            return jsonify({
                'error': 'No authorization token provided'
            }), 401
        
        # Support both "Bearer <token>" and plain token
        if token.startswith('Bearer '):
            token = token[7:]
        
        if token != API_TOKEN:
            print(f"[{request.method}] {request.url} - 403", flush=True)
            return jsonify({
                'error': 'Invalid authorization token'
            }), 403
        
        return f(*args, **kwargs)
    
    return decorated_function

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint (no auth required)"""
    print(f"[{request.method}] {request.url} - 200", flush=True)
    return jsonify({
        'status': 'ok', 
        'service': 'irrigation-api'
    }), 200

@app.route('/irrigation', methods=['POST'])
@require_token
def control_irrigation():
    """
    Control irrigation system
    Expected JSON: {"relay": "farbed", "action": "on"}
    """
    status_code = 200
    try:
        data = request.get_json()
        
        if not data:
            status_code = 400
            print(f"[{request.method}] {request.url} - {status_code}", flush=True)
            return jsonify({
                'error': 'No JSON data provided'
            }), status_code
        
        relay = data.get('relay')
        action = data.get('action')
        
        # Validate inputs
        if not relay or not action:
            status_code = 400
            print(f"[{request.method}] {request.url} - {status_code}", flush=True)
            return jsonify({
                'error': 'Missing required fields: relay and action'
            }), status_code
        
        if relay not in VALID_RELAYS:
            status_code = 400
            print(f"[{request.method}] {request.url} - {status_code}", flush=True)
            return jsonify({
                'error': f'Invalid relay: {relay}',
                'valid_relays': VALID_RELAYS
            }), status_code
        
        if action not in VALID_ACTIONS:
            status_code = 400
            print(f"[{request.method}] {request.url} - {status_code}", flush=True)
            return jsonify({
                'error': f'Invalid action: {action}',
                'valid_actions': VALID_ACTIONS
            }), status_code
        
        # Execute irrigation.py script
        cmd = [IRRIGATION_SCRIPT, '-r', relay, '-a', action]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        # Try to parse the output as JSON
        try:
            output_json = json.loads(result.stdout)
            # Add URI to response
            status_code = 200
            print(f"[{request.method}] {request.url} - {status_code}", flush=True)
            return jsonify(output_json), status_code
        except json.JSONDecodeError:
            # If not JSON, return as plain text
            if result.returncode == 0:
                status_code = 200
                print(f"[{request.method}] {request.url} - {status_code}", flush=True)
                return jsonify({
                    'success': True,
                    'output': result.stdout.strip(),
                    'relay': relay,
                    'action': action
                }), status_code
            else:
                status_code = 500
                print(f"[{request.method}] {request.url} - {status_code}", flush=True)
                return jsonify({
                    'error': 'Script execution failed',
                    'stderr': result.stderr.strip(),
                    'stdout': result.stdout.strip(),
                    'returncode': result.returncode
                }), status_code
                
    except subprocess.TimeoutExpired:
        status_code = 504
        print(f"[{request.method}] {request.url} - {status_code}", flush=True)
        return jsonify({
            'error': 'Script execution timed out'
        }), status_code
    except Exception as e:
        status_code = 500
        print(f"[{request.method}] {request.url} - {status_code}", flush=True)
        return jsonify({
            'error': f'Internal server error: {str(e)}'
        }), status_code

@app.errorhandler(404)
def not_found(e):
    print(f"[{request.method}] {request.url} - 404", flush=True)
    return jsonify({
        'error': 'Endpoint not found'
    }), 404

@app.errorhandler(500)
def internal_error(e):
    print(f"[{request.method}] {request.url} - 500", flush=True)
    return jsonify({
        'error': 'Internal server error'
    }), 500

if __name__ == '__main__':
    # Check if irrigation.py exists
    if not os.path.exists(IRRIGATION_SCRIPT):
        print(f"ERROR: {IRRIGATION_SCRIPT} not found!", file=sys.stderr)
        print("Please ensure irrigation.py is in the same directory as this script.", file=sys.stderr)
        sys.exit(1)
    
    # Check if token is still default
    if API_TOKEN == 'your-secret-token-change-me':
        print("WARNING: Using default API token! Set IRRIGATION_API_TOKEN environment variable.", file=sys.stderr)
    
    # SSL context with self-signed certificate
    import ssl
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    
    # Check if cert files exist, if not provide instructions
    if not os.path.exists(CERTFILE) or not os.path.exists(KEYFILE):
        print("ERROR: SSL certificate files not found!", file=sys.stderr)
        print("\nGenerate self-signed certificate with:", file=sys.stderr)
        print("  openssl req -x509 -newkey rsa:4096 -nodes -out server.crt -keyout server.key -days 365", file=sys.stderr)
        sys.exit(1)
    
    context.load_cert_chain(CERTFILE, KEYFILE)
    # Disable certificate verification (self-signed)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    
    print("=" * 60)
    print("Irrigation API Server Starting")
    print("=" * 60)
    print(f"Script location: {IRRIGATION_SCRIPT}")
    print(f"API Token: {'SET' if API_TOKEN != 'your-secret-token-change-me' else 'DEFAULT (CHANGE ME!)'}")
    print(f"HTTPS enabled with self-signed certificate")
    print(f"Listening on: https://0.0.0.0:5000")
    print("=" * 60)
    print("\nEndpoints:")
    print("  GET  /health      - Health check (no auth)")
    print("  POST /irrigation  - Control irrigation (requires auth)")
    print("\nExample usage:")
    print('  curl -k -H "Authorization: Bearer YOUR-TOKEN" \\')
    print('       -H "Content-Type: application/json" \\')
    print('       -d \'{"relay": "farbed", "action": "on"}\' \\')
    print('       https://localhost:5000/irrigation')
    print("=" * 60)
    
    app.run(
        host='0.0.0.0',
        port=5000,
        ssl_context=context,
        debug=False
    )
