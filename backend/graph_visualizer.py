"""知识图谱可视化工具"""
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from backend.db import get_db_client

# 节点类型配置
NODE_CONFIG = {
    "Paper": {"color": "#FF6B6B", "shape": "box"},
    "Author": {"color": "#4ECDC4", "shape": "dot"},
    "Journal": {"color": "#95E1D3", "shape": "diamond"},
    "Category": {"color": "#F38181", "shape": "triangle"},
}

# 关系类型配置
RELATION_CONFIG = {
    "WRITES": {"color": "#95A5A6", "width": 2},
    "PUBLISHED_IN": {"color": "#3498DB", "width": 2},
    "BELONGS_TO": {"color": "#E74C3C", "width": 2},
    "COAUTHOR": {"color": "#9B59B6", "width": 1.5},
}


def _get_node_id(value: Any, node_type: str) -> str:
    """生成节点ID"""
    if value is None:
        return ""
    return f"{node_type}:{str(value)}"


def _add_node(nodes: Dict, node_id: str, label: str, node_type: str):
    """添加节点"""
    if node_id and node_id not in nodes:
        config = NODE_CONFIG.get(node_type, {"color": "#97C2FC", "shape": "dot"})
        nodes[node_id] = {
            "id": node_id,
            "label": label[:50] + "..." if len(label) > 50 else label,
            "type": node_type,
            "color": config["color"],
            "shape": config["shape"]
        }


def _add_edge(edges: List, from_id: str, to_id: str, rel_type: str):
    """添加边"""
    if from_id and to_id:
        # 避免重复边
        edge_key = f"{from_id}->{to_id}:{rel_type}"
        if not any(e.get("_key") == edge_key for e in edges):
            config = RELATION_CONFIG.get(rel_type, {"color": "#848484", "width": 1})
            edges.append({
                "from": from_id,
                "to": to_id,
                "label": rel_type,
                "color": config["color"],
                "width": config["width"],
                "_key": edge_key
            })


def build_graph_from_query_result(rows: List[Dict[str, Any]], query_type: str = "paper") -> Dict[str, Any]:
    """从查询结果构建图数据（支持多种节点和关系类型）"""
    nodes = {}
    edges = []
    
    for row in rows:
        # 处理Paper节点
        if "paper_id" in row:
            paper_id = str(row.get("paper_id", ""))
            if paper_id:
                node_id = _get_node_id(paper_id, "Paper")
                title = row.get("title", paper_id)
                _add_node(nodes, node_id, title or paper_id, "Paper")
        
        # 处理Author节点
        if "author" in row or "author_name" in row:
            author_name = str(row.get("author") or row.get("author_name", ""))
            if author_name:
                node_id = _get_node_id(author_name, "Author")
                _add_node(nodes, node_id, author_name, "Author")
                
                # 如果有paper_id，添加WRITES关系
                if "paper_id" in row:
                    paper_id = str(row.get("paper_id", ""))
                    if paper_id:
                        paper_node_id = _get_node_id(paper_id, "Paper")
                        _add_edge(edges, node_id, paper_node_id, "WRITES")
        
        # 处理Journal节点
        if "journal" in row or "journal_name" in row or "journal_ref" in row:
            journal_name = str(row.get("journal") or row.get("journal_name") or row.get("journal_ref", ""))
            if journal_name:
                node_id = _get_node_id(journal_name, "Journal")
                _add_node(nodes, node_id, journal_name, "Journal")
                
                # 如果有paper_id，添加PUBLISHED_IN关系
                if "paper_id" in row:
                    paper_id = str(row.get("paper_id", ""))
                    if paper_id:
                        paper_node_id = _get_node_id(paper_id, "Paper")
                        _add_edge(edges, paper_node_id, node_id, "PUBLISHED_IN")
        
        # 处理Category节点
        if "category" in row or "category_name" in row:
            category_name = str(row.get("category") or row.get("category_name", ""))
            if category_name:
                node_id = _get_node_id(category_name, "Category")
                _add_node(nodes, node_id, category_name, "Category")
                
                # 如果有paper_id，添加BELONGS_TO关系
                if "paper_id" in row:
                    paper_id = str(row.get("paper_id", ""))
                    if paper_id:
                        paper_node_id = _get_node_id(paper_id, "Paper")
                        _add_edge(edges, paper_node_id, node_id, "BELONGS_TO")
        
        # 处理COAUTHOR关系（需要两个作者）
        if "author1" in row and "author2" in row:
            author1 = str(row.get("author1", ""))
            author2 = str(row.get("author2", ""))
            if author1 and author2:
                node_id1 = _get_node_id(author1, "Author")
                node_id2 = _get_node_id(author2, "Author")
                _add_node(nodes, node_id1, author1, "Author")
                _add_node(nodes, node_id2, author2, "Author")
                _add_edge(edges, node_id1, node_id2, "COAUTHOR")
    
    # 清理边的_key字段
    for edge in edges:
        edge.pop("_key", None)
    
    return {"nodes": list(nodes.values()), "edges": edges}


def get_graph_sample(limit: int = 50) -> Dict[str, Any]:
    """获取图数据样本（用于概览，包含多种关系类型）"""
    db = get_db_client()
    
    if db.get_query_language() == "cypher":
        # Neo4j查询：获取包含多种关系的样本
        query = f"""
        MATCH (a:Author)-[:WRITES]->(p:Paper)
        OPTIONAL MATCH (p)-[:PUBLISHED_IN]->(j:Journal)
        OPTIONAL MATCH (p)-[:BELONGS_TO]->(c:Category)
        RETURN a.name AS author, p.id AS paper_id, p.title AS title,
               j.name AS journal, c.name AS category
        LIMIT {limit}
        """
        rows = db.execute_query(query)
    else:
        # DuckDB查询
        query = f"""
        SELECT w.":START_ID(Author)" AS author, w.":END_ID(Paper)" AS paper_id, p.title,
               j."name:ID(Journal)" AS journal, c."name:ID(Category)" AS category
        FROM writes w
        JOIN papers p ON p."id:ID(Paper)" = w.":END_ID(Paper)"
        LEFT JOIN published_in pi ON pi.":START_ID(Paper)" = p."id:ID(Paper)"
        LEFT JOIN journals j ON j."name:ID(Journal)" = pi.":END_ID(Journal)"
        LEFT JOIN belongs_to bt ON bt.":START_ID(Paper)" = p."id:ID(Paper)"
        LEFT JOIN categories c ON c."name:ID(Category)" = bt.":END_ID(Category)"
        LIMIT {limit}
        """
        rows = db.execute_query(query)
    
    # 使用统一的构建函数
    return build_graph_from_query_result(rows, "paper")

