import os
import json
import requests
import logging
import gzip
import shutil
from datetime import datetime
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
from openai import OpenAI
from functools import lru_cache
import logging.handlers

class CompressedRotatingFileHandler(logging.handlers.TimedRotatingFileHandler):
    def rotator(self, source, dest):
        # Compress the old log file
        with open(source, 'rb') as f_in:
            with gzip.open(f"{dest}.gz", 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
        # Remove the old uncompressed file
        os.remove(source)

    def rotation_filename(self, default_name):
        """Override the default rotation filename to use .gz extension"""
        return default_name

# Ensure logs directory exists
os.makedirs('logs', exist_ok=True)

# Configure logging
def get_monthly_log_file():
    return f"logs/proceeding_parser_{datetime.now().strftime('%Y_%m')}.log"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - [%(name)s] - %(message)s',
    handlers=[
        CompressedRotatingFileHandler(
            filename=get_monthly_log_file(),
            when='M',  # Monthly rotation
            interval=1,  # Rotate every 1 month
            backupCount=12,  # Keep 12 months of logs
            encoding='utf-8',
            delay=True  # Delay file creation until first log
        ),
        logging.StreamHandler()  # Also keep console output
    ]
)

logger = logging.getLogger(__name__)

# Log startup information
logger.info('Application started - Log file: %s', get_monthly_log_file())

load_dotenv()

app = Flask(__name__)

# Configure CORS
CORS(app, resources={
    r"/api/*": {
        "origins": [
            "http://localhost:3000",
            "http://localhost:5000",
            "http://example.com",
            "https://example.com"
        ],
        "methods": ["GET", "POST"],
        "allow_headers": ["Content-Type"]
    }
})

# Security headers
@app.after_request
def add_security_headers(response):
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    return response

# Add request logging
@app.before_request
def log_request_info():
    # Get the real IP address, considering proxy headers
    ip = request.headers.get('X-Forwarded-For', request.remote_addr)
    if ip:
        ip = ip.split(',')[0].strip()  # Get the first IP if multiple are present
    
    logger.info(
        'Request: %s %s - IP: %s',
        request.method,
        request.url,
        ip
    )
    logger.debug('Headers: %s', dict(request.headers))

@app.after_request
def log_response_info(response):
    # Get the real IP address again for consistency
    ip = request.headers.get('X-Forwarded-For', request.remote_addr)
    if ip:
        ip = ip.split(',')[0].strip()

    logger.info(
        'Response: %s %s - Status: %s - IP: %s',
        request.method,
        request.url,
        response.status,
        ip
    )
    return response

# Add error logging
@app.errorhandler(Exception)
def handle_exception(e):
    logger.error('Unhandled exception: %s', str(e), exc_info=True)
    return jsonify({
        'error': 'An unexpected error occurred',
        'error_type': 'unknown'
    }), 500

@app.route('/api/daily-congressional-record')
def get_congressional_record():
    try:
        volume = request.args.get('volume', '171')
        issue = request.args.get('issue', '1')
        offset = request.args.get('offset', '0')
        limit = request.args.get('limit', '20')
        
        base_url = "https://api.congress.gov/v3"
        api_key = os.getenv('CONGRESS_API_KEY')
        
        if not api_key:
            return jsonify({
                'error': 'API key not configured',
                'error_type': 'configuration'
            }), 500

        record_url = f"{base_url}/daily-congressional-record/{volume}/{issue}/articles"
        params = {
            'api_key': api_key,
            'offset': offset,
            'limit': limit
        }
        
        response = requests.get(record_url, params=params, timeout=10)
        
        if response.status_code == 200:
            return jsonify(response.json())
        elif response.status_code == 404:
            return jsonify({
                'error': f'No records found for Volume {volume}, Issue {issue}',
                'error_type': 'not_found'
            }), 404
        elif response.status_code == 401:
            return jsonify({
                'error': 'Invalid API key',
                'error_type': 'unauthorized'
            }), 401
        elif response.status_code == 429:
            return jsonify({
                'error': 'Rate limit exceeded. Please try again later.',
                'error_type': 'rate_limit'
            }), 429
        else:
            return jsonify({
                'error': f'API request failed with status code: {response.status_code}',
                'error_type': 'api_error'
            }), response.status_code
            
    except requests.Timeout:
        return jsonify({
            'error': 'Request timed out. Please try again.',
            'error_type': 'timeout'
        }), 504
    except requests.ConnectionError:
        return jsonify({
            'error': 'Could not connect to the Congress.gov API.',
            'error_type': 'connection'
        }), 503
    except Exception as e:
        return jsonify({
            'error': f'An unexpected error occurred: {str(e)}',
            'error_type': 'unknown'
        }), 500

@app.route('/api/daily-congressional-record/test')
def test_issue_date():
    try:
        volume = request.args.get('volume', '171')
        issue = request.args.get('issue', '1')
        
        base_url = "https://api.congress.gov/v3"
        api_key = os.getenv('CONGRESS_API_KEY')
        
        if not api_key:
            return jsonify({
                'error': 'API key not configured',
                'error_type': 'configuration'
            }), 500

        # Test both endpoints to see which has date information
        record_url = f"{base_url}/daily-congressional-record/{volume}/{issue}"
        articles_url = f"{base_url}/daily-congressional-record/{volume}/{issue}/articles"
        
        params = {'api_key': api_key}
        
        record_response = requests.get(record_url, params=params, timeout=10)
        articles_response = requests.get(articles_url, params=params, timeout=10)
        
        return jsonify({
            'record_data': record_response.json() if record_response.status_code == 200 else None,
            'articles_data': articles_response.json() if articles_response.status_code == 200 else None
        })
            
    except Exception as e:
        return jsonify({
            'error': f'An unexpected error occurred: {str(e)}',
            'error_type': 'unknown'
        }), 500

@app.route('/api/formatted-text')
def get_formatted_text():
    try:
        url = request.args.get('url')
        if not url:
            return jsonify({
                'error': 'URL parameter is required',
                'error_type': 'validation'
            }), 400

        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            return response.text, 200, {'Content-Type': 'text/plain'}
        else:
            return jsonify({
                'error': f'Failed to fetch formatted text. Status code: {response.status_code}',
                'error_type': 'api_error'
            }), response.status_code

    except requests.Timeout:
        return jsonify({
            'error': 'Request timed out. Please try again.',
            'error_type': 'timeout'
        }), 504
    except requests.ConnectionError:
        return jsonify({
            'error': 'Could not connect to the source server.',
            'error_type': 'connection'
        }), 503
    except Exception as e:
        return jsonify({
            'error': f'An unexpected error occurred: {str(e)}',
            'error_type': 'unknown'
        }), 500

@app.route('/')
def index():
    return render_template('index.html')

# Initialize an LRU cache for analysis results
@lru_cache(maxsize=1000)
def get_cached_analysis(text):
    return perform_5w1h_analysis(text)

def perform_5w1h_analysis(text):
    try:
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            logging.error("OpenAI API key not found in environment variables")
            return "API_KEY_ERROR"

        logging.info(f"API key length: {len(api_key)}")
            
        # Initialize client with no additional configuration
        client = OpenAI()  # This will automatically use OPENAI_API_KEY from environment
        
        logging.info("Attempting to create OpenAI chat completion...")
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "You are a helpful assistant that performs 5W1H analysis (Who, What, When, Where, Why, How) on congressional record text. Provide concise bullet points."},
                {"role": "user", "content": f"Perform a 5W1H analysis on the following text. Keep each point brief and clear:\n\n{text}"}
            ],
            max_tokens=500,
            temperature=0.7
        )
        
        logging.info("OpenAI response received")
        
        if hasattr(response.choices[0].message, 'content'):
            return response.choices[0].message.content
        else:
            logging.error("Unexpected response format from OpenAI API")
            return "RESPONSE_FORMAT_ERROR"
            
    except Exception as e:
        logging.error(f"Detailed error in OpenAI API call: {str(e)}")
        logging.error(f"Error type: {type(e).__name__}")
        return f"API_ERROR: {str(e)}"

@app.route('/api/analyze-text', methods=['POST'])
def analyze_text():
    try:
        text = request.json.get('text')
        if not text:
            return jsonify({
                'error': 'No text provided',
                'error_type': 'validation'
            }), 400

        # Get cached analysis or perform new analysis
        analysis = get_cached_analysis(text)
        
        if analysis is None:
            return jsonify({
                'error': 'Analysis returned None',
                'error_type': 'analysis_error'
            }), 500
        elif analysis.startswith('API_KEY_ERROR'):
            return jsonify({
                'error': 'OpenAI API key configuration error',
                'error_type': 'api_key_error'
            }), 500
        elif analysis.startswith('RESPONSE_FORMAT_ERROR'):
            return jsonify({
                'error': 'Unexpected response format from OpenAI',
                'error_type': 'format_error'
            }), 500
        elif analysis.startswith('API_ERROR'):
            return jsonify({
                'error': analysis,
                'error_type': 'api_error'
            }), 500

        return jsonify({
            'analysis': analysis
        })

    except Exception as e:
        logging.error(f"Detailed error in analyze_text: {str(e)}")
        return jsonify({
            'error': f'An unexpected error occurred: {str(e)}',
            'error_type': 'unknown'
        }), 500

if __name__ == '__main__':
    port = int(os.getenv('PORT', 80))
    app.run(
        host='0.0.0.0',
        port=port,
        debug=False
    )