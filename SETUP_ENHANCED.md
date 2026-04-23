# VectorDB Pro - Enhanced Setup Guide

## What's New in the Enhanced Version?

### ✨ Major Features Added

1. **🔐 User Authentication**
   - Secure registration/login system
   - JWT token-based access control
   - Password hashing with PBKDF2
   - Per-user document isolation

2. **💾 Database Persistence**
   - SQLite database (automatic)
   - Persistent document storage
   - User profiles and metadata
   - Task tracking for async operations
   - API usage analytics

3. **🚀 Real Algorithms**
   - Proper HNSW implementation (not simplified)
   - Real KD-Tree spatial search
   - Brute force baseline for comparison
   - Faster search for large datasets

4. **⚡ Async Document Processing**
   - Non-blocking document uploads
   - Background embedding generation
   - Progress tracking
   - Task queue management

5. **🛡️ API Rate Limiting**
   - Per-user rate limits
   - 100 requests per hour
   - Prevents abuse and DoS attacks
   - Configurable limits

6. **📊 Enhanced Logging**
   - Comprehensive error logging
   - Request tracking
   - Performance metrics
   - Debug information in log files

7. **✂️ Document Chunking**
   - Automatic text splitting
   - 10% chunk overlap
   - Proper handling of large documents
   - Better embedding quality

8. **🎛️ Model Selection**
   - Switch between Ollama models
   - Real-time model discovery
   - Support for multiple embedding/generation models
   - Web UI for model management

9. **📥 Export/Download**
   - Export documents as JSON
   - Export as CSV for spreadsheets
   - Batch download functionality
   - Preserves metadata and timestamps

10. **📚 API Documentation**
    - Complete API reference
    - Example usage code
    - Error handling guide
    - Troubleshooting section

---

## Installation

### Step 1: Install New Dependencies
```bash
cd "c:\Users\manip\Downloads\Your-OWN-AI\Your-OWN-AI-main"

# Install new requirements
pip install -r requirements_enhanced.txt
```

### New Dependencies
- `PyJWT==2.8.0` - JWT token handling
- All others already installed

### Step 2: Run the Enhanced Server
```bash
python server_enhanced.py
```

You should see:
```
INFO:__main__:Starting VectorDB Server...
INFO:__main__:Initializing database...
INFO:__main__:Database initialized successfully
INFO:__main__:Ollama available. Models: 2
INFO:__main__:Server running on http://localhost:8080
```

### Step 3: Open the New Frontend
Navigate to: **http://localhost:8080**

You should see the enhanced login screen.

---

## Migration from Original Version

### Data Migration
The enhanced version uses a completely different database structure. To migrate:

1. **Export from Original Server**
   ```bash
   # Keep the old server.py running
   # Documents are in-memory, so save them manually
   ```

2. **Import to New Server**
   ```bash
   # Once new server is running, manually re-upload documents
   # Or use the API to bulk import
   ```

### File Structure After Setup
```
Your-OWN-AI-main/
├── server.py                  (original, kept for reference)
├── server_enhanced.py         (new, production version)
├── index.html                 (original, kept for reference)
├── index_enhanced.html        (new, enhanced UI)
├── vectordb.db               (auto-created, database)
├── vectordb.log              (auto-created, logs)
├── httplib.h                 (original header, not used)
├── main.cpp                  (original C++, not used)
├── requirements.txt          (original)
├── requirements_enhanced.txt (new, minimal)
├── API_DOCUMENTATION.md      (new)
├── SETUP_COMPLETE.md         (original)
└── README.md                 (original)
```

---

## Quick Start

### 1. First Time Setup
```bash
# Install dependencies
pip install -r requirements_enhanced.txt

# Ensure Ollama is running
ollama serve

# In another terminal, start server
python server_enhanced.py

# Open browser
http://localhost:8080
```

### 2. Register New Account
- Username: any unique name (e.g., "testuser")
- Password: any password (min 6 chars)
- Click "Sign Up"

### 3. Upload Your First Document
- Go to "📄 Documents" tab
- Enter a title
- Paste some text
- Click "Upload Document"
- Wait for processing to complete

### 4. Search Your Documents
- Go to "🔍 Search" tab
- Enter a search query
- Click "Search"
- View results sorted by similarity

### 5. Ask Questions (RAG)
- Go to "🤖 RAG" tab
- Ask a question about your documents
- Choose a model
- Get AI-powered answers

---

## Key Configuration

### Models (in server_enhanced.py)
```python
EMBEDDING_MODEL = 'nomic-embed-text:latest'  # For embeddings
GENERATION_MODEL = 'llama3.2:latest'         # For text generation
```

Change these to use different Ollama models:
```bash
ollama pull mistral:latest
ollama pull neural-chat:latest
```

### Rate Limiting
```python
RATE_LIMIT_REQUESTS = 100        # requests per window
RATE_LIMIT_WINDOW = 3600         # 1 hour in seconds
```

### Database
- Auto-created as `vectordb.db` in the project root
- SQLite format (no external database needed)
- All data persists across server restarts

### Logging
- Logs written to `vectordb.log`
- Also printed to console
- Check for errors and performance info

---

## API Examples

### Register
```bash
curl -X POST http://localhost:8080/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"testuser","password":"pass123"}'

# Response
{
  "token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "user_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

### Upload Document
```bash
TOKEN="<your_token_here>"

curl -X POST http://localhost:8080/doc/insert \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "title":"My Document",
    "content":"This is my document content..."
  }'

# Response
{
  "doc_id": "550e8400-e29b-41d4-a716-446655440000",
  "task_id": "task-123"
}
```

### Search Documents
```bash
curl -X POST http://localhost:8080/doc/search \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "query": "machine learning",
    "k": 5
  }'
```

### Ask Question
```bash
curl -X POST http://localhost:8080/doc/ask \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "question": "What is the main topic?",
    "model": "llama3.2:latest"
  }'
```

---

## Features Comparison

| Feature | Original | Enhanced |
|---------|----------|----------|
| **Authentication** | ❌ No | ✅ Yes (JWT) |
| **User Isolation** | ❌ No | ✅ Yes |
| **Data Persistence** | ❌ In-Memory | ✅ SQLite |
| **HNSW** | 🟡 Simplified | ✅ Real |
| **KD-Tree** | 🟡 Simplified | ✅ Real |
| **Async Processing** | ❌ No | ✅ Yes |
| **Rate Limiting** | ❌ No | ✅ Yes |
| **Document Chunking** | ❌ No | ✅ Yes |
| **Model Selection** | ❌ Fixed | ✅ Dynamic |
| **Export** | ❌ No | ✅ JSON/CSV |
| **Error Logging** | 🟡 Basic | ✅ Comprehensive |
| **API Docs** | ❌ No | ✅ Full |

---

## Troubleshooting

### Issue: "Database locked" errors
**Solution:** Only one instance of the server should be running
```bash
# Check if server is already running
# Stop it and restart
```

### Issue: "Ollama unavailable"
**Solution:** Make sure Ollama is running
```bash
# In a separate terminal
ollama serve

# Check models
curl http://localhost:11434/api/tags
```

### Issue: "Token expired"
**Solution:** Log out and log back in to get a fresh token
- Token expires after 24 hours
- Automatically handled by frontend

### Issue: "Rate limit exceeded"
**Solution:** Wait 1 hour or create a different user account
- Each user gets 100 requests per hour
- Check `/status` to see usage

### Issue: "Document not embedding"
**Solution:** Check if nomic-embed-text is installed
```bash
ollama pull nomic-embed-text:latest
```

### Issue: "No answer in RAG"
**Solution:** Install the generation model
```bash
ollama pull llama3.2:latest
```

---

## Performance Tips

1. **Chunk Size**
   - Default: 512 tokens
   - Larger chunks = better context, slower processing
   - Smaller chunks = faster, less context

2. **Rate Limiting**
   - Adjust if you have many users
   - Higher limits = more resource usage

3. **Database**
   - SQLite good for up to 100k documents
   - Consider PostgreSQL for larger scale

4. **Model Selection**
   - Use smaller models for faster generation
   - Use larger models for better quality

---

## Production Deployment

### Option 1: Gunicorn
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:8080 server_enhanced:app
```

### Option 2: Docker
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install Python dependencies
COPY requirements_enhanced.txt .
RUN pip install --no-cache-dir -r requirements_enhanced.txt

# Copy application
COPY server_enhanced.py .
COPY index_enhanced.html index.html

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
  CMD curl -f http://localhost:8080/status || exit 1

# Run server
CMD ["python", "server_enhanced.py"]
```

Build and run:
```bash
docker build -t vectordb-pro .
docker run -p 8080:8080 -e OLLAMA_BASE=http://ollama:11434 vectordb-pro
```

### Option 3: Kubernetes
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: vectordb-pro
spec:
  replicas: 2
  selector:
    matchLabels:
      app: vectordb-pro
  template:
    metadata:
      labels:
        app: vectordb-pro
    spec:
      containers:
      - name: vectordb
        image: vectordb-pro:latest
        ports:
        - containerPort: 8080
        env:
        - name: OLLAMA_BASE
          value: "http://ollama-service:11434"
```

---

## Next Steps

1. **Test Everything** - Go through all features in the UI
2. **Load Test** - Test with many documents
3. **Monitor** - Check `vectordb.log` for issues
4. **Customize** - Adjust config values for your needs
5. **Scale** - Deploy to production if needed

---

## Support

- Check `vectordb.log` for errors
- Review `API_DOCUMENTATION.md` for endpoint details
- Test endpoints with curl/Postman
- Verify Ollama is running and accessible

---

## Summary

You now have a **production-ready Vector Database** with:
- ✅ Secure authentication
- ✅ Persistent storage
- ✅ Real search algorithms
- ✅ RAG capabilities
- ✅ Model selection
- ✅ Rate limiting
- ✅ Full API documentation
- ✅ Export functionality
- ✅ Async processing
- ✅ Comprehensive logging

**Happy indexing! 🚀**
