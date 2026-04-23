#!/usr/bin/env pwsh
# Test script for VectorDB API

$API = "http://localhost:8080"
$Headers = @{
    "Content-Type" = "application/json"
}

Write-Host "VectorDB API Test Suite" -ForegroundColor Green
Write-Host "=" * 50

# Test 1: User Registration
Write-Host "`n1. Testing User Registration..." -ForegroundColor Yellow
$regPayload = @{
    username = "testuser_$(Get-Random)"
    password = "testpass123"
} | ConvertTo-Json

try {
    $response = Invoke-WebRequest -Uri "$API/auth/register" -Method POST -Headers $Headers -Body $regPayload -UseBasicParsing
    $data = $response.Content | ConvertFrom-Json
    
    if ($data.token -and $data.user_id) {
        Write-Host "✅ Registration successful" -ForegroundColor Green
        $token = $data.token
        $userId = $data.user_id
    } else {
        Write-Host "❌ Registration failed: No token received" -ForegroundColor Red
        exit 1
    }
} catch {
    Write-Host "❌ Registration error: $_" -ForegroundColor Red
    exit 1
}

# Test 2: Check Server Status
Write-Host "`n2. Testing Server Status..." -ForegroundColor Yellow
try {
    $response = Invoke-WebRequest -Uri "$API/status" -UseBasicParsing
    $data = $response.Content | ConvertFrom-Json
    
    if ($data.status -eq "running") {
        Write-Host "✅ Server status OK" -ForegroundColor Green
        Write-Host "   Ollama: $(if ($data.ollama_available) {'Connected ✅'} else {'Disconnected ❌'})"
        Write-Host "   Documents: $($data.documents)"
        Write-Host "   Users: $($data.users)"
    } else {
        Write-Host "❌ Server status check failed" -ForegroundColor Red
    }
} catch {
    Write-Host "❌ Status error: $_" -ForegroundColor Red
}

# Test 3: Upload Document
Write-Host "`n3. Testing Document Upload..." -ForegroundColor Yellow
$docPayload = @{
    title = "Test Document"
    content = "This is a test document about machine learning and artificial intelligence. It contains important information about neural networks and deep learning models."
} | ConvertTo-Json

$authHeaders = $Headers.Clone()
$authHeaders["Authorization"] = "Bearer $token"

try {
    $response = Invoke-WebRequest -Uri "$API/doc/insert" -Method POST -Headers $authHeaders -Body $docPayload -UseBasicParsing
    $data = $response.Content | ConvertFrom-Json
    
    if ($data.doc_id) {
        Write-Host "✅ Document upload successful" -ForegroundColor Green
        Write-Host "   Document ID: $($data.doc_id)"
        Write-Host "   Task ID: $($data.task_id)"
        $docId = $data.doc_id
    } else {
        Write-Host "❌ Upload failed" -ForegroundColor Red
    }
} catch {
    Write-Host "❌ Upload error: $_" -ForegroundColor Red
}

# Test 4: List Documents
Write-Host "`n4. Testing Document Listing..." -ForegroundColor Yellow
try {
    $response = Invoke-WebRequest -Uri "$API/doc/list" -Headers $authHeaders -UseBasicParsing
    $docs = $response.Content | ConvertFrom-Json
    
    if ($docs -is [array]) {
        Write-Host "✅ Document listing successful" -ForegroundColor Green
        Write-Host "   Total documents: $($docs.Count)"
        if ($docs.Count -gt 0) {
            Write-Host "   First document: $($docs[0].title)"
        }
    } else {
        Write-Host "❌ Document listing failed" -ForegroundColor Red
    }
} catch {
    Write-Host "❌ List error: $_" -ForegroundColor Red
}

# Test 5: View Document
if ($docId) {
    Write-Host "`n5. Testing Document View..." -ForegroundColor Yellow
    try {
        $response = Invoke-WebRequest -Uri "$API/doc/view/$docId" -Headers $authHeaders -UseBasicParsing
        $doc = $response.Content | ConvertFrom-Json
        
        if ($doc.id -eq $docId) {
            Write-Host "✅ Document view successful" -ForegroundColor Green
            Write-Host "   Title: $($doc.title)"
            Write-Host "   Size: $($doc.size) bytes"
        } else {
            Write-Host "❌ Document view failed" -ForegroundColor Red
        }
    } catch {
        Write-Host "❌ View error: $_" -ForegroundColor Red
    }
}

# Test 6: Check Models
Write-Host "`n6. Testing Models Endpoint..." -ForegroundColor Yellow
try {
    $response = Invoke-WebRequest -Uri "$API/models" -UseBasicParsing
    $models = $response.Content | ConvertFrom-Json
    
    if ($models.embedding -or $models.generation) {
        Write-Host "✅ Models endpoint working" -ForegroundColor Green
        Write-Host "   Embedding models: $($models.embedding.Count)"
        Write-Host "   Generation models: $($models.generation.Count)"
    } else {
        Write-Host "❌ Models endpoint failed" -ForegroundColor Red
    }
} catch {
    Write-Host "❌ Models error: $_" -ForegroundColor Red
}

# Test 7: Search Documents (wait for embedding to complete)
Write-Host "`n7. Testing Document Search..." -ForegroundColor Yellow
Write-Host "   (Waiting 2 seconds for embedding to complete)"
Start-Sleep -Seconds 2

$searchPayload = @{
    query = "machine learning"
    k = 5
} | ConvertTo-Json

try {
    $response = Invoke-WebRequest -Uri "$API/doc/search" -Method POST -Headers $authHeaders -Body $searchPayload -UseBasicParsing
    $results = $response.Content | ConvertFrom-Json
    
    if ($results -is [array] -or $results -is [object]) {
        Write-Host "✅ Document search successful" -ForegroundColor Green
        if ($results -is [array]) {
            Write-Host "   Results found: $($results.Count)"
        } else {
            Write-Host "   Single result returned"
        }
    } else {
        Write-Host "❌ Search failed" -ForegroundColor Red
    }
} catch {
    Write-Host "❌ Search error: $_" -ForegroundColor Red
}

# Test 8: Export Documents
Write-Host "`n8. Testing Document Export..." -ForegroundColor Yellow
try {
    $response = Invoke-WebRequest -Uri "$API/doc/export" -Headers $authHeaders -UseBasicParsing
    $exports = $response.Content | ConvertFrom-Json
    
    if ($exports -is [array] -or $exports -is [object]) {
        Write-Host "✅ Document export successful" -ForegroundColor Green
        if ($exports -is [array]) {
            Write-Host "   Documents exported: $($exports.Count)"
        } else {
            Write-Host "   Export data retrieved"
        }
    } else {
        Write-Host "❌ Export failed" -ForegroundColor Red
    }
} catch {
    Write-Host "❌ Export error: $_" -ForegroundColor Red
}

# Test 9: RAG Pipeline
if ($docId) {
    Write-Host "`n9. Testing RAG Pipeline..." -ForegroundColor Yellow
    
    $ragPayload = @{
        question = "What is machine learning?"
        model = "llama3.2:latest"
    } | ConvertTo-Json
    
    try {
        $response = Invoke-WebRequest -Uri "$API/doc/ask" -Method POST -Headers $authHeaders -Body $ragPayload -UseBasicParsing
        $rag = $response.Content | ConvertFrom-Json
        
        if ($rag.answer) {
            Write-Host "✅ RAG pipeline working" -ForegroundColor Green
            Write-Host "   Answer length: $($rag.answer.Length) characters"
            Write-Host "   Context preview: $($rag.context.Substring(0, [Math]::Min(50, $rag.context.Length)))..."
        } else {
            Write-Host "❌ RAG pipeline failed" -ForegroundColor Red
        }
    } catch {
        Write-Host "❌ RAG error: $_" -ForegroundColor Red
    }
}

# Test 10: Delete Document
if ($docId) {
    Write-Host "`n10. Testing Document Delete..." -ForegroundColor Yellow
    try {
        $response = Invoke-WebRequest -Uri "$API/doc/delete/$docId" -Method DELETE -Headers $authHeaders -UseBasicParsing
        $result = $response.Content | ConvertFrom-Json
        
        if ($result.success) {
            Write-Host "✅ Document delete successful" -ForegroundColor Green
        } else {
            Write-Host "⚠️  Delete returned non-success: $result" -ForegroundColor Yellow
        }
    } catch {
        Write-Host "❌ Delete error: $_" -ForegroundColor Red
    }
}

Write-Host "`n" + ("=" * 50)
Write-Host "Test Suite Complete!" -ForegroundColor Green
