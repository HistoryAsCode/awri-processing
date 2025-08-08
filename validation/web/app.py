"""
AWRI Validation Web Interface.

Provides web UI for validating OCR results and managing data curation.
"""

import os
from flask import Flask, render_template, jsonify
from flask_cors import CORS
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Create Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')

# Enable CORS
CORS(app)

@app.route('/')
def index():
    """Main validation interface."""
    return jsonify({
        'status': 'running',
        'service': 'AWRI Validation Interface',
        'version': '0.1.0',
        'endpoints': {
            '/': 'This message',
            '/health': 'Health check',
            '/validate': 'Validation interface (coming soon)',
            '/stats': 'Processing statistics (coming soon)'
        }
    })

@app.route('/health')
def health():
    """Health check endpoint."""
    return jsonify({'status': 'healthy'}), 200

@app.route('/validate')
def validate():
    """OCR validation interface."""
    return jsonify({
        'message': 'Validation interface coming soon',
        'status': 'under_construction'
    })

@app.route('/stats')
def stats():
    """Processing statistics."""
    return jsonify({
        'message': 'Statistics dashboard coming soon',
        'status': 'under_construction'
    })

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)