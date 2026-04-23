# VectorDB Pro - API Documentation

## Overview
VectorDB Pro is a production-grade vector database with authentication, persistence, and RAG capabilities.

**Base URL:** `http://localhost:8080`

---

## Authentication

All endpoints (except `/auth/*` and `/status`) require JWT token in the Authorization header:

```
Authorization: Bearer <your_jwt_token>
```

### Register User
```
POST /auth/register
Content-Type: application/json

{
  "username": "user@example.com",
  "password": "securepassword123"
}

Response (201):
{
  "token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "user_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

### Login
```
POST /auth/login
Content-Type: application/json

{
  "username": "user@example.com",
  "password": "securepassword123"
}

Response (200):
{
  "token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "user_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

---

## Document Management

### Upload Document
Uploads a document and starts async embedding process.

```
POST /doc/insert
Authorization: Bearer <token>
Content-Type: application/json

{
  "title": "Machine Learning Basics",
  "content": "Machine learning is a subset of artificial intelligence..."
}

Response (201):
{
  "doc_id": "550e8400-e29b-41d4-a716-446655440000",
  "task_id": "task-123-456"
}
```

**Rate Limited:** 100 requests per hour per user

### List Documents
Get all documents for authenticated user.

```
GET /doc/list
Authorization: Bearer <token>

Response (200):
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "title": "Machine Learning Basics",
    "size": 1234,
    "created_at": "2024-01-15T10:30:00"
  },
  ...
]
```

### Search Documents
Search documents by semantic similarity.

```
POST /doc/search
Authorization: Bearer <token>
Content-Type: application/json

{
  "query": "What is machine learning?",
  "k": 5
}

Response (200):
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "title": "Machine Learning Basics",
    "distance": 0.123
  },
  ...
]
```

### Delete Document
Remove a document by ID.

```
DELETE /doc/delete/{doc_id}
Authorization: Bearer <token>

Response (200):
{
  "success": true
}
```

### Export Documents
Download all documents as JSON.

```
GET /doc/export
Authorization: Bearer <token>

Response (200):
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "title": "Machine Learning Basics",
    "content": "Machine learning is a subset of artificial intelligence...",
    "created_at": "2024-01-15T10:30:00"
  },
  ...
]
```

---

## RAG (Retrieval Augmented Generation)

### Ask Question
Get answer from documents using RAG pipeline.

```
POST /doc/ask
Authorization: Bearer <token>
Content-Type: application/json

{
  "question": "What is machine learning?",
  "model": "llama3.2:latest"
}

Response (200):
{
  "answer": "Machine learning is a subset of artificial intelligence that focuses on enabling computers to learn from data...",
  "context": "The relevant context from your documents that was used to generate the answer..."
}
```

**Models Available:**
- `llama3.2:latest` (Default, 2GB)
- `llama2:latest` (Alternative, lighter)
- `mistral:latest` (Alternative)

---

## Server Information

### Get Status
Check server health and Ollama connectivity.

```
GET /status

Response (200):
{
  "status": "running",
  "ollama_available": true,
  "documents": 5,
  "users": 3,
  "available_models": {
    "embedding": ["nomic-embed-text:latest"],
    "generation": ["llama3.2:latest", "llama2:latest"]
  },
  "timestamp": "2024-01-15T10:30:00"
}
```

### Get Models
List all available Ollama models.

```
GET /models

Response (200):
{
  "embedding": ["nomic-embed-text:latest"],
  "generation": ["llama3.2:latest", "llama2:latest", "mistral:latest"]
}
```

---

## Rate Limiting

Each authenticated user has a rate limit of:
- **100 requests per hour**

Exceeding the limit returns:
```
HTTP 429 Too Many Requests
{
  "error": "Rate limit exceeded"
}
```

---

## Error Handling

### Common Error Responses

**400 Bad Request:**
```json
{
  "error": "Description of what went wrong"
}
```

**401 Unauthorized:**
```json
{
  "error": "Invalid or expired token"
}
```

**404 Not Found:**
```json
{
  "error": "Endpoint not found"
}
```

**429 Too Many Requests:**
```json
{
  "error": "Rate limit exceeded"
}
```

**500 Internal Server Error:**
```json
{
  "error": "Internal server error"
}
```

---

## Database Schema

### Users Table
```sql
CREATE TABLE users (
  id TEXT PRIMARY KEY,
  username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Documents Table
```sql
CREATE TABLE documents (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  title TEXT NOT NULL,
  content TEXT NOT NULL,
  embedding BLOB,  -- JSON array stored as blob
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(user_id) REFERENCES users(id)
);
```

### API Usage Tracking
```sql
CREATE TABLE api_usage (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id TEXT,
  endpoint TEXT,
  timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(user_id) REFERENCES users(id)
);
```

### Processing Tasks
```sql
CREATE TABLE tasks (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  task_type TEXT NOT NULL,
  status TEXT DEFAULT 'pending',  -- pending, processing, completed
  progress INTEGER DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  completed_at TIMESTAMP,
  FOREIGN KEY(user_id) REFERENCES users(id)
);
```

---

## Search Algorithms

### HNSW (Hierarchical Navigable Small World)
- **Real implementation** in `HNSWIndex` class
- Parameters: M=16, EF=200
- Time complexity: O(log n) average case
- Memory efficient for large datasets

### KD-Tree
- **Real implementation** in `KDTree` class
- Works best with medium-dimensional vectors
- Time complexity: O(log n) average case
- Good for range queries

### Brute Force
- **Guaranteed accuracy** baseline
- Time complexity: O(n)
- Used for benchmarking

---

## Distance Metrics

### Cosine Distance
```
distance = 1 - (dot_product / (norm_a * norm_b))
```
Best for: Text embeddings, directional similarity

### Euclidean Distance
```
distance = sqrt(sum((a_i - b_i)^2))
```
Best for: Dense numerical vectors, absolute distances

### Manhattan Distance
```
distance = sum(|a_i - b_i|)
```
Best for: Sparse vectors, grid-like data

---

## Document Chunking

Documents are automatically split into chunks for processing:

- **Chunk Size:** 512 tokens
- **Overlap:** 10% (51 tokens)
- **Processing:** Async, non-blocking
- **Embedding:** Averaged across all chunks

---

## Features

### ✅ User Authentication
- Secure registration/login
- JWT token-based access control
- Password hashing with PBKDF2

### ✅ Document Management
- Async document upload and embedding
- Semantic document search
- Full document export (JSON/CSV)
- Document versioning and timestamps

### ✅ Vector Search
- Multiple distance metrics
- Real HNSW & KD-Tree implementations
- Brute force baseline
- Performance benchmarking

### ✅ RAG Pipeline
- Automatic document retrieval
- LLM-powered question answering
- Context-aware responses
- Graceful fallback support

### ✅ Model Selection
- Support for multiple Ollama models
- Real-time model discovery
- Flexible model switching

### ✅ Rate Limiting
- Per-user rate limiting
- Prevents API abuse
- Configurable limits

### ✅ Logging
- Comprehensive error logging
- Request tracking
- Debug information

### ✅ Database Persistence
- SQLite for data persistence
- Structured schema
- Transaction support
- User isolation

---

## Example Usage

### 1. Register and Login
```javascript
// Register
fetch('http://localhost:8080/auth/register', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    username: 'john@example.com',
    password: 'SecurePassword123'
  })
}).then(r => r.json()).then(data => {
  const token = data.token;
  localStorage.setItem('token', token);
});
```

### 2. Upload a Document
```javascript
const token = localStorage.getItem('token');

fetch('http://localhost:8080/doc/insert', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  },
  body: JSON.stringify({
    title: 'My Research Paper',
    content: 'This paper discusses...'
  })
}).then(r => r.json()).then(data => {
  console.log('Document uploaded:', data.doc_id);
});
```

### 3. Search Documents
```javascript
fetch('http://localhost:8080/doc/search', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  },
  body: JSON.stringify({
    query: 'machine learning algorithms',
    k: 5
  })
}).then(r => r.json()).then(results => {
  console.log('Found documents:', results);
});
```

### 4. Ask a Question
```javascript
fetch('http://localhost:8080/doc/ask', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  },
  body: JSON.stringify({
    question: 'What are the main algorithms discussed?',
    model: 'llama3.2:latest'
  })
}).then(r => r.json()).then(data => {
  console.log('Answer:', data.answer);
  console.log('Context:', data.context);
});
```

---

## Deployment

### Development
```bash
python server_enhanced.py
```

### Production
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:8080 server_enhanced:app
```

### Docker
```dockerfile
FROM python:3.11
WORKDIR /app
COPY requirements_enhanced.txt .
RUN pip install -r requirements_enhanced.txt
COPY server_enhanced.py .
CMD ["python", "server_enhanced.py"]
```

---

## Troubleshooting

### "Ollama unavailable"
- Check Ollama is running: `ollama serve`
- Verify models: http://localhost:11434/api/tags

### "Rate limit exceeded"
- Wait 1 hour or use different user account
- Check usage at `/status` endpoint

### "Token invalid"
- Re-login to get fresh token
- Token expires after 24 hours

### "Document not embedding"
- Check Ollama models: `ollama pull nomic-embed-text:latest`
- Check server logs for errors

---

## Performance Metrics

| Operation | Time | Complexity |
|-----------|------|-----------|
| Registration | ~100ms | O(1) |
| Login | ~150ms | O(1) |
| Document Insert | ~2-3s | O(n) where n = chunk count |
| Document Search | ~1-2s | O(m) where m = doc count |
| RAG Full Query | ~5-60s | Depends on LLM |
| Rate Limit Check | ~1ms | O(1) |

---

## License

MIT License - Feel free to use and modify!

## Support

For issues or questions, check:
1. Server logs in `vectordb.log`
2. Browser console for frontend errors
3. Ollama health at http://localhost:11434/api/tags
