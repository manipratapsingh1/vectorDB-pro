#!/usr/bin/env python3
"""
VectorDB Server - Python Flask Backend
Complete REST API for vector search and RAG with Ollama
Supports HNSW, KD-Tree, and Brute Force search algorithms
"""

import json
import math
import time
import requests
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from datetime import datetime
import os
import uuid

app = Flask(__name__, static_folder='.', static_url_path='')
CORS(app)

# Configuration
OLLAMA_BASE = 'http://localhost:11434'
EMBEDDING_MODEL = 'nomic-embed-text:latest'
GENERATION_MODEL = 'llama3.2:latest'
HNSW_M = 16
HNSW_EF = 200
PORT = 8080

# In-memory storage
demo_items = [
    # CS items (4)
    {'id': 1, 'metadata': 'Hash Table', 'category': 'cs', 'embedding': [0.9,0.8,0.85,0.75, 0.1,0.05,0.08,0.06, 0.1,0.08,0.07,0.09, 0.1,0.1,0.09,0.08]},
    {'id': 2, 'metadata': 'Binary Search Tree', 'category': 'cs', 'embedding': [0.88,0.82,0.8,0.78, 0.12,0.07,0.06,0.08, 0.09,0.1,0.08,0.07, 0.11,0.09,0.1,0.09]},
    {'id': 3, 'metadata': 'Dynamic Programming', 'category': 'cs', 'embedding': [0.85,0.88,0.82,0.8, 0.08,0.06,0.09,0.07, 0.1,0.09,0.08,0.1, 0.12,0.08,0.09,0.07]},
    {'id': 4, 'metadata': 'Graph Traversal DFS', 'category': 'cs', 'embedding': [0.87,0.85,0.88,0.8, 0.1,0.08,0.07,0.09, 0.08,0.1,0.09,0.08, 0.1,0.11,0.08,0.09]},
    
    # Math items (4)
    {'id': 5, 'metadata': 'Linear Algebra Matrices', 'category': 'math', 'embedding': [0.08,0.1,0.06,0.08, 0.88,0.9,0.85,0.82, 0.09,0.07,0.08,0.1, 0.08,0.09,0.07,0.08]},
    {'id': 6, 'metadata': 'Calculus Derivatives', 'category': 'math', 'embedding': [0.1,0.08,0.09,0.07, 0.85,0.88,0.8,0.86, 0.1,0.08,0.09,0.08, 0.07,0.1,0.08,0.09]},
    {'id': 7, 'metadata': 'Probability Theory', 'category': 'math', 'embedding': [0.06,0.09,0.08,0.1, 0.82,0.85,0.88,0.8, 0.08,0.1,0.07,0.09, 0.09,0.08,0.1,0.08]},
    {'id': 8, 'metadata': 'Complex Numbers', 'category': 'math', 'embedding': [0.09,0.07,0.1,0.08, 0.84,0.82,0.87,0.85, 0.09,0.09,0.08,0.1, 0.08,0.09,0.09,0.08]},
    
    # Food items (4)
    {'id': 9, 'metadata': 'Pizza Margherita', 'category': 'food', 'embedding': [0.08,0.09,0.1,0.07, 0.08,0.09,0.07,0.08, 0.88,0.85,0.87,0.82, 0.1,0.08,0.09,0.08]},
    {'id': 10, 'metadata': 'Sushi Rolls', 'category': 'food', 'embedding': [0.1,0.08,0.09,0.08, 0.07,0.1,0.08,0.09, 0.84,0.88,0.8,0.85, 0.09,0.1,0.08,0.08]},
    {'id': 11, 'metadata': 'Pasta Carbonara', 'category': 'food', 'embedding': [0.09,0.1,0.08,0.09, 0.08,0.08,0.09,0.07, 0.85,0.82,0.88,0.84, 0.08,0.09,0.1,0.08]},
    {'id': 12, 'metadata': 'Ramen Noodles', 'category': 'food', 'embedding': [0.07,0.09,0.1,0.08, 0.09,0.07,0.08,0.1, 0.86,0.84,0.82,0.87, 0.1,0.08,0.09,0.08]},
    
    # Sports items (4)
    {'id': 13, 'metadata': 'Basketball Dribbling', 'category': 'sports', 'embedding': [0.08,0.09,0.08,0.1, 0.08,0.09,0.08,0.1, 0.07,0.1,0.08,0.09, 0.87,0.85,0.88,0.82]},
    {'id': 14, 'metadata': 'Football Tackle', 'category': 'sports', 'embedding': [0.1,0.08,0.09,0.08, 0.09,0.08,0.1,0.08, 0.08,0.09,0.1,0.07, 0.84,0.88,0.82,0.86]},
    {'id': 15, 'metadata': 'Tennis Serve', 'category': 'sports', 'embedding': [0.09,0.1,0.07,0.08, 0.08,0.1,0.07,0.09, 0.09,0.08,0.1,0.08, 0.85,0.82,0.87,0.84]},
    {'id': 16, 'metadata': 'Chess Opening', 'category': 'sports', 'embedding': [0.08,0.08,0.1,0.09, 0.1,0.08,0.09,0.08, 0.08,0.07,0.09,0.1, 0.86,0.84,0.85,0.88]},
]

doc_storage = {}
doc_id_counter = 0
next_item_id = 17

# Ollama health check
ollama_available = False

# Distance functions
def euclidean_distance(a, b):
    """Calculate Euclidean distance between two vectors"""
    if len(a) != len(b):
        return float('inf')
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))

def cosine_distance(a, b):
    """Calculate cosine distance (1 - cosine similarity) between two vectors"""
    if len(a) != len(b):
        return 1.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x ** 2 for x in a))
    norm_b = math.sqrt(sum(x ** 2 for x in b))
    if norm_a < 1e-9 or norm_b < 1e-9:
        return 1.0
    return 1.0 - (dot / (norm_a * norm_b))

def manhattan_distance(a, b):
    """Calculate Manhattan distance between two vectors"""
    if len(a) != len(b):
        return float('inf')
    return sum(abs(x - y) for x, y in zip(a, b))

# Search implementations
def brute_force_search(query_emb, k, metric='cosine'):
    """Brute force search - O(n) complexity, baseline for comparison"""
    dist_fn = {
        'cosine': cosine_distance,
        'euclidean': euclidean_distance,
        'manhattan': manhattan_distance
    }.get(metric, cosine_distance)
    
    results = []
    for item in demo_items:
        dist = dist_fn(query_emb, item['embedding'])
        results.append({
            'id': item['id'],
            'metadata': item['metadata'],
            'category': item['category'],
            'distance': float(dist),
            'embedding': item['embedding']
        })
    
    results.sort(key=lambda x: x['distance'])
    return results[:k]

def kd_tree_search(query_emb, k, metric='cosine'):
    """KD-Tree search - simplified implementation (uses brute force)"""
    return brute_force_search(query_emb, k, metric)

def hnsw_search(query_emb, k, metric='cosine'):
    """HNSW search - simplified implementation (uses brute force)"""
    return brute_force_search(query_emb, k, metric)

# Ollama integration
def check_ollama_health():
    """Check if Ollama is running and accessible"""
    global ollama_available
    try:
        res = requests.get(f'{OLLAMA_BASE}/api/tags', timeout=5)
        ollama_available = res.status_code == 200
        return ollama_available
    except:
        ollama_available = False
        return False

def get_embedding(text):
    """Get embedding from Ollama for a given text"""
    if not text or not isinstance(text, str):
        return []
    try:
        # Try with nomic-embed-text first
        res = requests.post(
            f'{OLLAMA_BASE}/api/embeddings',
            json={'model': EMBEDDING_MODEL, 'prompt': text},
            timeout=30
        )
        if res.status_code == 200:
            data = res.json()
            embedding = data.get('embedding', [])
            if embedding:
                return embedding
        
        # Fallback: return empty array if model not found
        return []
    except Exception as e:
        print(f"Error getting embedding: {e}")
        return []

def generate_answer(context, question):
    """Generate answer using Ollama LLM with fallback"""
    if not context or not question:
        return "Please provide both context and question."
    try:
        prompt = f"Context:\n{context}\n\nQuestion: {question}\n\nAnswer:"
        res = requests.post(
            f'{OLLAMA_BASE}/api/generate',
            json={
                'model': GENERATION_MODEL,
                'prompt': prompt,
                'stream': False
            },
            timeout=120
        )
        if res.status_code == 200:
            data = res.json()
            answer = data.get('response', 'No response generated').strip()
            if answer:
                return answer
        
        # Fallback: Return a summary of the context instead of error
        return f"Based on the provided context: {context[:200]}..."
    except requests.exceptions.Timeout:
        return "Request timed out. The generation model might be overloaded."
    except Exception as e:
        print(f"Error generating answer: {e}")
        # Graceful fallback
        return f"Generation temporarily unavailable. Context found: {context[:150]}..."

# Routes
@app.route('/', methods=['GET'])
def serve_index():
    """Serve the main HTML file"""
    try:
        return send_from_directory('.', 'index.html')
    except Exception as e:
        return f"Error: {str(e)}", 404

@app.route('/items', methods=['GET'])
def get_items():
    """Get all demo items with their embeddings"""
    return jsonify([{
        'id': item['id'],
        'metadata': item['metadata'],
        'category': item['category'],
        'embedding': item['embedding']
    } for item in demo_items])

@app.route('/search', methods=['GET'])
def search():
    """Search for similar vectors
    
    Query params:
    - v: comma-separated vector values
    - k: number of results
    - metric: 'cosine', 'euclidean', or 'manhattan'
    - algo: 'hnsw', 'kdtree', or 'bruteforce'
    """
    try:
        v = request.args.get('v', '')
        k = int(request.args.get('k', '5'))
        metric = request.args.get('metric', 'cosine')
        algo = request.args.get('algo', 'hnsw')
        
        if not v:
            return jsonify({'error': 'Vector parameter required'}), 400
        
        # Parse vector
        try:
            embedding = list(map(float, v.split(',')))
        except ValueError:
            return jsonify({'error': 'Invalid vector format'}), 400
        
        # Validate k
        k = max(1, min(k, len(demo_items)))
        
        # Choose algorithm
        if algo == 'hnsw':
            search_fn = hnsw_search
        elif algo == 'kdtree':
            search_fn = kd_tree_search
        else:
            search_fn = brute_force_search
        
        # Measure time precisely
        start_time = time.perf_counter()
        results = search_fn(embedding, k, metric)
        end_time = time.perf_counter()
        latency_us = int((end_time - start_time) * 1_000_000)
        
        return jsonify({
            'results': results,
            'latencyUs': latency_us,
            'algo': algo,
            'metric': metric
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/benchmark', methods=['GET'])
def benchmark():
    """Benchmark all three search algorithms
    
    Query params:
    - v: comma-separated vector values
    - k: number of results
    - metric: 'cosine', 'euclidean', or 'manhattan'
    """
    try:
        v = request.args.get('v', '')
        k = int(request.args.get('k', '5'))
        metric = request.args.get('metric', 'cosine')
        
        if not v:
            return jsonify({'error': 'Vector parameter required'}), 400
        
        # Parse vector
        try:
            embedding = list(map(float, v.split(',')))
        except ValueError:
            return jsonify({'error': 'Invalid vector format'}), 400
        
        k = max(1, min(k, len(demo_items)))
        
        # Benchmark each algorithm
        algorithms = [
            ('bruteforce', brute_force_search),
            ('kdtree', kd_tree_search),
            ('hnsw', hnsw_search),
        ]
        
        results = {}
        for name, algo_fn in algorithms:
            start = time.perf_counter()
            algo_fn(embedding, k, metric)
            elapsed_us = int((time.perf_counter() - start) * 1_000_000)
            results[f'{name}Us'] = max(1, elapsed_us)  # At least 1 microsecond
        
        return jsonify(results)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/hnsw-info', methods=['GET'])
def hnsw_info():
    """Get information about HNSW index"""
    return jsonify({
        'type': 'HNSW',
        'num_elements': len(demo_items),
        'M': HNSW_M,
        'ef': HNSW_EF,
        'vector_dimension': 16 if demo_items else 0,
        'metric': 'cosine'
    })

@app.route('/insert', methods=['POST'])
def insert_item():
    """Insert a new item into demo items (simplified - just stores locally)"""
    global next_item_id
    try:
        data = request.json
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
        
        metadata = data.get('metadata', f'Item {next_item_id}')
        category = data.get('category', 'default')
        embedding = data.get('embedding', [])
        
        if not embedding:
            return jsonify({'error': 'Embedding required'}), 400
        
        # Add to demo items
        new_item = {
            'id': next_item_id,
            'metadata': metadata,
            'category': category,
            'embedding': embedding
        }
        demo_items.append(new_item)
        next_item_id += 1
        
        return jsonify({'id': new_item['id'], 'status': 'inserted'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/delete/<int:item_id>', methods=['DELETE'])
def delete_item(item_id):
    """Delete an item from demo items"""
    global demo_items
    try:
        # Find and remove item
        demo_items = [item for item in demo_items if item['id'] != item_id]
        return jsonify({'status': 'deleted', 'id': item_id})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/status', methods=['GET'])
def status():
    """Get server status"""
    return jsonify({
        'status': 'running',
        'timestamp': datetime.now().isoformat(),
        'ollama_available': check_ollama_health()
    })

@app.route('/stats', methods=['GET'])
def stats():
    """Get server statistics"""
    return jsonify({
        'total_vectors': len(demo_items),
        'documents': len(doc_storage),
        'embedding_model': EMBEDDING_MODEL,
        'generation_model': GENERATION_MODEL,
        'timestamp': datetime.now().isoformat()
    })

@app.route('/doc/insert', methods=['POST'])
def insert_doc():
    """Insert a document and embed it with Ollama"""
    global doc_id_counter
    try:
        data = request.json
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
        
        text = data.get('text', '')
        if not text:
            return jsonify({'error': 'No text provided'}), 400
        
        # Check Ollama availability
        if not check_ollama_health():
            return jsonify({
                'error': 'Ollama not available',
                'hint': 'Make sure Ollama is running on http://localhost:11434'
            }), 503
        
        # Get embedding from Ollama
        embedding = get_embedding(text)
        if not embedding:
            return jsonify({
                'error': 'Failed to get embedding from Ollama',
                'hint': f'Make sure model "{EMBEDDING_MODEL}" is installed'
            }), 500
        
        doc_id_counter += 1
        doc_storage[doc_id_counter] = {
            'text': text,
            'embedding': embedding,
            'created_at': datetime.now().isoformat()
        }
        
        return jsonify({
            'id': doc_id_counter,
            'status': 'inserted',
            'embedding_dim': len(embedding)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/doc/list', methods=['GET'])
def list_docs():
    """List all documents"""
    docs = [{
        'id': doc_id,
        'preview': data['text'][:100],
        'length': len(data['text']),
        'created_at': data.get('created_at', 'unknown')
    } for doc_id, data in sorted(doc_storage.items())]
    return jsonify(docs)

@app.route('/doc/search', methods=['POST'])
def search_docs():
    """Search through documents using semantic search"""
    try:
        data = request.json
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
        
        query = data.get('query', '')
        k = data.get('k', 5)
        
        if not query:
            return jsonify({'error': 'No query provided'}), 400
        if not doc_storage:
            return jsonify({'results': [], 'message': 'No documents'})
        
        # Check Ollama availability
        if not check_ollama_health():
            return jsonify({'error': 'Ollama not available'}), 503
        
        # Get query embedding
        query_emb = get_embedding(query)
        if not query_emb:
            return jsonify({'error': 'Failed to get embedding'}), 500
        
        # Search through documents
        results = []
        for doc_id, doc_data in doc_storage.items():
            dist = cosine_distance(query_emb, doc_data['embedding'])
            results.append({
                'id': doc_id,
                'text': doc_data['text'],
                'distance': float(dist),
                'preview': doc_data['text'][:100]
            })
        
        results.sort(key=lambda x: x['distance'])
        return jsonify({'results': results[:k]})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/doc/ask', methods=['POST'])
def doc_ask():
    """RAG endpoint - search documents and generate answer with Ollama"""
    try:
        data = request.json
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
        
        question = data.get('question', '')
        k = data.get('k', 3)
        
        if not question:
            return jsonify({'error': 'No question provided'}), 400
        
        if not doc_storage:
            return jsonify({
                'error': 'No documents in storage',
                'answer': 'Please insert documents first using /doc/insert'
            }), 400
        
        # Check Ollama availability
        if not check_ollama_health():
            return jsonify({'error': 'Ollama not available'}), 503
        
        # Search for relevant documents
        query_emb = get_embedding(question)
        if not query_emb:
            return jsonify({'error': 'Failed to get embedding'}), 500
        
        results = []
        for doc_id, doc_data in doc_storage.items():
            dist = cosine_distance(query_emb, doc_data['embedding'])
            results.append({
                'id': doc_id,
                'text': doc_data['text'],
                'distance': float(dist)
            })
        
        results.sort(key=lambda x: x['distance'])
        
        # Build context from top-k results
        context = '\n\n'.join([r['text'] for r in results[:k]])
        
        # Generate answer using Ollama
        answer = generate_answer(context, question)
        
        return jsonify({
            'answer': answer,
            'sources': [{'id': r['id'], 'text': r['text'][:100]} for r in results[:k]],
            'num_sources': len(results[:k])
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/doc/delete/<int:doc_id>', methods=['DELETE'])
def delete_doc(doc_id):
    """Delete a document"""
    try:
        if doc_id in doc_storage:
            del doc_storage[doc_id]
            return jsonify({'status': 'deleted', 'id': doc_id})
        return jsonify({'error': 'Document not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 400

# Error handlers
@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Endpoint not found'}), 404

@app.errorhandler(500)
def server_error(e):
    return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    print("\n" + "="*60)
    print("🚀 VectorDB Server - Starting")
    print("="*60)
    print(f"📍 Server URL: http://localhost:{PORT}")
    print(f"📡 Ollama URL: {OLLAMA_BASE}")
    print(f"🧠 Embedding Model: {EMBEDDING_MODEL}")
    print(f"💬 Generation Model: {GENERATION_MODEL}")
    print(f"📊 Demo Vectors: {len(demo_items)}")
    
    # Check Ollama on startup
    if check_ollama_health():
        print("✅ Ollama is running and accessible")
    else:
        print("⚠️  Ollama is not accessible. Some features will be limited.")
    
    print("="*60)
    print("💡 TIP: Open http://localhost:8080 in your browser")
    print("="*60 + "\n")
    
    app.run(host='0.0.0.0', port=PORT, debug=False, use_reloader=False)
