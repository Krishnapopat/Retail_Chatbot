import time
import sqlite3
import requests
import time
import json
import requests
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from cachetools import TTLCache

app = FastAPI()

conversation_history = []  # Store past messages
general_retail_history = []  # Store general retail queries
# Mistral API Config
MISTRAL_API_KEY = "GYwJTYKBFZJM2XfpJakDvgTWOkEj1iOd"
MISTRAL_API_URL = "https://api.mistral.ai/v1/chat/completions"

# Caching: Store recent SQL queries to reduce API calls
query_cache = TTLCache(maxsize=50, ttl=60)  # Store 50 queries for 60 seconds

def call_mistral_api(payload):
    """Handles API calls with retry for 429 errors and better error handling."""
    headers = {
        "Authorization": f"Bearer {MISTRAL_API_KEY}",
        "Content-Type": "application/json"
    }

    max_retries = 5  # Increased retries
    for attempt in range(max_retries):
        try:
            response = requests.post(MISTRAL_API_URL, headers=headers, json=payload)
            
            # # Debugging: Print raw response headers and content
            # print(f"🛠️ Raw API Response: {response.text}")
            # print(f"🛠️ Response Headers: {response.headers}")

            if response.status_code == 429:
                wait_time = min(2 ** attempt, 16)  # Exponential backoff, max 16s
                print(f"⚠️ Rate limit exceeded, retrying in {wait_time} seconds...")
                time.sleep(wait_time)
                continue

            if response.status_code == 200:
                try:
                    response_data = response.json()
                    if "choices" in response_data:
                        return response_data["choices"][0].get("message", {}).get("content", "").strip()
                    else:
                        return f"Error: Unexpected API response format - {response_data}"
                except json.JSONDecodeError:
                    return f"Error: API Response was not valid JSON - {response.text}"

            return f"Error: API Error {response.status_code} - {response.text}"

        except requests.exceptions.RequestException as e:
            print(f"⚠️ Request Error: {str(e)}")
            return f"Error: API request failed - {str(e)}"

    return "Error: API is temporarily unavailable. Please try again later."


def get_db_metadata():
    """Retrieves column names and unique categorical values from the database."""
    conn = sqlite3.connect("retail.db")
    cursor = conn.cursor()

    # Fetch column names
    cursor.execute("PRAGMA table_info(products);")
    columns = [row[1] for row in cursor.fetchall()]

    # Fetch unique values for categorical columns
    categorical_columns = ["Product_Name", "Category", "Subcategory", "Brand", "Supplier_Location", "Material"]
    unique_values = {}

    for col in categorical_columns:
        cursor.execute(f"SELECT DISTINCT {col} FROM products;")
        unique_values[col] = [row[0] for row in cursor.fetchall()]

    conn.close()
    return columns, unique_values

def classify_intent(user_query):
    """Classify the user's intent using Mistral."""
    columns, unique_values = get_db_metadata()
    metadata_info = (
        f"Table Name: 'products'\n"
        f"Columns: {columns}\n"
        f"Available Product Names: {unique_values['Product_Name']}\n"
        f"Available Categories: {unique_values['Category']}\n"
        f"Available Subcategories: {unique_values['Subcategory']}\n"
        f"Available Brands: {unique_values['Brand']}\n"
        f"Available Supplier Locations: {unique_values['Supplier_Location']}\n"
        f"Available Materials: {unique_values['Material']}\n"
    )
    
    # Create context from conversation history
    context = ""
    if conversation_history:
        last_exchanges = conversation_history[-4:]  # Get last 2 exchanges (up to 4 messages)
        context = "\nPrevious conversation:\n" + "\n".join([
            f"{'User' if msg['role'] == 'user' else 'Assistant'}: {msg['content']}"
            for msg in last_exchanges
        ])
    
    prompt = (
        "Classify the following user query into one of these categories exactly as written: "
        "'Greetings', 'Product Inquiry', 'General_Inquiry', 'General_Retail_Inquiry', 'Technical Support', 'Out Of Scope'. "
        "Rules:\n"
        "***CRITICAL: Do not answer anything else other than the intent category as mentioned above.Also do not give any explainations for the intent you classified***\n"
        "1. Context Rules:\n"
        "   - If the query is a follow-up question about products mentioned in the previous conversation, classify it as 'Product Inquiry'\n"
        "   - If the query asks about ratings, reviews, or feedback for previously mentioned products, classify it as 'Product Inquiry'\n"
        "   - If the query asks for more details about any product-related information from previous messages, classify it as 'Product Inquiry'\n"
        "   - *** Do not add the context of previous question to classify intent if the question is not related to the previous question.***\n"
        "\n2. General Rules:\n"
        "- If the query contains greetings like Hi, Hello, Good Morning, Good Evening, classify it as 'Greetings'\n"
        "- If the query asks about specific products, categories, brands, prices, ratings, or stock availability, classify it as 'Product Inquiry'\n"
        "- If the query is ONLY one or two words with no context (like just 'category', 'price', 'products'), classify it as 'General_Inquiry'\n"
        "\n3. General_Retail_Inquiry Rules:\n"
        "- Classify as 'General_Retail_Inquiry' if the query is about:\n"
        "  * Shopping process, payment methods, return policies, shipping, or how to buy\n"
        "  * Fashion trends, style advice, or recommendations\n"
        "  * Seasonal collections or what's new\n"
        "  * General shopping advice or guidance\n"
        "  * Store locations, opening hours, or services\n"
        "  * Deals, promotions, or sales\n"
        "  * Gift suggestions or recommendations\n"
        "  * Product comparisons without specific product names\n"
        "  * Questions about fashion industry, trends, or general retail topics\n"
        "\n4. Other Rules:\n"
        "- If the query is about technical problems or requires technical knowledge unrelated to retail, classify it as 'Technical Support'\n"
        "- If the query is completely unrelated to retail business, classify it as 'Out Of Scope'\n"
        "\nIMPORTANT: A query is only 'General_Inquiry' if it's too vague to answer (1-2 words with no context). "
        "If it's a complete question about retail/shopping, it should be 'General_Retail_Inquiry' even if it's general in nature.\n\n"
        f"Product Table Schema:\n{metadata_info}\n"
        f"{context}\n\n"
        f"Current User Query: {user_query}\n"
        f"Intent:"
    )

    messages = [
        {
            "role": "system", 
            "content": "You are an AI that classifies user intents. Only respond with one of these exact categories: "
                      "'Greetings', 'Product Inquiry', 'General_Inquiry', 'General_Retail_Inquiry', 'Technical Support', 'Out Of Scope'."
        },
        {"role": "user", "content": prompt}
    ]
    
    payload = {
        "model": "mistral-medium",
        "messages": messages
    }
    
    response = call_mistral_api(payload).strip().replace("\"", "")  # Remove escaped quotes
    print("intent is:", response)
    return response


def clean_sql_query(sql_query):
    """Cleans up SQL query by ensuring it's valid and safe."""
    # Split on 'Note:' or any line starting with 'Note' to remove explanations
    sql_query = sql_query.split('Note:')[0].split('\nNote')[0]
    
    # Basic cleaning
    sql_query = sql_query.replace("\"", "").strip()  # Remove escaped double quotes
    sql_query = sql_query.replace("\\", "").strip()  # Remove unnecessary slashes
    sql_query = sql_query.replace(";", "").strip()  # Ensure only one statement
    
    # Additional cleaning to remove any remaining non-SQL text
    lines = sql_query.split('\n')
    cleaned_lines = []
    for line in lines:
        if line.strip().startswith('SELECT') or \
           line.strip().startswith('FROM') or \
           line.strip().startswith('WHERE') or \
           line.strip().startswith('GROUP BY') or \
           line.strip().startswith('ORDER BY') or \
           line.strip().startswith('HAVING') or \
           line.strip().startswith('LIMIT') or \
           line.strip().startswith('OFFSET') or \
           line.strip().startswith('JOIN') or \
           line.strip().startswith('AND') or \
           line.strip().startswith('OR') or \
           line.strip().startswith('(') or \
           line.strip().startswith(')') or \
           line.strip() in ['(', ')'] or \
           any(line.strip().startswith(op) for op in ['UNION', 'INTERSECT', 'EXCEPT']):
            cleaned_lines.append(line)
    
    sql_query = '\n'.join(cleaned_lines).strip()
    
    # Final validation
    if not sql_query.lower().startswith("select"):
        return "Error: Invalid SQL query generated. Please refine your query."
        
    return sql_query

def generate_sql_query(user_input):
    """Converts user input into an SQL query using Mistral API."""
    if user_input in query_cache:
        print("✅ Using cached SQL query")
        return query_cache[user_input]
    
    columns, unique_values = get_db_metadata()

    for col, values in unique_values.items():
        unique_values[col] = [value.replace("'", "''") for value in values]
    
    metadata_info = (
        f"Table Name: 'products'\n"
        f"Columns: {columns}\n"
        f"Available Product Names: {', '.join(unique_values['Product_Name'])}\n"
        f"Available Categories: {', '.join(unique_values['Category'])}\n"
        f"Available Subcategories: {', '.join(unique_values['Subcategory'])}\n"
        f"Available Brands: {', '.join(unique_values['Brand'])}\n"
        f"Available Supplier_Locations: {', '.join(unique_values['Supplier_Location'])}\n"
        f"Available Materials: {', '.join(unique_values['Material'])}\n"
    )

    if 'Color' in unique_values:
        metadata_info += f"Available Colors: {', '.join(unique_values['Color'])}\n"
    if 'Size' in unique_values:
        metadata_info += f"Available Sizes: {', '.join(unique_values['Size'])}\n"

    metadata_info += "Image URLs are stored in the 'Image_URL' column.\n"
    
    prompt = (
        f"Convert the following user query into a valid SQLite SQL query.\n"
        f"Rules:\n"
        "CRITICAL: Only use data available from the user's query. Use context of previous query only if necessary.\n"
        "***CRITICAL GUIDELINES: Generate a single SQL query only***\n"
        "***Do not ADD Additional characters in the response***\n"
        "- Output ONLY the SQL query with NO explanations or notes.\n"
        "- For queries requiring TOP N results, use ORDER BY and LIMIT instead of ROWID.\n"
        "- For selecting specific items from ordered results, use window functions or subqueries with ROW_NUMBER().\n"
        "- The rating columns (1 star, 2 star, etc.) show the number of people who gave that rating.\n"
        f"- The query must begin with 'SELECT'.\n"
        f"- Use only the provided column names: {columns}.\n"
        f"- Use exact values from the database for filtering.\n"
        f"- Do not add conditions not mentioned in the user query.\n"
        f"Database Schema:\n{metadata_info}\n\n"
        f"Example queries:\n"
        "1. For 'show me top 2 most expensive items':\n"
        "   SELECT * FROM products ORDER BY Price DESC LIMIT 2\n"
        "2. For 'show me image of 2nd most expensive product':\n"
        "   SELECT Image_URL FROM (SELECT *, ROW_NUMBER() OVER (ORDER BY Price DESC) as row_num FROM products) WHERE row_num = 2\n\n"
        f"User Query: {user_input}\n"
        f"Return ONLY the SQL query with NO additional text:"
    )
    
    conversation_history.append({"role": "user", "content": user_input})
    
    payload = {
        "model": "mistral-medium",
        "messages": [
            {
                "role": "system", 
                "content": "You are an SQL expert. Generate ONLY the SQL query with NO explanations, comments, or additional text."
            },
            {"role": "user", "content": prompt}
        ] + conversation_history[-2:] 
    }
    
    sql_query = call_mistral_api(payload)
    sql_query = clean_sql_query(sql_query)
    
    if "Error" not in sql_query:
        query_cache[user_input] = sql_query
        conversation_history.append({"role": "assistant", "content": sql_query})
        
    print(f"🔍 Cleaned SQL Query: {sql_query}")
    return sql_query

def query_sql(sql_query):
    """Executes the generated SQL query on the SQLite database."""
    try:
        conn = sqlite3.connect("retail.db")
        cursor = conn.cursor()
        cursor.execute(sql_query)
        results = cursor.fetchall()
        conn.close()
        print("results for the query are : ",results)
        return results
    except Exception as e:
        return f"SQL Execution Error: {str(e)}"

# Store conversation history globally or in a session-based dictionary
conversation_history = []

def format_response(results, user_input):
    """Enhanced response formatting with conversation memory."""
    global conversation_history

    columns, unique_values = get_db_metadata()

    metadata_info = (
        f"Table Name: 'products'\n"
        f"Columns: {columns}\n"
        f"Available Product Names: {', '.join(unique_values['Product_Name'])}\n"
        f"Available Categories: {', '.join(unique_values['Category'])}\n"
        f"Available Subcategories: {', '.join(unique_values['Subcategory'])}\n"
        f"Available Brands: {', '.join(unique_values['Brand'])}\n"
        f"Available Supplier Locations: {', '.join(unique_values['Supplier_Location'])}\n"
        f"Available Materials: {', '.join(unique_values['Material'])}\n"
    )

    # Handle image queries
    if "image" in user_input.lower() or "photo" in user_input.lower() or "picture" in user_input.lower():
        if not results:
            return "I couldn't find any images matching your criteria."

        image_links = "\n".join([f"- {row[0]}" for row in results if row[0]])
        return f"Here are the images you requested:\n\n{image_links}"
    print("results are:",results)
    # If no results found
    if results is None or not results or any(item is None for item in results) or "SQL Execution Error" in results:
        return "I couldn't find any products matching your criteria. Could you try rephrasing your query?"

    structured_data = "\n".join([", ".join(map(str, row)) for row in results])

    # Maintain conversation history properly
    conversation_history.append({"role": "user", "content": user_input})
    
    # Create the prompt
    prompt = (
        f"Act as a helpful retail assistant having a conversation. "
        f"Use previous interactions to maintain context and improve responses.\n\n"
        f"Metadata:\n{metadata_info}\n"
        f"User Query: {user_input}\n"
        f"SQL Query Result:\n{structured_data}\n"
        f"Guidelines:\n"
        f"- Answer based only on the given query results and conversation history.\n"
        f"- Maintain a friendly and conversational tone.\n"
        f"- Do not add extra knowledge or hallucinated information.That is dont add additiona data in the response use the user query only to generate the response\n"
        f"- Keep responses clear and concise.\n"
        f"- *** Do not add the contex of previous question in the response if the question is not related to the previous question.***\n"
        f"- Format numbers and prices appropriately.\n"
        f"- Keep the response short and to the point.\n"
        f"- If discussing multiple products, list them clearly.\n"
    )

    # Create the message payload ensuring the last message is from the user
    messages = [
        {"role": "system", "content": "You are a helpful retail assistant, remembering past queries to provide better responses."}
    ]
    
    # Add conversation history, ensuring alternating user/assistant roles
    for i, msg in enumerate(conversation_history[-4:]):
        if msg["role"] == "user":
            messages.append({"role": "user", "content": msg["content"]})
        elif msg["role"] == "assistant" and i > 0:  # Only add assistant messages if not last
            messages.append({"role": "assistant", "content": msg["content"]})
    
    # Add the prompt as the final user message
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": "mistral-medium",
        "messages": messages
    }

    response = call_mistral_api(payload)
    
    # Update conversation history with the assistant's response
    # if isinstance(response, str) and not response.startswith("Error"):
    #     conversation_history.append({"role": "assistant", "content": response})
    
    return response

@app.post("/chat/")
async def chat(request: Request):
    data = await request.json()
    user_input = data.get("query", "").strip()

    if not user_input:
        return {"response": "Please enter a valid query."}

    # Step 1: Classify Intent
    intent = classify_intent(user_input)
    print(f"🔍 Detected Intent: {intent}")  # Debugging log

    # Step 2: Handle different intents with early returns
    if intent == "Product Inquiry":
        sql_query = generate_sql_query(user_input)
        
        if "Error" in sql_query:
            return {"response": sql_query}
        
        results = query_sql(sql_query)
        
        if not results:
            return {"response": "No matching results found. Please refine your search query."}

        formatted_response = format_response(results, user_input)
        return {"response": formatted_response}
    if intent == "Greetings":
        return {"response": "Hello! How can I assist you today?"}
    
    if intent == "General_Inquiry":
        print("HELLO!!!")
        return {"response": "Could you please provide more details? Your query is too vague."}
    
    if intent == "General_Retail_Inquiry":
        # Get metadata for retail inquiry handling
        columns, unique_values = get_db_metadata()

        for col, values in unique_values.items():
            unique_values[col] = [value.replace("'", "''") for value in values]
        
        metadata_info = (
            f"Table Name: 'products'\n"
            f"Columns: {columns}\n"
            f"Available Product Names: {unique_values['Product_Name']}\n"
            f"Available Categories: {unique_values['Category']}\n"
            f"Available Subcategories: {unique_values['Subcategory']}\n"
            f"Available Brands: {unique_values['Brand']}\n"
            f"Available Supplier Locations: {unique_values['Supplier_Location']}\n"
            f"Available Materials: {unique_values['Material']}\n"
        )
        
        prompt = (
            f"You are a retail chatbot assisting customers with general shopping-related questions.\n"
            f"Answer the following query concisely and professionally:\n\n"
            f"User Query: {user_input}\n"
            f"Use your knowledge to answer, and you can also reference this metadata:\n{metadata_info}\n\n"
            f"Provide a concise 1-2 line response that directly addresses the query."
        )
        
        general_retail_history.append({"role": "user", "content": user_input})
        
        payload = {
            "model": "mistral-medium",
            "messages": [
                {
                    "role": "system", 
                    "content": "You are a helpful retail assistant who answers shopping-related questions."
                },
                {"role": "user", "content": prompt}
            ] + general_retail_history[-6:]
        }
        
        response = call_mistral_api(payload)
        
        # Return early with the response
        if isinstance(response, str):
            return {"response": response.strip()}
        elif isinstance(response, dict) and "error" in response:
            return {"response": f"⚠️ {response['error']}"}
        else:
            return {"response": "⚠️ Unexpected response format from Mistral."}
    
    if intent == "Technical Support":
        return {"response": "It seems you have a technical question. Could you please provide more details so I can assist you?"}
    
    if intent == "Out Of Scope":
        return {"response": "Sorry, I can only answer questions related to our products and categories."}

    # Step 3: Only proceed to SQL generation for product-related inquiries
    # This will only execute if none of the above intents matched
    # return {"response": "I'm sorry, I couldn't understand your query. Could you please rephrase it?"}
