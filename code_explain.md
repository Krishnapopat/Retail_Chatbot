# Retail Chatbot Code Explanation

## 1. Initial Setup and Imports

```python
import time
import sqlite3
import requests
import json
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from cachetools import TTLCache
```

This section imports necessary libraries:
- `time`: For handling delays and timeouts
- `sqlite3`: For database operations
- `requests`: For making HTTP requests to Mistral API
- `json`: For JSON data handling
- `FastAPI`: Web framework for building APIs
- `cachetools`: For implementing query caching

## 2. Global Configuration

```python
app = FastAPI()
conversation_history = []
general_retail_history = []
MISTRAL_API_KEY = "your-key"
MISTRAL_API_URL = "https://api.mistral.ai/v1/chat/completions"
query_cache = TTLCache(maxsize=50, ttl=60)
```

- Creates FastAPI application instance
- Initializes conversation histories
- Sets up Mistral API configuration
- Creates a cache that stores 50 queries for 60 seconds

## 3. Mistral API Handler

```python
def call_mistral_api(payload):
```

This function:
- Makes requests to Mistral's API
- Implements retry logic with exponential backoff
- Handles various error cases (rate limits, timeouts, etc.)
- Returns the processed response or error message

Key features:
- Maximum 5 retries
- Exponential backoff up to 16 seconds
- Comprehensive error handling
- Response validation

## 4. Database Metadata Retrieval

```python
def get_db_metadata():
```

This function:
- Connects to SQLite database
- Retrieves column information
- Fetches unique values for categorical columns
- Returns structured metadata about the database

Categories retrieved:
- Product names
- Categories
- Subcategories
- Brands
- Supplier locations
- Materials

## 5. Intent Classification

```python
def classify_intent(user_query):
```

Classifies user queries into categories:
- Greetings
- Product Inquiry
- General Inquiry
- General Retail Inquiry
- Technical Support
- Out Of Scope

Features:
- Uses conversation context
- Processes last 4 messages of history
- Applies specific classification rules
- Integrates with Mistral AI

## 6. SQL Query Generation and Cleaning

```python
def generate_sql_query(user_input):
def clean_sql_query(sql_query):
```

Query Generation:
- Converts natural language to SQL
- Uses database metadata
- Maintains conversation context
- Implements query caching

Query Cleaning:
- Removes explanatory text
- Ensures query safety
- Validates SQL structure
- Handles multi-line queries

## 7. Database Query Execution

```python
def query_sql(sql_query):
```

This function:
- Connects to SQLite database
- Executes the cleaned SQL query
- Returns query results
- Handles execution errors

## 8. Response Formatting

```python
def format_response(results, user_input):
```

Responsibilities:
- Formats database results into natural language
- Handles special cases (images, empty results)
- Maintains conversation context
- Creates structured responses

Features:
- Image query handling
- Result validation
- Conversation memory
- Response customization

## 9. Main API Endpoint

```python
@app.post("/chat/")
async def chat(request: Request):
```

This endpoint:
1. Receives user input
2. Classifies intent
3. Handles different query types:
   - Greetings
   - General inquiries
   - Product inquiries
   - Technical support
4. Generates and executes SQL queries
5. Returns formatted responses

## Key Features and Design Patterns

1. Caching System
   - TTL-based cache for queries
   - Reduces API calls
   - Improves response time

2. Error Handling
   - Comprehensive error catching
   - Graceful degradation
   - User-friendly error messages

3. Conversation Management
   - Maintains context
   - Handles follow-up questions
   - Separate retail history

4. Security Measures
   - SQL query cleaning
   - Input validation
   - API key protection

5. Performance Optimization
   - Query caching
   - Rate limit handling
   - Efficient database queries

## Flow of Operation

1. User sends query to `/chat/` endpoint
2. System classifies query intent
3. Based on intent:
   - Returns direct response for non-product queries
   - Generates SQL for product queries
4. For product queries:
   - Generates and cleans SQL query
   - Executes query on database
   - Formats results
5. Returns formatted response to user

## Best Practices Implemented

1. Code Organization
   - Modular functions
   - Clear separation of concerns
   - Consistent error handling

2. Database Operations
   - Connection management
   - Safe query execution
   - Metadata caching

3. API Integration
   - Retry logic
   - Error handling
   - Response validation

4. User Experience
   - Context awareness
   - Natural language responses
   - Helpful error messages

5. Performance
   - Query caching
   - Efficient database queries
   - Rate limit handling
