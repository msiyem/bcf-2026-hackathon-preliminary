import psycopg2
from psycopg2.extras import RealDictCursor
from config import Config

class Database:
    def __init__(self):
        self.connection = None
        self.schema_cache = None
    
    def connect(self):
        """database connection"""
        try:
            self.connection = psycopg2.connect(
                host=Config.DB_HOST,
                port=Config.DB_PORT,
                database=Config.DB_NAME,
                user=Config.DB_USER,
                password=Config.DB_PASSWORD
            )
            return True
        except Exception as e:
            print(f"Database connection error: {e}")
            return False
    
    def is_connected(self):
        if not self.connection:
            return False
        try:
            cursor = self.connection.cursor()
            cursor.execute("SELECT 1")
            cursor.close()
            return True
        except:
            return False
    
    def get_schema_info(self):
        if self.schema_cache:
            return self.schema_cache
        
        try:
            cursor = self.connection.cursor(cursor_factory=RealDictCursor)
            
            cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                ORDER BY table_name
            """)
            tables = [row['table_name'] for row in cursor.fetchall()]
            
            schema_info = {}
            
            for table in tables:
                cursor.execute("""
                    SELECT 
                        column_name, 
                        data_type,
                        is_nullable,
                        column_default
                    FROM information_schema.columns 
                    WHERE table_schema = 'public' 
                    AND table_name = %s
                    ORDER BY ordinal_position
                """, (table,))
                
                columns = cursor.fetchall()
                
                cursor.execute("""
                    SELECT
                        kcu.column_name,
                        ccu.table_name AS foreign_table_name,
                        ccu.column_name AS foreign_column_name
                    FROM information_schema.table_constraints AS tc
                    JOIN information_schema.key_column_usage AS kcu
                        ON tc.constraint_name = kcu.constraint_name
                        AND tc.table_schema = kcu.table_schema
                    JOIN information_schema.constraint_column_usage AS ccu
                        ON ccu.constraint_name = tc.constraint_name
                        AND ccu.table_schema = tc.table_schema
                    WHERE tc.constraint_type = 'FOREIGN KEY'
                    AND tc.table_name = %s
                """, (table,))
                
                foreign_keys = cursor.fetchall()
                
                schema_info[table] = {
                    'columns': [dict(col) for col in columns],
                    'foreign_keys': [dict(fk) for fk in foreign_keys]
                }
            
            cursor.close()
            self.schema_cache = schema_info
            return schema_info
            
        except Exception as e:
            print(f"Error getting schema: {e}")
            return {}
    
    def format_schema_for_llm(self):
        schema_info = self.get_schema_info()
        
        schema_text = "Database Schema:\n\n"
        
        for table_name, table_info in schema_info.items():
            schema_text += f"Table: {table_name}\n"
            schema_text += "Columns:\n"
            
            for col in table_info['columns']:
                nullable = "NULL" if col['is_nullable'] == 'YES' else "NOT NULL"
                schema_text += f"  - {col['column_name']} ({col['data_type']}) {nullable}\n"
            
            if table_info['foreign_keys']:
                schema_text += "Foreign Keys:\n"
                for fk in table_info['foreign_keys']:
                    schema_text += f"  - {fk['column_name']} -> {fk['foreign_table_name']}.{fk['foreign_column_name']}\n"
            
            schema_text += "\n"
        
        return schema_text
    
    def execute_query(self, sql):
        try:
            cursor = self.connection.cursor()
            cursor.execute(sql)
            
            if cursor.description:
                columns = [desc[0] for desc in cursor.description]
                rows = cursor.fetchall()
                cursor.close()
                return {'columns': columns, 'rows': rows}
            else:
                cursor.close()
                return {'columns': [], 'rows': []}
                
        except Exception as e:
            print(f"Query execution error: {e}")
            raise e
    
    def close(self):
        if self.connection:
            self.connection.close()

db = Database()
