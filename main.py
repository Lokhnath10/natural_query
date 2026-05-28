import os
import uvicorn
from fastapi import FastAPI, HTTPException, Body, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import shutil
from pydantic import BaseModel
from typing import Optional

import database
import nlp_engine

# Initialize database
print("Initializing Company Database...")
database.init_db()

app = FastAPI(
    title="NLP-to-SQL DB Query Engine",
    description="A premium dashboard converting Natural Language into executable SQLite queries using Google Gemini.",
    version="1.0.0"
)

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory API Key fallback for the active session if .env is not writeable
SESSION_API_KEY: Optional[str] = None

class QueryRequest(BaseModel):
    natural_query: str
    api_key: Optional[str] = None

class SQLRequest(BaseModel):
    sql: str

class ConfigRequest(BaseModel):
    api_key: str

@app.get("/api/schema")
def get_db_schema():
    """Retrieve database schema dynamically."""
    try:
        schema = database.get_schema()
        return {"success": True, "schema": schema}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.post("/api/query")
def nlp_to_sql_query(payload: QueryRequest):
    """
    Convert natural language query to SQL and execute it.
    """
    # Use API key from request, or session, or environment
    api_key = payload.api_key or SESSION_API_KEY or os.environ.get("GEMINI_API_KEY")
    
    if not api_key:
        raise HTTPException(
            status_code=400, 
            detail="Gemini API Key is missing. Please configure it in the Settings panel."
        )

    try:
        # 1. Fetch schema text format for prompt
        schema_str = database.get_schema_string()
        
        # 2. Translate NLP to SQL
        try:
            generated_sql = nlp_engine.generate_sql(payload.natural_query, schema_str, api_key)
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"NLP-to-SQL translation failed: {str(e)}"
            )

        # 3. Execute the SQL against SQLite
        execution_result = database.execute_query(generated_sql)
        
        # Return both the generated SQL and execution results
        return {
            "success": execution_result.get("success", False),
            "sql": generated_sql,
            "columns": execution_result.get("columns", []),
            "data": execution_result.get("data", []),
            "row_count": execution_result.get("row_count", 0),
            "error": execution_result.get("error", None)
        }
        
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/run-sql")
def run_custom_sql(payload: SQLRequest):
    """
    Execute custom SQL query directly (SELECT only).
    """
    try:
        execution_result = database.execute_query(payload.sql)
        return execution_result
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.post("/api/save-config")
def save_config(payload: ConfigRequest):
    """
    Save the API key securely. Updates local environment and in-memory session.
    """
    global SESSION_API_KEY
    SESSION_API_KEY = payload.api_key
    
    # Try to write to .env file for persistence, but handle failure gracefully
    try:
        env_path = ".env"
        # Read existing contents
        existing_lines = []
        if os.path.exists(env_path):
            with open(env_path, "r") as f:
                existing_lines = f.readlines()
        
        # Filter out existing GEMINI_API_KEY
        new_lines = [line for line in existing_lines if not line.strip().startswith("GEMINI_API_KEY=")]
        new_lines.append(f"GEMINI_API_KEY={payload.api_key}\n")
        
        with open(env_path, "w") as f:
            f.writelines(new_lines)
            
        os.environ["GEMINI_API_KEY"] = payload.api_key
        return {"success": True, "message": "API key saved in .env and loaded successfully."}
    except Exception as e:
        # Fall back to in-memory storage only
        os.environ["GEMINI_API_KEY"] = payload.api_key
        return {
            "success": True, 
            "message": "API key loaded into active session only (failed to write to .env)."
        }

@app.post("/api/remove-config")
def remove_config():
    """
    Remove the API key securely. Wipes it from .env and server memory.
    """
    global SESSION_API_KEY
    SESSION_API_KEY = None
    
    # Remove from active environment variable
    os.environ.pop("GEMINI_API_KEY", None)
    
    try:
        env_path = ".env"
        existing_lines = []
        if os.path.exists(env_path):
            with open(env_path, "r") as f:
                existing_lines = f.readlines()
        
        # Filter out any GEMINI_API_KEY line
        new_lines = [line for line in existing_lines if not line.strip().startswith("GEMINI_API_KEY=")]
        
        with open(env_path, "w") as f:
            f.writelines(new_lines)
            
        return {"success": True, "message": "API Key successfully wiped from local environment and .env disk."}
    except Exception as e:
        return {"success": False, "error": f"Cleared from active session, but failed to write to .env file: {str(e)}"}

@app.post("/api/upload-db")
async def upload_db(file: UploadFile = File(...)):
    """Upload a custom SQLite database or CSV file and set it as active."""
    import re
    try:
        filename = file.filename
        ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
        
        if ext == 'csv':
            # Save CSV temporarily
            temp_csv_path = os.path.join(database.TEMP_DIR, filename)
            with open(temp_csv_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
            
            # Determine DB filename and table name
            base_name = filename.rsplit('.', 1)[0]
            db_filename = base_name + ".db"
            db_path = os.path.join(database.TEMP_DIR, db_filename)
            
            # Sanitize table name
            table_name = re.sub(r'[^a-zA-Z0-9_]', '_', base_name).strip('_').lower()
            if not table_name or table_name[0].isdigit():
                table_name = f"table_{table_name}"
            
            # Convert CSV to SQLite
            database.import_csv_to_sqlite(temp_csv_path, table_name, db_path)
            
            # Update active database globally
            database.DB_FILE = db_path
            active_filename = db_filename
            
        elif ext in ['db', 'sqlite', 'sqlite3']:
            # Save DB temporarily
            temp_path = os.path.join(database.TEMP_DIR, filename)
            with open(temp_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
            
            # Update active database globally
            database.DB_FILE = temp_path
            active_filename = filename
            
        else:
            return {"success": False, "error": "Unsupported file format. Please upload an SQLite database (.db, .sqlite) or CSV file."}
        
        # Fetch new schema to verify it works
        schema = database.get_schema()
        
        return {"success": True, "message": "File uploaded successfully", "schema": schema, "filename": active_filename}
    except Exception as e:
        return {"success": False, "error": str(e)}

# Mount static folder
os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def read_root():
    """Serve main single-page application UI and reset active database to default."""
    import os
    # Reset active database back to the default company.db on page loads or reloads
    database.DB_FILE = os.path.join(database.TEMP_DIR, "company.db")
    return FileResponse("static/index.html")

if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
