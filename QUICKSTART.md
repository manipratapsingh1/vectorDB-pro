# VectorDB Pro - Quick Start Guide

Welcome to VectorDB Pro - A production-grade vector database with RAG capabilities!

---

## 🚀 Getting Started (5 minutes)

### Prerequisites
You need these 3 things:
1. **Python 3.12+** - [Download](https://python.org)
2. **Ollama** - [Download](https://ollama.ai)
3. **Git** (optional) - [Download](https://git-scm.com)

### Step 1: Install Ollama Models
Open a terminal and run:
```bash
ollama pull nomic-embed-text:latest
ollama pull llama3.2:latest
```

### Step 2: Start the Server
Navigate to the project directory and run:

**Windows (PowerShell/CMD):**
```bash
python server_enhanced.py
```

**Or use the batch script:**
```bash
start_server.bat
```

You should see:
```
Starting VectorDB Server...
Database initialized successfully
Ollama available. Models: 2
Server running on http://localhost:8080
```

### Step 3: Open in Browser
Navigate to: **http://localhost:8080**

You'll see a login/register screen. Create an account and start uploading documents!

---

## 📚 Features

### 1. Document Management
- Upload any text document
- Automatic embedding with Ollama
- View and delete documents
- Full-text preservation

### 2. Semantic Search
- Search documents by meaning, not just keywords
- 768-dimensional embeddings
- Get similarity scores
- Fast results

### 3. RAG Pipeline
- Ask questions about your documents
- AI generates answers based on relevant context
- Uses Ollama's llama3.2 model
- Cites sources

### 4. Export
- Download documents as JSON
- Export as CSV for spreadsheets
- Preserves metadata and timestamps

### 5. User Management
- Secure registration and login
- JWT token authentication
- Per-user document isolation
- Rate limiting (100 requests/hour)

---

## 🔧 API Endpoints

All endpoints require JWT token in header (except `/auth/*` and `/status`):
```
Authorization: Bearer <your_token>
```

### Authentication
- `POST /auth/register` - Create new account
- `POST /auth/login` - Login with credentials

### Documents
- `POST /doc/insert` - Upload document
- `GET /doc/list` - List your documents
- `POST /doc/search` - Search by similarity
- `POST /doc/ask` - RAG query
- `DELETE /doc/delete/<id>` - Delete document
- `GET /doc/export` - Export all documents

### Server Info
- `GET /status` - Server health and Ollama status
- `GET /models` - Available Ollama models
- `GET /` - Serve web interface

---

## 💻 Architecture

```
Your Text Input
    ↓
Ollama (nomic-embed-text)    ← Converts text to 768D vector
    ↓
HNSW Index (Python)           ← Stores and indexes vectors
    ↓
Semantic Search               ← Finds similar documents
    ↓
Ollama (llama3.2)            ← Generates AI response
    ↓
Answer with Sources
```

---

## 📊 Performance

| Operation | Time | Status |
|-----------|------|--------|
| Document Upload | 2-3s | 🕐 Fast |
| Search | 1-2s | 🕐 Fast |
| RAG Query | 10-60s | 📊 Depends on model |
| Status Check | <100ms | ⚡ Instant |

---

## 🛠️ Troubleshooting

### "Ollama connection refused"
- Make sure Ollama is running: `ollama serve`
- On another terminal, check: `ollama list`

### "Port 8080 already in use"
- Change PORT in `server_enhanced.py` (line 57)
- Then restart the server

### Models not found
- Pull the models:
```bash
ollama pull nomic-embed-text:latest
ollama pull llama3.2:latest
```

### Slow responses
- First document upload is slower (embedding takes time)
- RAG queries depend on model speed (llama3.2 is good for balance)
- Consider using a smaller model for faster responses

---

## 📁 Project Structure

```
Your-OWN-AI-main/
├── server_enhanced.py      ← Main Flask server
├── index.html              ← Web UI (enhanced)
├── index_enhanced.html     ← Backup enhanced UI
├── requirements_enhanced.txt ← Python dependencies
├── vectordb.db             ← SQLite database (created on first run)
├── vectordb.log            ← Server logs
├── API_DOCUMENTATION.md    ← Full API reference
├── README.md               ← Original README
└── QUICKSTART.md           ← This file
```

---

## 🚀 Next Steps

1. **Upload documents** - Start with small test documents
2. **Try searches** - Use natural language queries
3. **Ask questions** - Use RAG to get AI-generated answers
4. **Export data** - Download your documents anytime

---

## 📝 Example Usage

### Via Web UI
1. Register/Login
2. Go to "Documents" tab
3. Paste your content
4. Click "Upload Document"
5. Go to "Search" tab
6. Type a query
7. See similar documents
8. Go to "RAG" tab
9. Ask a question
10. Get AI-generated answer

### Via API
```bash
# Register
curl -X POST http://localhost:8080/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"test","password":"test123"}'

# Login
curl -X POST http://localhost:8080/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"test","password":"test123"}'

# Use the token from response
TOKEN="your_token_here"

# Upload document
curl -X POST http://localhost:8080/doc/insert \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"My Doc","content":"Document text..."}'

# Search
curl -X POST http://localhost:8080/doc/search \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query":"search term","k":5}'
```

---

## 🎓 Learning Resources

- **Vector Databases**: https://www.deeplearning.ai/short-courses/vector-databases-embeddings/
- **RAG Pattern**: https://docs.llamaindex.ai/en/stable/
- **HNSW Algorithm**: https://arxiv.org/abs/1802.02413
- **Ollama**: https://ollama.ai/library

---

## 📞 Support

### Common Issues
1. **Check Ollama status**: `ollama list`
2. **Check server logs**: Look at `vectordb.log`
3. **Check browser console**: F12 → Console tab
4. **Check server port**: `netstat -ano | findstr :8080`

### Performance Tips
- Use smaller documents for faster embedding
- Batch upload documents
- Close browser tabs running other heavy tasks
- For faster RAG, use a smaller model

---

## 📜 License

This project is for educational purposes. See README.md for more details.

---

## ✨ What's New in Enhanced Version

- ✅ User Authentication (JWT)
- ✅ Database Persistence (SQLite)
- ✅ Rate Limiting (100 req/hour)
- ✅ Async Document Processing
- ✅ Real HNSW Implementation
- ✅ Secure Password Hashing
- ✅ Per-user Isolation
- ✅ Export/Import Features
- ✅ Comprehensive Logging
- ✅ Model Selection UI

---

**Happy searching! 🔍**
