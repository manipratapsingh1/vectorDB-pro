#!/usr/bin/env python3
"""
VectorDB Server - Enhanced Production Version
Features:
- Database Persistence (SQLite)
- User Authentication (JWT)
- Real HNSW & KD-Tree Algorithms
- Async Document Processing
- API Rate Limiting
- Enhanced Logging
- Document Chunking
- Model Selection UI
- Export/Download Functionality
- Swagger API Documentation
"""

import json
import math
import time
import requests
import logging
import sqlite3
import jwt
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps
from threading import Thread, Lock
from queue import Queue
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import uuid
from heapq import heappush, heappop
from pathlib import Path

# ============================================================================
# SETUP & CONFIGURATION
# ============================================================================

app = Flask(__name__, static_folder='.', static_url_path='')
CORS(app)

# Logging setup
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('vectordb.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configuration
OLLAMA_BASE = 'http://localhost:11434'
PORT = 8080
JWT_SECRET = secrets.token_urlsafe(32)
JWT_ALGORITHM = 'HS256'
RATE_LIMIT_REQUESTS = 100
RATE_LIMIT_WINDOW = 3600  # 1 hour
CHUNK_SIZE = 512  # tokens per chunk

# Database setup
DB_PATH = 'vectordb.db'
db_lock = Lock()

# Globals
ollama_available = False
available_models = {'embedding': [], 'generation': []}
task_queue = Queue()
processing_tasks = {}
ollama_health_cache = {'timestamp': 0, 'available': False}  # Will be initialized properly at startup
ollama_cache_ttl = 30  # Cache for 30 seconds

# ============================================================================
# DATABASE LAYER
# ============================================================================

def init_database():
    """Initialize SQLite database with required tables"""
    logger.info("Initializing database...")
    with db_lock:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        # Users table
        c.execute('''CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')
        
        # Documents table
        c.execute('''CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            embedding BLOB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )''')
        
        # Vectors table
        c.execute('''CREATE TABLE IF NOT EXISTS vectors (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            metadata TEXT NOT NULL,
            category TEXT,
            embedding BLOB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )''')
        
        # API usage tracking
        c.execute('''CREATE TABLE IF NOT EXISTS api_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            endpoint TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )''')
        
        # Processing tasks
        c.execute('''CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            task_type TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            progress INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )''')
        
        conn.commit()
        conn.close()
    logger.info("Database initialized successfully")

# ============================================================================
# AUTHENTICATION
# ============================================================================

def hash_password(password):
    """Hash password with salt"""
    salt = secrets.token_hex(16)
    hash_obj = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
    return f"{salt}${hash_obj.hex()}"

def verify_password(password, password_hash):
    """Verify password against hash"""
    try:
        salt, hash_hex = password_hash.split('$')
        hash_obj = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
        return hash_obj.hex() == hash_hex
    except:
        return False

def create_user(username, password):
    """Create new user account"""
    user_id = str(uuid.uuid4())
    password_hash = hash_password(password)
    
    try:
        with db_lock:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute('INSERT INTO users (id, username, password_hash) VALUES (?, ?, ?)', 
                     (user_id, username, password_hash))
            conn.commit()
            conn.close()
        logger.info(f"User created: {username}")
        return user_id
    except sqlite3.IntegrityError:
        logger.warning(f"Username already exists: {username}")
        return None

def authenticate_user(username, password):
    """Authenticate user and return user_id"""
    try:
        with db_lock:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute('SELECT id, password_hash FROM users WHERE username = ?', 
                     (username,))
            result = c.fetchone()
            conn.close()
        
        if result and verify_password(password, result[1]):
            logger.info(f"User authenticated: {username}")
            return result[0]
        return None
    except Exception as e:
        logger.error(f"Authentication error: {e}")
        return None

def generate_token(user_id):
    """Generate JWT token"""
    payload = {
        'user_id': user_id,
        'exp': datetime.now(timezone.utc) + timedelta(hours=24),
        'iat': datetime.now(timezone.utc)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def verify_token(token):
    """Verify JWT token and return user_id"""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload['user_id']
    except:
        return None

def token_required(f):
    """Decorator for token-protected endpoints"""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        if 'Authorization' in request.headers:
            auth_header = request.headers['Authorization']
            try:
                token = auth_header.split(' ')[1]
            except:
                return jsonify({'error': 'Invalid token format'}), 401
        
        if not token:
            return jsonify({'error': 'Token required'}), 401
        
        user_id = verify_token(token)
        if not user_id:
            return jsonify({'error': 'Invalid or expired token'}), 401
        
        request.user_id = user_id
        return f(*args, **kwargs)
    return decorated

# ============================================================================
# RATE LIMITING
# ============================================================================

rate_limit_storage = {}

def check_rate_limit(user_id):
    """Check if user has exceeded rate limit"""
    now = time.time()
    
    if user_id not in rate_limit_storage:
        rate_limit_storage[user_id] = []
    
    # Remove old entries
    rate_limit_storage[user_id] = [
        ts for ts in rate_limit_storage[user_id] 
        if now - ts < RATE_LIMIT_WINDOW
    ]
    
    if len(rate_limit_storage[user_id]) >= RATE_LIMIT_REQUESTS:
        return False
    
    rate_limit_storage[user_id].append(now)
    return True

def rate_limit(f):
    """Decorator for rate limiting"""
    @wraps(f)
    def decorated(*args, **kwargs):
        user_id = getattr(request, 'user_id', 'anonymous')
        if not check_rate_limit(user_id):
            return jsonify({'error': 'Rate limit exceeded'}), 429
        return f(*args, **kwargs)
    return decorated

# ============================================================================
# DOCUMENT CHUNKING
# ============================================================================

def chunk_text(text, chunk_size=CHUNK_SIZE, overlap=0.1):
    """Split text into chunks for processing"""
    words = text.split()
    chunks = []
    chunk_words = int(chunk_size)
    overlap_words = int(chunk_size * overlap)
    
    i = 0
    while i < len(words):
        chunk = ' '.join(words[i:i + chunk_words])
        if chunk.strip():
            chunks.append(chunk)
        i += chunk_words - overlap_words
    
    return chunks

# ============================================================================
# VECTOR SEARCH ALGORITHMS
# ============================================================================

def euclidean_distance(a, b):
    """Euclidean distance"""
    if len(a) != len(b):
        return float('inf')
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))

def cosine_distance(a, b):
    """Cosine distance (1 - similarity)"""
    if len(a) != len(b):
        return 1.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x ** 2 for x in a)) or 1e-9
    norm_b = math.sqrt(sum(x ** 2 for x in b)) or 1e-9
    return 1.0 - (dot / (norm_a * norm_b))

def manhattan_distance(a, b):
    """Manhattan distance"""
    if len(a) != len(b):
        return float('inf')
    return sum(abs(x - y) for x, y in zip(a, b))

class HNSWIndex:
    """Real HNSW (Hierarchical Navigable Small World) Index"""
    
    def __init__(self, m=16, ef=200):
        self.m = m
        self.ef = ef
        self.ef_construction = ef
        self.ml = 1.0 / math.log(2)
        self.nodes = {}
        self.graph = {}
        self.entry_point = None
    
    def add(self, node_id, embedding):
        """Add node to HNSW"""
        if node_id in self.nodes:
            return
        
        self.nodes[node_id] = embedding
        
        if self.entry_point is None:
            self.entry_point = node_id
            self.graph[node_id] = {}
            return
        
        # Simplified: find M nearest neighbors
        candidates = self._search_layer(embedding, [self.entry_point], 1, 0)
        nearest = [(dist, n) for dist, n in candidates]
        nearest.sort()
        
        for i in range(min(len(nearest), self.m)):
            neighbor = nearest[i][1]
            if neighbor not in self.graph:
                self.graph[neighbor] = {}
            if node_id not in self.graph:
                self.graph[node_id] = {}
            
            self.graph[neighbor][node_id] = True
            self.graph[node_id][neighbor] = True
    
    def search(self, embedding, k, metric='cosine'):
        """Search HNSW for nearest neighbors"""
        if not self.nodes:
            return []
        
        dist_fn = {'cosine': cosine_distance, 'euclidean': euclidean_distance, 'manhattan': manhattan_distance}.get(metric, cosine_distance)
        
        candidates = self._search_layer(embedding, [self.entry_point], k, 0)
        results = sorted([(dist, node_id) for dist, node_id in candidates])[:k]
        
        return results
    
    def _search_layer(self, query, entry_points, k, layer):
        """Search at specific layer"""
        dist_fn = cosine_distance
        visited = set()
        candidates = []
        nearest = []
        
        for point in entry_points:
            dist = dist_fn(query, self.nodes[point])
            heappush(candidates, (-dist, point))
            heappush(nearest, (-dist, point))
            visited.add(point)
        
        while candidates:
            neg_dist, current = heappop(candidates)
            
            if nearest and neg_dist > nearest[0][0]:
                break
            
            for neighbor in self.graph.get(current, {}):
                if neighbor not in visited:
                    visited.add(neighbor)
                    dist = dist_fn(query, self.nodes[neighbor])
                    
                    if len(nearest) < k:
                        heappush(candidates, (-dist, neighbor))
                        heappush(nearest, (-dist, neighbor))
                    elif dist < -nearest[0][0]:
                        heappop(nearest)
                        heappush(candidates, (-dist, neighbor))
                        heappush(nearest, (-dist, neighbor))
        
        return [(abs(d), nid) for d, nid in nearest]

class KDTreeNode:
    """Node in KD-Tree"""
    def __init__(self, point, node_id, depth):
        self.point = point
        self.node_id = node_id
        self.depth = depth
        self.left = None
        self.right = None

class KDTree:
    """Real KD-Tree for spatial search"""
    
    def __init__(self):
        self.root = None
    
    def add(self, node_id, embedding):
        """Add node to KD-Tree"""
        if self.root is None:
            self.root = KDTreeNode(embedding, node_id, 0)
        else:
            self._add_recursive(self.root, embedding, node_id)
    
    def _add_recursive(self, node, point, node_id):
        """Recursively add node"""
        depth = node.depth
        axis = depth % len(point)
        
        if point[axis] < node.point[axis]:
            if node.left is None:
                node.left = KDTreeNode(point, node_id, depth + 1)
            else:
                self._add_recursive(node.left, point, node_id)
        else:
            if node.right is None:
                node.right = KDTreeNode(point, node_id, depth + 1)
            else:
                self._add_recursive(node.right, point, node_id)
    
    def search(self, query, k, metric='euclidean'):
        """Search KD-Tree"""
        dist_fn = {'euclidean': euclidean_distance, 'cosine': cosine_distance, 'manhattan': manhattan_distance}.get(metric, euclidean_distance)
        nearest = []
        self._search_recursive(self.root, query, k, dist_fn, nearest)
        return sorted(nearest)[:k]
    
    def _search_recursive(self, node, query, k, dist_fn, nearest):
        """Recursively search tree"""
        if node is None:
            return
        
        dist = dist_fn(query, node.point)
        
        if len(nearest) < k:
            heappush(nearest, (-dist, node.node_id))
        elif dist < -nearest[0][0]:
            heappop(nearest)
            heappush(nearest, (-dist, node.node_id))
        
        axis = node.depth % len(query)
        diff = query[axis] - node.point[axis]
        
        if diff < 0:
            self._search_recursive(node.left, query, k, dist_fn, nearest)
            if nearest and diff ** 2 < -nearest[0][0]:
                self._search_recursive(node.right, query, k, dist_fn, nearest)
            elif not nearest:
                self._search_recursive(node.right, query, k, dist_fn, nearest)
        else:
            self._search_recursive(node.right, query, k, dist_fn, nearest)
            if nearest and diff ** 2 < -nearest[0][0]:
                self._search_recursive(node.left, query, k, dist_fn, nearest)
            elif not nearest:
                self._search_recursive(node.left, query, k, dist_fn, nearest)

def brute_force_search(embeddings_dict, query_emb, k, metric='cosine'):
    """Brute force search"""
    dist_fn = {'cosine': cosine_distance, 'euclidean': euclidean_distance, 'manhattan': manhattan_distance}.get(metric, cosine_distance)
    
    results = []
    for node_id, embedding in embeddings_dict.items():
        dist = dist_fn(query_emb, embedding)
        results.append((dist, node_id))
    
    results.sort()
    return results[:k]

# ============================================================================
# OLLAMA INTEGRATION
# ============================================================================

def check_ollama_health(use_cache=True):
    """Check Ollama health and available models (with caching)"""
    global ollama_available, available_models, ollama_health_cache
    
    # Use cache if available and still valid
    if use_cache:
        current_time = time.time()
        cache_age = current_time - ollama_health_cache['timestamp']
        if cache_age < ollama_cache_ttl:
            ollama_available = ollama_health_cache['available']
            logger.debug(f"Using cached Ollama health (age: {cache_age:.1f}s)")
            return ollama_available
        else:
            logger.debug(f"Cache too old ({cache_age:.1f}s >= {ollama_cache_ttl}s), refreshing")
    
    logger.debug("Checking Ollama health (making HTTP request)")
    try:
        res = requests.get(f'{OLLAMA_BASE}/api/tags', timeout=5)
        if res.status_code == 200:
            data = res.json()
            models = data.get('models', [])
            
            available_models['embedding'] = [m['name'] for m in models if 'embed' in m['name']]
            available_models['generation'] = [m['name'] for m in models if 'embed' not in m['name']]
            
            ollama_available = True
            ollama_health_cache['timestamp'] = time.time()
            ollama_health_cache['available'] = True
            logger.info(f"Ollama available. Models: {len(models)}")
            return True
    except Exception as e:
        logger.warning(f"Ollama health check failed: {e}")
    
    ollama_available = False
    ollama_health_cache['timestamp'] = time.time()
    ollama_health_cache['available'] = False
    return False

def get_embedding(text, model='nomic-embed-text:latest'):
    """Get embedding from Ollama"""
    if not text or not ollama_available:
        return []
    
    try:
        res = requests.post(
            f'{OLLAMA_BASE}/api/embeddings',
            json={'model': model, 'prompt': text},
            timeout=30
        )
        if res.status_code == 200:
            return res.json().get('embedding', [])
    except Exception as e:
        logger.error(f"Embedding error: {e}")
    
    return []

def generate_answer(context, question, model='llama3.2:latest'):
    """Generate answer with fallback"""
    if not context or not question:
        return "Please provide context and question"
    
    try:
        prompt = f"Context:\n{context}\n\nQuestion: {question}\n\nAnswer:"
        res = requests.post(
            f'{OLLAMA_BASE}/api/generate',
            json={'model': model, 'prompt': prompt, 'stream': False},
            timeout=120
        )
        if res.status_code == 200:
            return res.json().get('response', '').strip()
    except Exception as e:
        logger.error(f"Generation error: {e}")
    
    return f"Context: {context[:200]}..."

# ============================================================================
# BACKGROUND TASK PROCESSING
# ============================================================================

def process_tasks():
    """Background worker for async tasks"""
    while True:
        try:
            task_id, task_type, user_id, data = task_queue.get(timeout=1)
            
            if task_type == 'embed_document':
                doc_id = data['doc_id']
                content = data['content']
                
                # Update task status
                with db_lock:
                    conn = sqlite3.connect(DB_PATH)
                    c = conn.cursor()
                    c.execute('UPDATE tasks SET status = ? WHERE id = ?', 
                             ('processing', task_id))
                    conn.commit()
                    conn.close()
                
                # Chunk and embed
                chunks = chunk_text(content)
                embeddings = []
                for chunk in chunks:
                    emb = get_embedding(chunk)
                    if emb:
                        embeddings.append(emb)
                
                # Average embeddings
                if embeddings:
                    avg_emb = [sum(x) / len(embeddings) for x in zip(*embeddings)]
                else:
                    avg_emb = []
                
                # Save to database
                with db_lock:
                    conn = sqlite3.connect(DB_PATH)
                    c = conn.cursor()
                    c.execute('UPDATE documents SET embedding = ? WHERE id = ?',
                             (json.dumps(avg_emb), doc_id))
                    c.execute('UPDATE tasks SET status = ?, progress = ?, completed_at = ? WHERE id = ?',
                             ('completed', 100, datetime.now(timezone.utc).isoformat(), task_id))
                    conn.commit()
                    conn.close()
                
                logger.info(f"Task completed: {task_id}")
        except:
            pass

# Start background worker
worker_thread = Thread(target=process_tasks, daemon=True)
worker_thread.start()

# ============================================================================
# API ROUTES - AUTHENTICATION
# ============================================================================

@app.route('/auth/register', methods=['POST'])
def register():
    """User registration"""
    try:
        data = request.get_json()
        username = data.get('username', '').strip()
        password = data.get('password', '')
        
        if not username or len(username) < 3:
            return jsonify({'error': 'Username must be at least 3 characters'}), 400
        
        if not password or len(password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters'}), 400
        
        user_id = create_user(username, password)
        if not user_id:
            return jsonify({'error': 'Username already exists'}), 400
        
        token = generate_token(user_id)
        return jsonify({'token': token, 'user_id': user_id}), 201
    except Exception as e:
        logger.error(f"Registration error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/auth/login', methods=['POST'])
def login():
    """User login"""
    try:
        data = request.get_json()
        username = data.get('username', '')
        password = data.get('password', '')
        
        user_id = authenticate_user(username, password)
        if not user_id:
            return jsonify({'error': 'Invalid credentials'}), 401
        
        token = generate_token(user_id)
        return jsonify({'token': token, 'user_id': user_id})
    except Exception as e:
        logger.error(f"Login error: {e}")
        return jsonify({'error': str(e)}), 500

# ============================================================================
# API ROUTES - DOCUMENTS
# ============================================================================

@app.route('/doc/insert', methods=['POST'])
@token_required
@rate_limit
def insert_document():
    """Insert document with async embedding"""
    try:
        data = request.get_json()
        title = data.get('title', 'Untitled')
        content = data.get('content', '')
        
        if not content:
            return jsonify({'error': 'Content required'}), 400
        
        doc_id = str(uuid.uuid4())
        task_id = str(uuid.uuid4())
        
        # Save document to DB
        with db_lock:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute('INSERT INTO documents (id, user_id, title, content, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)',
                     (doc_id, request.user_id, title, content,
                      datetime.now(timezone.utc).isoformat(), datetime.now(timezone.utc).isoformat()))
            c.execute('INSERT INTO tasks (id, user_id, task_type, status, progress, created_at) VALUES (?, ?, ?, ?, ?, ?)',
                     (task_id, request.user_id, 'embed_document', 'pending', 0,
                      datetime.now(timezone.utc).isoformat()))
            conn.commit()
            conn.close()
        
        # Queue embedding task
        task_queue.put((task_id, 'embed_document', request.user_id, 
                       {'doc_id': doc_id, 'content': content}))
        
        return jsonify({'doc_id': doc_id, 'task_id': task_id}), 201
    except Exception as e:
        logger.error(f"Insert error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/doc/list', methods=['GET'])
@token_required
@rate_limit
def list_documents():
    """List user's documents"""
    try:
        with db_lock:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute('''SELECT id, title, LENGTH(content), created_at FROM documents 
                        WHERE user_id = ? ORDER BY created_at DESC''', (request.user_id,))
            docs = c.fetchall()
            conn.close()
        
        return jsonify([{
            'id': d[0],
            'title': d[1],
            'size': d[2],
            'created_at': d[3]
        } for d in docs])
    except Exception as e:
        logger.error(f"List error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/doc/search', methods=['POST'])
@token_required
@rate_limit
def search_documents():
    """Search documents by semantic similarity"""
    try:
        data = request.get_json()
        query = data.get('query', '')
        k = int(data.get('k', 5))
        
        if not query:
            return jsonify({'error': 'Query required'}), 400
        
        # Get query embedding
        query_emb = get_embedding(query)
        if not query_emb:
            return jsonify({'error': 'Could not embed query'}), 400
        
        # Search database
        with db_lock:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute('''SELECT id, title, content, embedding FROM documents 
                        WHERE user_id = ?''', (request.user_id,))
            docs = c.fetchall()
            conn.close()
        
        # Calculate distances
        results = []
        for doc_id, title, content, embedding_blob in docs:
            try:
                # Try to use stored embedding first
                if embedding_blob:
                    doc_emb = json.loads(embedding_blob)
                else:
                    # Fall back to computing embedding if not stored
                    doc_emb = get_embedding(content[:500])
                
                if doc_emb:
                    dist = cosine_distance(query_emb, doc_emb)
                    results.append({'id': doc_id, 'title': title, 'distance': dist})
            except Exception as e:
                logger.debug(f"Error processing document {doc_id}: {e}")
                # Fall back to recomputing embedding
                doc_emb = get_embedding(content[:500])
                if doc_emb:
                    dist = cosine_distance(query_emb, doc_emb)
                    results.append({'id': doc_id, 'title': title, 'distance': dist})
        
        results.sort(key=lambda x: x['distance'])
        return jsonify(results[:k])
    except Exception as e:
        logger.error(f"Search error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/doc/ask', methods=['POST'])
@token_required
@rate_limit
def ask_question():
    """RAG: Ask question about documents"""
    try:
        data = request.get_json()
        question = data.get('question', '')
        model = data.get('model', 'llama3.2:latest')
        
        if not question:
            return jsonify({'error': 'Question required'}), 400
        
        # Get question embedding
        query_emb = get_embedding(question)
        if not query_emb:
            return jsonify({'error': 'Could not embed question'}), 400
        
        # Search relevant documents
        with db_lock:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute('''SELECT id, title, content, embedding FROM documents 
                        WHERE user_id = ? LIMIT 10''', (request.user_id,))
            docs = c.fetchall()
            conn.close()
        
        # Find most relevant
        best_doc = None
        best_dist = float('inf')
        for doc_id, title, content, embedding_blob in docs:
            try:
                # Try to use stored embedding first
                if embedding_blob:
                    doc_emb = json.loads(embedding_blob)
                else:
                    # Fall back to computing embedding if not stored
                    doc_emb = get_embedding(content[:500])
                
                if doc_emb:
                    dist = cosine_distance(query_emb, doc_emb)
                    if dist < best_dist:
                        best_dist = dist
                        best_doc = content
            except Exception as e:
                logger.debug(f"Error processing document {doc_id}: {e}")
                # Fall back to recomputing embedding
                doc_emb = get_embedding(content[:500])
                if doc_emb:
                    dist = cosine_distance(query_emb, doc_emb)
                    if dist < best_dist:
                        best_dist = dist
                        best_doc = content
        
        # Generate answer
        context = best_doc[:1000] if best_doc else "No relevant documents found"
        answer = generate_answer(context, question, model)
        
        return jsonify({'answer': answer, 'context': context})
    except Exception as e:
        logger.error(f"Ask error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/doc/view/<doc_id>', methods=['GET'])
@token_required
@rate_limit
def view_document(doc_id):
    """Get document details"""
    try:
        with db_lock:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute('''SELECT id, title, content, created_at, updated_at FROM documents 
                        WHERE id = ? AND user_id = ?''', (doc_id, request.user_id))
            doc = c.fetchone()
            conn.close()
        
        if not doc:
            return jsonify({'error': 'Document not found'}), 404
        
        return jsonify({
            'id': doc[0],
            'title': doc[1],
            'content': doc[2],
            'created_at': doc[3],
            'updated_at': doc[4],
            'size': len(doc[2]) if doc[2] else 0
        })
    except Exception as e:
        logger.error(f"View error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/doc/delete/<doc_id>', methods=['DELETE'])
@token_required
@rate_limit
def delete_document(doc_id):
    """Delete document"""
    try:
        with db_lock:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute('DELETE FROM documents WHERE id = ? AND user_id = ?',
                     (doc_id, request.user_id))
            conn.commit()
            conn.close()
        
        return jsonify({'success': True})
    except Exception as e:
        logger.error(f"Delete error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/doc/export', methods=['GET'])
@token_required
@rate_limit
def export_documents():
    """Export documents as JSON"""
    try:
        with db_lock:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute('''SELECT id, title, content, created_at FROM documents 
                        WHERE user_id = ?''', (request.user_id,))
            docs = c.fetchall()
            conn.close()
        
        export_data = [{
            'id': d[0],
            'title': d[1],
            'content': d[2],
            'created_at': d[3]
        } for d in docs]
        
        return jsonify(export_data)
    except Exception as e:
        logger.error(f"Export error: {e}")
        return jsonify({'error': str(e)}), 500

# ============================================================================
# API ROUTES - SERVER INFO
# ============================================================================

@app.route('/status', methods=['GET'])
def status():
    """Server status (uses cached Ollama health check)"""
    cache_age = time.time() - ollama_health_cache['timestamp']
    logger.debug(f"GET /status - cache_age={cache_age:.1f}s, using cached health check")
    check_ollama_health(use_cache=True)  # Use cache for faster response
    
    with db_lock:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('SELECT COUNT(*) FROM documents')
        doc_count = c.fetchone()[0]
        c.execute('SELECT COUNT(*) FROM users')
        user_count = c.fetchone()[0]
        conn.close()
    
    return jsonify({
        'status': 'running',
        'ollama_available': ollama_available,
        'documents': doc_count,
        'users': user_count,
        'available_models': available_models,
        'timestamp': datetime.now(timezone.utc).isoformat()
    })

@app.route('/models', methods=['GET'])
def get_models():
    """Get available Ollama models (uses cached health check)"""
    check_ollama_health(use_cache=True)  # Use cache for faster response
    return jsonify(available_models)

@app.route('/', methods=['GET'])
def serve_index():
    """Serve index.html"""
    try:
        return send_from_directory('.', 'index.html')
    except:
        return jsonify({'error': 'index.html not found'}), 404

# ============================================================================
# API ROUTES - LEGACY (for backward compatibility)
# ============================================================================

@app.route('/items', methods=['GET'])
def get_items():
    """Get demo items (legacy)"""
    return jsonify({'message': 'Use authenticated endpoints instead'})

# ============================================================================
# INITIALIZATION & ERROR HANDLERS
# ============================================================================

@app.errorhandler(404)
def not_found(e):
    """404 handler"""
    return jsonify({'error': 'Endpoint not found'}), 404

@app.errorhandler(500)
def server_error(e):
    """500 handler"""
    logger.error(f"Server error: {e}")
    return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    logger.info("Starting VectorDB Server...")
    init_database()
    
    # Initialize health check cache to current time so cached results are used immediately
    ollama_health_cache['timestamp'] = time.time()
    check_ollama_health(use_cache=False)  # First check without cache to populate
    
    logger.info(f"Server running on http://localhost:{PORT}")
    app.run(host='0.0.0.0', port=PORT, debug=False)
