import os
from .base import DatabaseClient
from .duckdb_client import DuckDBClient
from .neo4j_client import Neo4jClient


def get_db_client() -> DatabaseClient:
    db_type = os.getenv('DB_TYPE', 'duckdb').lower()
    
    if db_type == 'neo4j':
        return Neo4jClient()
    else:
        return DuckDBClient()

