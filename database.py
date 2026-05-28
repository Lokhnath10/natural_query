import sqlite3
import os
import csv
import re
from typing import Dict, Any, List, Tuple

import tempfile

# Safe TEMP directory for SQLite database to bypass Windows Controlled Folder Access on standard user directories
TEMP_DIR = os.path.join(tempfile.gettempdir(), "synthetix_sql")
os.makedirs(TEMP_DIR, exist_ok=True)
DB_FILE = os.path.join(TEMP_DIR, "company.db")

def init_db(db_path: str = None) -> None:
    """Initialize the SQLite database with rich mock data for NLP-to-SQL demo."""
    if db_path is None:
        db_path = DB_FILE
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Enable foreign keys
    cursor.execute("PRAGMA foreign_keys = ON;")

    # 1. Create Departments Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS departments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        budget REAL NOT NULL,
        location TEXT NOT NULL
    );
    """)

    # 2. Create Employees Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS employees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        role TEXT NOT NULL,
        department_id INTEGER,
        salary REAL NOT NULL,
        hire_date TEXT NOT NULL,
        manager_id INTEGER,
        FOREIGN KEY (department_id) REFERENCES departments(id),
        FOREIGN KEY (manager_id) REFERENCES employees(id)
    );
    """)

    # 3. Create Projects Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        budget REAL NOT NULL,
        start_date TEXT NOT NULL,
        end_date TEXT NOT NULL
    );
    """)

    # 4. Create Employee Projects assignment table (Many-to-Many)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS employee_projects (
        employee_id INTEGER,
        project_id INTEGER,
        hours_worked REAL NOT NULL,
        PRIMARY KEY (employee_id, project_id),
        FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE,
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    );
    """)

    # Check if we already have data
    cursor.execute("SELECT COUNT(*) FROM departments;")
    if cursor.fetchone()[0] == 0:
        # Seed Departments
        departments = [
            ("Engineering", 1500000.0, "San Francisco"),
            ("Sales", 800000.0, "New York"),
            ("Marketing", 500000.0, "London"),
            ("Human Resources", 300000.0, "Chicago"),
            ("Finance", 600000.0, "Boston")
        ]
        cursor.executemany("INSERT INTO departments (name, budget, location) VALUES (?, ?, ?);", departments)

        # Seed Employees
        # Alice (id=1, Eng Manager), Diana (id=2, Sales Director), Fiona (id=3, Marketing Manager)
        # Hannah (id=4, HR manager), Ian (id=5, Finance Manager)
        # Software engineers (Bob id=6, Charlie id=7, Julia id=8) under manager Alice (id=1)
        # Sales Reps (Evan id=9) under Diana (id=2)
        # Content Creator (George id=10) under Fiona (id=3)
        employees = [
            ("Alice Johnson", "Engineering Manager", 1, 140000.0, "2021-03-15", None),
            ("Diana Prince", "Sales Director", 2, 130000.0, "2020-11-05", None),
            ("Fiona Gallagher", "Marketing Manager", 3, 90000.0, "2022-02-20", None),
            ("Hannah Abbott", "HR Manager", 4, 75000.0, "2021-08-12", None),
            ("Ian Malcolm", "Finance Director", 5, 110000.0, "2022-09-01", None),
            ("Bob Smith", "Software Engineer", 1, 95000.0, "2022-06-01", 1),
            ("Charlie Brown", "DevOps Engineer", 1, 105000.0, "2023-01-10", 1),
            ("Julia Roberts", "Senior Software Engineer", 1, 125000.0, "2022-05-15", 1),
            ("Evan Wright", "Sales Representative", 2, 65000.0, "2023-04-18", 2),
            ("George Green", "Content Creator", 3, 55000.0, "2024-01-05", 3)
        ]
        # Insert them sequentially or individually to preserve manager relationships (since self-referencing)
        for emp in employees:
            cursor.execute("""
            INSERT INTO employees (name, role, department_id, salary, hire_date, manager_id) 
            VALUES (?, ?, ?, ?, ?, ?);
            """, emp)

        # Seed Projects
        projects = [
            ("Apollo", 250000.0, "2024-01-01", "2024-12-31"),
            ("Hermes", 120000.0, "2024-03-01", "2024-09-30"),
            ("Athena", 80000.0, "2024-05-01", "2024-11-30"),
            ("Zeus", 450000.0, "2023-06-01", "2025-06-01")
        ]
        cursor.executemany("INSERT INTO projects (name, budget, start_date, end_date) VALUES (?, ?, ?, ?);", projects)

        # Seed Assignments (Employee projects)
        # Alice (id=1) on Apollo (id=1) and Zeus (id=4)
        # Bob (id=6) on Apollo (id=1) and Hermes (id=2)
        # Charlie (id=7) on Apollo (id=1) and Zeus (id=4)
        # Julia (id=8) on Apollo (id=1), Hermes (id=2), Zeus (id=4)
        # Evan (id=9) on Hermes (id=2)
        # Fiona (id=3) on Athena (id=3)
        assignments = [
            (1, 1, 150.0),
            (1, 4, 100.0),
            (6, 1, 300.0),
            (6, 2, 120.0),
            (7, 1, 100.0),
            (7, 4, 250.0),
            (8, 1, 200.0),
            (8, 2, 180.0),
            (8, 4, 120.0),
            (9, 2, 80.0),
            (3, 3, 150.0)
        ]
        cursor.executemany("INSERT INTO employee_projects (employee_id, project_id, hours_worked) VALUES (?, ?, ?);", assignments)

        conn.commit()

    conn.close()

def get_schema(db_path: str = None) -> Dict[str, Any]:
    """Dynamically query the database schema and return it in a structured format."""
    if db_path is None:
        db_path = DB_FILE
    if not os.path.exists(db_path):
        init_db(db_path)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Get all tables except sqlite internals
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
    tables = [row[0] for row in cursor.fetchall()]

    schema = {}
    for table in tables:
        # Get columns
        cursor.execute(f"PRAGMA table_info({table});")
        columns_info = cursor.fetchall()
        
        # Get foreign keys
        cursor.execute(f"PRAGMA foreign_key_list({table});")
        fkeys_info = cursor.fetchall()
        
        # Get row count
        cursor.execute(f"SELECT COUNT(*) FROM {table};")
        row_count = cursor.fetchone()[0]

        columns = []
        for col in columns_info:
            columns.append({
                "cid": col[0],
                "name": col[1],
                "type": col[2],
                "notnull": bool(col[3]),
                "dflt_value": col[4],
                "pk": bool(col[5])
            })

        fkeys = []
        for fk in fkeys_info:
            fkeys.append({
                "id": fk[0],
                "seq": fk[1],
                "table": fk[2],
                "from": fk[3],
                "to": fk[4],
                "on_update": fk[5],
                "on_delete": fk[6]
            })

        schema[table] = {
            "columns": columns,
            "foreign_keys": fkeys,
            "row_count": row_count
        }

    conn.close()
    return schema

def get_schema_string(db_path: str = None) -> str:
    """Generate a clean text representation of the database schema for the LLM prompt."""
    if db_path is None:
        db_path = DB_FILE
    schema = get_schema(db_path)
    schema_lines = []
    
    for table_name, table_data in schema.items():
        cols_str = []
        for col in table_data["columns"]:
            pk_suffix = " PRIMARY KEY" if col["pk"] else ""
            nn_suffix = " NOT NULL" if col["notnull"] else ""
            cols_str.append(f"  {col['name']} {col['type']}{pk_suffix}{nn_suffix}")
        
        for fk in table_data["foreign_keys"]:
            cols_str.append(f"  FOREIGN KEY ({fk['from']}) REFERENCES {fk['table']}({fk['to']})")
            
        table_str = f"CREATE TABLE {table_name} (\n" + ",\n".join(cols_str) + "\n);"
        schema_lines.append(table_str)
        
    return "\n\n".join(schema_lines)

def execute_query(sql: str, db_path: str = None) -> Dict[str, Any]:
    """Execute SQL query safely (SELECT statements only) and return formatted results."""
    if db_path is None:
        db_path = DB_FILE
    # Strict validation: Only allow SELECT queries to prevent database modifications
    sql_cleaned = sql.strip().upper()
    
    # Simple check for write operations
    forbidden_keywords = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "REPLACE", "TRUNCATE"]
    if any(k in sql_cleaned for k in forbidden_keywords) and not sql_cleaned.startswith("SELECT") and not sql_cleaned.startswith("WITH"):
        return {
            "success": False,
            "error": "Query rejected. For safety, only read-only queries (SELECT) are permitted."
        }

    try:
        conn = sqlite3.connect(db_path)
        # Enable row factory to get dictionary rows
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Execute query
        cursor.execute(sql)
        rows = cursor.fetchall()
        
        # Extract column names from description
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        
        # Format rows as lists of values to save payload size, or list of dicts.
        # Let's do list of dicts for easy JSON parsing
        results = []
        for row in rows:
            results.append(dict(row))
            
        conn.close()
        
        return {
            "success": True,
            "columns": columns,
            "data": results,
            "row_count": len(results)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

def import_csv_to_sqlite(csv_path: str, table_name: str, db_path: str) -> None:
    """Import a CSV file into a new SQLite database table with automatic type inference."""
    # Ensure any existing file is deleted so we start fresh
    if os.path.exists(db_path):
        try:
            os.remove(db_path)
        except Exception:
            pass

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    with open(csv_path, "r", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        try:
            headers = next(reader)
        except StopIteration:
            raise ValueError("The uploaded CSV file is empty.")

        # Sanitize headers to be valid SQLite column names
        sanitized_headers = []
        for i, h in enumerate(headers):
            clean_name = h.strip()
            # Replace spaces and non-alphanumeric with underscores
            clean_name = re.sub(r'[^a-zA-Z0-9_]', '_', clean_name)
            # Remove duplicate underscores
            clean_name = re.sub(r'_+', '_', clean_name)
            clean_name = clean_name.strip('_')
            # If empty or starts with number, prepend col_
            if not clean_name or clean_name[0].isdigit():
                clean_name = f"col_{i+1}"
            sanitized_headers.append(clean_name.lower())

        # Read all rows
        rows = list(reader)
        
        # Determine column types: integer, real, or text
        col_types = []
        for col_idx in range(len(sanitized_headers)):
            is_int = True
            is_real = True
            has_data = False
            for row in rows:
                if col_idx >= len(row):
                    continue
                val = row[col_idx].strip()
                if val == "" or val.upper() == "NULL":
                    continue
                has_data = True
                # Test integer
                if is_int:
                    try:
                        int(val)
                    except ValueError:
                        is_int = False
                # Test real
                if is_real:
                    try:
                        float(val)
                    except ValueError:
                        is_real = False
            
            if not has_data:
                col_types.append("TEXT")
            elif is_int:
                col_types.append("INTEGER")
            elif is_real:
                col_types.append("REAL")
            else:
                col_types.append("TEXT")

        # Create table DDL
        cols_ddl = []
        for col_name, col_type in zip(sanitized_headers, col_types):
            cols_ddl.append(f"{col_name} {col_type}")
        
        create_sql = f"CREATE TABLE {table_name} (\n  " + ",\n  ".join(cols_ddl) + "\n);"
        cursor.execute(create_sql)

        # Insert rows
        if rows:
            placeholders = ",".join(["?"] * len(sanitized_headers))
            insert_sql = f"INSERT INTO {table_name} VALUES ({placeholders});"
            
            # Pad or truncate rows to match column count
            cleaned_rows = []
            for row in rows:
                padded_row = [val.strip() for val in row]
                if len(padded_row) < len(sanitized_headers):
                    padded_row += [""] * (len(sanitized_headers) - len(padded_row))
                elif len(padded_row) > len(sanitized_headers):
                    padded_row = padded_row[:len(sanitized_headers)]
                
                # Replace empty values with None (which SQLite stores as NULL)
                padded_row = [None if x == "" or x.upper() == "NULL" else x for x in padded_row]
                cleaned_rows.append(padded_row)
                
            cursor.executemany(insert_sql, cleaned_rows)

        conn.commit()
        conn.close()

if __name__ == "__main__":
    # Test initialization and schema string
    print("Initializing Database...")
    init_db()
    print("Database Initialized Successfully.")
    print("\nDatabase Schema String for Gemini Prompt:")
    print(get_schema_string())
    print("\nExecuting test query:")
    res = execute_query("SELECT e.name, d.name as dept, e.salary FROM employees e JOIN departments d ON e.department_id = d.id WHERE e.salary > 100000;")
    print(res)
