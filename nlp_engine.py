import os
from google import genai
from google.genai import types
from dotenv import load_dotenv

# Load local environment variables (if any)
load_dotenv()

def generate_sql(natural_query: str, schema_str: str, api_key: str = None) -> str:
    """
    Generate an SQLite query from natural language using Gemini API.
    
    Args:
        natural_query: Natural language question from user.
        schema_str: Text representation of database schema.
        api_key: Optional API key. If not provided, falls back to environment variable.
    """
    # Determine the API key to use
    key_to_use = api_key or os.environ.get("GEMINI_API_KEY")
    if not key_to_use:
        raise ValueError("Gemini API Key is missing. Please provide it in Settings or set it in the .env file.")

    # Configure the Gemini SDK
    client = genai.Client(api_key=key_to_use)
    
    # Prompt engineering
    system_prompt = f"""You are an expert SQL engineer. Given a database schema and a natural language question, your job is to write a valid, single SQLite query that fetches the correct data.

### SQLite Database Schema:
{schema_str}

### Rules:
1. ONLY return the raw SQL query. Do NOT include markdown tags, explanation, comments, or HTML. 
2. Write queries compatible with SQLite syntax.
3. The query MUST be read-only (using SELECT or WITH). Do NOT use INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, etc.
4. Do not include any formatting other than the SQL code itself.
5. Pay attention to dates (e.g. 'YYYY-MM-DD' format) when filters are requested.
6. Perform appropriate joins when retrieving data spanning multiple tables.
7. Use table aliases (e.g., e for employees, d for departments) for clarity.
8. If the user asks a question that is impossible to answer with this schema, return a SELECT statement that selects an error message, like: SELECT 'I cannot answer that with the current schema' AS error_message;

### Few-Shot Examples:

Question: Show all employees in Engineering.
SQL: SELECT e.id, e.name, e.role, e.salary, e.hire_date FROM employees e JOIN departments d ON e.department_id = d.id WHERE d.name = 'Engineering';

Question: What is the total budget of all projects?
SQL: SELECT SUM(budget) as total_budget FROM projects;

Question: Who is Bob Smith's manager?
SQL: SELECT m.name as manager_name FROM employees e JOIN employees m ON e.manager_id = m.id WHERE e.name = 'Bob Smith';

Question: List all projects and the number of employees working on each.
SQL: SELECT p.name, COUNT(ep.employee_id) as employee_count FROM projects p LEFT JOIN employee_projects ep ON p.id = ep.project_id GROUP BY p.id, p.name;

Question: Who is the highest paid employee?
SQL: SELECT name, role, salary FROM employees ORDER BY salary DESC LIMIT 1;

Question: List employees who have worked more than 150 hours.
SQL: SELECT e.name, SUM(ep.hours_worked) as total_hours FROM employees e JOIN employee_projects ep ON e.id = ep.employee_id GROUP BY e.id, e.name HAVING total_hours > 150;

### User Question:
{natural_query}

SQL:"""

    # Prioritized list of compatible models
    models_to_try = [
        "gemini-2.5-flash",
        "gemini-1.5-flash",
        "gemini-pro",
        "gemini-2.0-flash-exp",
        "gemini-1.5-pro"
    ]
    
    # Try to auto-discover using list_models() to optimize the search
    try:
        available_models = [m.name for m in client.models.list()]
        # Filter models that support generation and place discovered ones first
        discovered = [m for m in models_to_try if m in available_models]
        if discovered:
            # Put discovered models at the front of the try list
            models_to_try = discovered + [m for m in models_to_try if m not in discovered]
    except Exception:
        # Ignore listing errors (some restricted developer keys block ListModels)
        pass

    last_error = None
    for model_name in models_to_try:
        try:
            # Generate content
            response = client.models.generate_content(
                model=model_name,
                contents=system_prompt,
                config=types.GenerateContentConfig(
                    temperature=0.0, # Zero temperature is critical for deterministic SQL generation
                    max_output_tokens=1000
                )
            )
            
            # Extract response text
            sql_query = response.text.strip()
            
            # Clean up markdown code blocks if the model generated them
            if sql_query.startswith("```"):
                # Split by newlines and remove first and last line
                lines = sql_query.split("\n")
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].startswith("```"):
                    lines = lines[:-1]
                sql_query = "\n".join(lines).strip()
                
            # Remove single-line code blocks if any
            if sql_query.startswith("`") and sql_query.endswith("`"):
                sql_query = sql_query.strip("`").strip()
                
            return sql_query
            
        except Exception as e:
            last_error = e
            # Log the fail internally and try the next model
            continue
            
    # If all models failed, raise the final exception
    if last_error:
        raise last_error
    raise Exception("All available Gemini models failed to respond.")
