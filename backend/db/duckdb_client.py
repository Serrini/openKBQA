"""DuckDB客户端实现"""
import os
import duckdb
from typing import List, Dict, Any, Optional
from .base import DatabaseClient


class DuckDBClient(DatabaseClient):
    """DuckDB客户端"""
    
    def __init__(self):
        self.conn = None
        self._initialized = False
    
    def _init_connection(self):
        """初始化连接"""
        if self._initialized:
            return
        
        base = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir, os.pardir))
        import_dir = os.path.join(base, 'import') if os.path.isdir(os.path.join(base, 'import')) else os.path.join(base, 'import_sample')
        db_file = os.path.join(base, 'data', 'data.duckdb')
        
        try:
            if os.path.isfile(db_file):
                self.conn = duckdb.connect(database=db_file, read_only=True)
                self.conn.execute("PRAGMA threads=4;")
            else:
                self.conn = duckdb.connect(database=':memory:')
                self.conn.execute("PRAGMA threads=4;")
                # 加载CSV到内存表
                csv_path = lambda name: os.path.join(import_dir, f'{name}.csv').replace('\\', '/')
                self.conn.execute(f"CREATE OR REPLACE TABLE papers AS SELECT * FROM read_csv_auto('{csv_path('papers')}', HEADER=TRUE);")
                self.conn.execute(f"CREATE OR REPLACE TABLE authors AS SELECT * FROM read_csv_auto('{csv_path('authors')}', HEADER=TRUE);")
                self.conn.execute(f"CREATE OR REPLACE TABLE journals AS SELECT * FROM read_csv_auto('{csv_path('journals')}', HEADER=TRUE);")
                self.conn.execute(f"CREATE OR REPLACE TABLE writes AS SELECT * FROM read_csv_auto('{csv_path('writes')}', HEADER=TRUE);")
                self.conn.execute(f"CREATE OR REPLACE TABLE published_in AS SELECT * FROM read_csv_auto('{csv_path('published_in')}', HEADER=TRUE);")
                if os.path.exists(csv_path('categories')):
                    self.conn.execute(f"CREATE OR REPLACE TABLE categories AS SELECT * FROM read_csv_auto('{csv_path('categories')}', HEADER=TRUE);")
                if os.path.exists(csv_path('belongs_to')):
                    self.conn.execute(f"CREATE OR REPLACE TABLE belongs_to AS SELECT * FROM read_csv_auto('{csv_path('belongs_to')}', HEADER=TRUE);")
                if os.path.exists(csv_path('coauthor')):
                    self.conn.execute(f"CREATE OR REPLACE TABLE coauthor AS SELECT * FROM read_csv_auto('{csv_path('coauthor')}', HEADER=TRUE);")
            self._initialized = True
        except Exception as e:
            raise RuntimeError(f"DuckDB初始化失败: {e}")
    
    def execute_query(self, query: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """执行SQL查询"""
        if not self._initialized:
            self._init_connection()
        
        try:
            if params:
                if isinstance(params, dict):
                    param_list = []
                    for key in params.keys():
                        if key in query:
                            param_list.append(params[key])
                    if not param_list:
                        param_list = list(params.values())
                    result = self.conn.execute(query, param_list)
                else:
                    result = self.conn.execute(query, params)
            else:
                result = self.conn.execute(query)
            
            cols = [d[0] for d in result.description]
            rows = result.fetchall()
            return [dict(zip(cols, r)) for r in rows]
        except Exception as e:
            raise RuntimeError(f"SQL执行失败: {e}")
    
    def get_query_language(self) -> str:
        return "sql"
    
    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None
            self._initialized = False

