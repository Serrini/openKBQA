"""Neo4j客户端实现"""
import os
from typing import List, Dict, Any, Optional
from pathlib import Path
from dotenv import dotenv_values
from .base import DatabaseClient

try:
    from neo4j import GraphDatabase
except ImportError:
    GraphDatabase = None


class Neo4jClient(DatabaseClient):
    """Neo4j客户端"""
    
    def __init__(self):
        if GraphDatabase is None:
            raise RuntimeError("neo4j包未安装，请运行: pip install neo4j")
        
        # 从项目根目录的.env文件读取配置
        base = Path(__file__).parent.parent.parent
        env_file = base / '.env'
        
        if env_file.exists():
            env = dotenv_values(env_file)
            uri = env.get('NEO4J_URI', 'bolt://localhost:7687').strip()
            user = env.get('NEO4J_USER', 'neo4j').strip()
            password = env.get('NEO4J_PASSWORD', 'password').strip()
        else:
            raise RuntimeError(f"未找到.env文件 ({env_file})，请创建并配置Neo4j连接信息")
        
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self._verify_connection()
    
    def _verify_connection(self):
        """验证连接"""
        try:
            with self.driver.session() as session:
                session.run("RETURN 1")
        except Exception as e:
            raise RuntimeError(f"Neo4j连接失败: {e}")
    
    def execute_query(self, query: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """执行Cypher查询"""
        try:
            with self.driver.session() as session:
                result = session.run(query, params or {})
                records = []
                for record in result:
                    # 将Record对象转换为字典
                    records.append(dict(record))
                return records
        except Exception as e:
            raise RuntimeError(f"Cypher执行失败: {e}")
    
    def get_query_language(self) -> str:
        return "cypher"
    
    def close(self):
        if self.driver:
            self.driver.close()

