import os
from fastapi import FastAPI, Query, HTTPException
from typing import List, Optional
import json
import uuid

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from llm_integration.openai_client import chat_completion
from kbqa.core import DialogueManager, recognize_intent_and_entities, enhance_question_with_context
from backend.db import get_db_client
from backend.query_builder import build_query_prompt
from backend.graph_visualizer import build_graph_from_query_result, get_graph_sample

app = FastAPI(title="KBQA Backend", version="0.1.0")

dialogue_manager = DialogueManager(max_history=5)

_db_client = None


def get_db():
    global _db_client
    if _db_client is None:
        _db_client = get_db_client()
    return _db_client


def get_import_dir() -> str:
    base = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
    full_path = os.path.join(base, 'import')
    sample_path = os.path.join(base, 'import_sample')
    return full_path if os.path.isdir(full_path) else sample_path


IMPORT_DIR = get_import_dir()


@app.get("/health")
def health():
    db = get_db()
    return {
        "status": "ok",
        "import_dir": IMPORT_DIR,
        "db_type": db.get_query_language()
    }


@app.get("/graph/sample")
def graph_sample(limit: int = 50):
    return get_graph_sample(limit)


@app.get("/search")
def search(q: str = Query(..., description="关键词，匹配title/abstract"), limit: int = 10):
    """关键词搜索"""
    db = get_db()
    q_low = q.lower()
    
    if db.get_query_language() == "cypher":
        query = """
        MATCH (p:Paper)
        WHERE toLower(p.title) CONTAINS $keyword OR toLower(p.abstract) CONTAINS $keyword
        RETURN p.id AS paper_id, p.title, p.abstract, p.doi, p.journal_ref, p.source
        LIMIT $limit
        """
        params = {"keyword": q_low, "limit": limit}
    else:
        query = """
        SELECT p."id:ID(Paper)" AS paper_id, p.title, p.abstract, p.doi, p.journal_ref, p.source
        FROM papers p
        WHERE lower(p.title) LIKE '%' || ? || '%' OR lower(p.abstract) LIKE '%' || ? || '%'
        LIMIT ?
        """
        params = [q_low, q_low, limit]
    
    rows = db.execute_query(query, params)
    return rows


@app.get("/by_author")
def by_author(name: str = Query(..., description="作者名，支持模糊匹配"), limit: int = 10):
    """按作者搜索"""
    db = get_db()
    name_low = name.lower()
    
    if db.get_query_language() == "cypher":
        query = """
        MATCH (a:Author)-[:WRITES]->(p:Paper)
        WHERE toLower(a.name) CONTAINS $name
        RETURN p.id AS paper_id, a.name AS author, p.title, p.journal_ref, p.source
        LIMIT $limit
        """
        params = {"name": name_low, "limit": limit}
    else:
        query = """
        WITH cand_authors AS (
            SELECT a."name:ID(Author)" AS author_name
            FROM authors a
            WHERE lower(a."name:ID(Author)") LIKE '%' || ? || '%'
            LIMIT 50
        )
        SELECT w.":END_ID(Paper)" AS paper_id, ca.author_name AS author, p.title, p.journal_ref, p.source
        FROM writes w
        JOIN cand_authors ca ON w.":START_ID(Author)" = ca.author_name
        JOIN papers p ON p."id:ID(Paper)" = w.":END_ID(Paper)"
        LIMIT ?
        """
        params = [name_low, limit]
    
    rows = db.execute_query(query, params)
    return rows


def parse_json_block(text: str) -> dict:
    """解析JSON，支持多种格式"""
    text = text.strip()
    
    # 移除代码块标记
    if text.startswith("```"):
        parts = text.split("```")
        if len(parts) >= 3:
            text = parts[1]
            if text.startswith("json"):
                text = text[4:].strip()
            elif text.startswith("JSON"):
                text = text[4:].strip()
    
    # 尝试直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # 尝试提取JSON对象
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start:end+1])
            except json.JSONDecodeError:
                pass
        
        # 如果还是失败，尝试提取第一个完整的JSON对象
        import re
        json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass
        
        raise ValueError(f"无法解析JSON: {text[:200]}")


def build_answer_prompt(question: str, rows: list) -> str:
    """构建答案生成提示，处理日期等不可序列化类型"""
    preview = rows[:5]
    
    # 转换不可序列化的类型为字符串
    def serialize_value(v):
        if hasattr(v, 'isoformat'):  # datetime/date 对象
            return v.isoformat()
        return v
    
    serializable_preview = []
    for row in preview:
        serializable_row = {k: serialize_value(v) for k, v in row.items()}
        serializable_preview.append(serializable_row)
    
    return f"""
You are a helpful assistant. Based only on the retrieved rows, answer the question concisely.
Always cite sources as a bullet list with paper_id (and journal_ref if present).
If insufficient data, say so.

Question: {question}
Rows (first 5 shown as JSON):
{json.dumps(serializable_preview, ensure_ascii=False)}
"""


@app.post("/qa")
def qa(question: str, top_k: int = 10, session_id: str = None):
    """问答接口 - 支持上下文和多轮对话"""
    db = get_db()
    
    # 生成或使用会话ID
    if not session_id:
        session_id = str(uuid.uuid4())
    
    # 1) 构建上下文
    context_messages = dialogue_manager.build_context(session_id, question)
    
    # 2) 意图识别与实体抽取
    intent_result = recognize_intent_and_entities(question, context_messages)
    intent = intent_result.get("intent", "query")
    entities = intent_result.get("entities", {})
    clarified_question = intent_result.get("clarified_question", question)
    
    # 3) 利用上下文增强问题
    history = dialogue_manager.get_history(session_id)
    enhanced_question = enhance_question_with_context(clarified_question, history, entities)
    
    # 4) 如果有提取的关键词或分类，添加到提示
    keywords = entities.get("paper_keyword", [])
    categories = entities.get("category", [])
    
    hints = []
    if keywords:
        hints.append(f"关键词：{', '.join(keywords)}（在title/abstract中搜索）")
    if categories:
        category_patterns = []
        for cat in categories:
            cat = cat.strip()
            # 判断是否是具体分类（包含点号，如 cs.AI, cs.CV, math.CO）
            if '.' in cat:
                # 具体分类：使用精确匹配，保持原始大小写
                category_patterns.append(f"精确匹配分类: {cat}（使用 = '{cat}'，不要转换为小写）")
            else:
                # 大类分类：转换为小写并使用LIKE模式
                cat_lower = cat.lower()
                if cat_lower in ['cs', '计算机科学', 'computer science']:
                    category_patterns.append("cs.%")
                elif cat_lower in ['math', '数学', 'mathematics']:
                    category_patterns.append("math.%")
                elif cat_lower in ['physics', '物理']:
                    category_patterns.append("physics.%")
                else:
                    category_patterns.append(f"{cat_lower}.%")
        hints.append(f"分类领域：{', '.join(category_patterns)}")
    
    if hints:
        keyword_hint = f" 注意：用户明确提到了：{'; '.join(hints)}，请根据此信息生成查询。"
        enhanced_question = enhanced_question + keyword_hint
    
    # 5) 生成查询（根据数据库类型选择SQL或Cypher）
    query_lang = db.get_query_language()
    prompt = build_query_prompt(enhanced_question, query_lang, top_k)
    query_raw = chat_completion([
        {"role": "system", "content": "You output strict JSON only."},
        {"role": "user", "content": prompt},
    ])
    
    try:
        plan = parse_json_block(query_raw)
        query = plan.get("query") or plan.get("sql") or plan.get("cypher")
        if not query:
            raise ValueError("no query")
        plan["_raw_response"] = query_raw
    except Exception as e:
        error_detail = f"LLM未返回可执行查询: {e}\n原始响应: {query_raw[:500]}"
        raise HTTPException(status_code=400, detail=error_detail)

    # 6) 执行查询
    try:
        records = db.execute_query(query)[:top_k]
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"查询执行失败: {e}")

    # 7) 生成答案
    answer_messages = [
        {"role": "system", "content": "Answer in Chinese. Consider conversation context."},
        *context_messages[-3:],
        {"role": "user", "content": build_answer_prompt(enhanced_question, records)}
    ]
    answer = chat_completion(answer_messages, temperature=0.2)

    # 8) 保存对话历史
    dialogue_manager.add_message(session_id, "user", question, {"entities": entities, "intent": intent})
    dialogue_manager.add_message(session_id, "assistant", answer, {"plan": plan, "rows_count": len(records)})

    # 9) 构建图数据（用于可视化）
    graph_data = build_graph_from_query_result(records, "paper")
    
    return {
        "session_id": session_id,
        "question": question,
        "intent": intent,
        "entities": entities,
        "clarified_question": clarified_question,
        "enhanced_question": enhanced_question,
        "plan": plan,
        "query": query,
        "query_language": query_lang,
        "rows": records,
        "answer": answer,
        "graph": graph_data,
        "thinking": {
            "intent_recognition": {
                "raw_response": intent_result.get("_raw_response", ""),
                "result": {"intent": intent, "entities": entities, "clarified_question": clarified_question}
            },
            "query_generation": {
                "raw_response": plan.get("_raw_response", ""),
                "query": query,
                "purpose": plan.get("purpose", "")
            }
        }
    }


