from flask import Flask, request, jsonify
from flask_cors import CORS
from config import Config
from database import db
from query_processor import QueryProcessor

app = Flask(__name__)
CORS(app)

query_processor = QueryProcessor()

@app.route('/health', methods=['GET'])
def health_check():
    
    try:
        is_connected = db.is_connected()
        
        if is_connected:
            return jsonify({
                'status': 'ok',
                'database': 'connected'
            }), 200
        else:
            return jsonify({
                'status': 'error',
                'database': 'disconnected'
            }), 503
    except Exception as e:
        return jsonify({
            'status': 'error',
            'database': 'error',
            'message': str(e)
        }), 503

@app.route('/query', methods=['POST'])
def query():
    
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'error': 'Invalid request',
                'message': 'Request body must be JSON'
            }), 400
        
        question = data.get('question')
        llm = data.get('llm', 'gemini-2.5-flash')
        
        if not question:
            return jsonify({
                'error': 'Invalid request',
                'message': 'Question is required'
            }), 400
        
        
        result = query_processor.process_query(question, llm)
        
        return jsonify(result), 200
        
    except Exception as e:
        print(f"Query error: {e}")
        return jsonify({
            'error': 'Query processing failed',
            'message': str(e)
        }), 500

@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(500)
def internal_error(e):
    return jsonify({'error': 'Internal server error'}), 500

def main():
    
    print("Connecting to database...")
    if not db.connect():
        print("Failed to connect to database!")
        return
    
    print("Database connected successfully!")
    print(f"Starting server on port {Config.PORT}...")
    
    app.run(
        host='0.0.0.0',
        port=Config.PORT,
        debug=False
    )

if __name__ == '__main__':
    main()
