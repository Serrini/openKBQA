"""
KBQA核心模块 - 意图识别、实体识别、对话管理
"""
import json
from typing import List, Dict, Optional
from llm_integration.openai_client import chat_completion


class DialogueManager:
    """对话管理器 - 维护上下文"""
    
    def __init__(self, max_history: int = 5):
        self.sessions: Dict[str, List[Dict]] = {}
        self.max_history = max_history
    
    def get_history(self, session_id: str) -> List[Dict]:
        """获取对话历史"""
        return self.sessions.get(session_id, [])
    
    def add_message(self, session_id: str, role: str, content: str, metadata: Dict = None):
        """添加消息到历史"""
        if session_id not in self.sessions:
            self.sessions[session_id] = []
        
        msg = {"role": role, "content": content}
        if metadata:
            msg["metadata"] = metadata
        
        self.sessions[session_id].append(msg)
        
        # 保持历史不超过max_history
        if len(self.sessions[session_id]) > self.max_history * 2:
            self.sessions[session_id] = self.sessions[session_id][-self.max_history * 2:]
    
    def build_context(self, session_id: str, current_question: str) -> List[Dict]:
        """构建带上下文的对话列表"""
        history = self.get_history(session_id)
        messages = []
        
        # 添加系统提示（包含历史信息摘要）
        if history:
            recent = history[-4:]  # 最近2轮对话
            context_summary = "\n".join([
                f"{'用户' if msg['role']=='user' else '助手'}: {msg['content'][:100]}"
                for msg in recent
            ])
            system_msg = f"""你是知识图谱问答助手。以下是最近的对话上下文：
{context_summary}

请结合上下文理解用户当前问题。"""
        else:
            system_msg = "你是知识图谱问答助手。"
        
        messages.append({"role": "system", "content": system_msg})
        
        # 添加历史对话（只保留最近几轮）
        for msg in history[-self.max_history * 2:]:
            messages.append({"role": msg["role"], "content": msg["content"]})
        
        # 添加当前问题
        messages.append({"role": "user", "content": current_question})
        
        return messages


def recognize_intent_and_entities(question: str, context: List[Dict] = None) -> Dict:
    """意图识别与实体抽取，返回结果和原始LLM响应"""
    prompt = f"""分析用户问题，识别意图和实体。

问题类型：
- query: 简单查询（如"列出包含X的论文"、"找到X领域的论文"）
- comparison: 比较查询（如"比较A和B的论文"）
- statistical: 统计查询（如"有多少篇关于X的论文"、"X领域论文最多的作者是谁"、"统计X领域的论文数量"）
- relationship: 关系查询（如"X和Y有什么关系"）

实体类型：
- paper_keyword: 论文关键词、领域、主题（如"photon", "quantum", "CSV", "AI", "机器学习"等）
- category: 论文分类领域（如"CS"/"计算机科学"→"cs", "数学"→"math", "物理"→"physics"等）
  * 具体分类：cs.CV, cs.AI, cs.IT, math.CO等，直接提取完整分类名（如"cs.CV"）
- author_name: 作者名
- journal_name: 期刊名

注意：
- "X领域"、"X相关"、"关于X"等表述中的X应提取
- 领域名称映射：
  * "CS"/"计算机科学"/"cs领域" → category: "cs"
  * "数学"/"math领域" → category: "math"
  * "物理"/"physics领域" → category: "physics"
  * 具体分类（如"cs.CV"、"cs.AI"）→ category: "cs.CV"（保留完整分类名）
  * 其他具体关键词（如"photon", "AI"）→ paper_keyword
- 如果同时提到领域和关键词，两者都要提取

返回JSON格式：
{{"intent": "query|comparison|statistical|relationship", "entities": {{"paper_keyword": [], "category": [], "author_name": [], "journal_name": []}}, "clarified_question": "澄清后的完整问题（将'X领域'转换为'关于X的论文'）"}}

问题：{question}
"""
    
    messages = [{"role": "user", "content": prompt}]
    if context:
        messages = context[:-1] + messages  # 保留上下文，替换最后的问题
    
    raw_response = chat_completion(messages, temperature=0.1)
    
    try:
        # 尝试解析JSON
        result = raw_response.strip()
        if result.startswith("```"):
            # 移除代码块标记
            result = result.split("```")[1]
            if result.startswith("json"):
                result = result[4:]
        parsed = json.loads(result)
        parsed["_raw_response"] = raw_response  # 保存原始响应
        return parsed
    except Exception:
        # 默认返回
        return {
            "intent": "query",
            "entities": {},
            "clarified_question": question,
            "_raw_response": raw_response
        }


def enhance_question_with_context(question: str, history: List[Dict], entities: Dict) -> str:
    """利用上下文和实体增强问题"""
    if not history:
        return question
    
    # 提取历史中的实体引用
    recent_entities = []
    for msg in history[-4:]:
        if msg.get("metadata", {}).get("entities"):
            recent_entities.extend([
                str(e) for entity_list in msg["metadata"]["entities"].values()
                for e in entity_list
            ])
    
    # 如果当前问题缺少实体但历史中有，尝试补充
    if not any(entities.values()) and recent_entities:
        context_hint = f"（参考上下文：{', '.join(set(recent_entities[:3]))}）"
        return f"{question} {context_hint}"
    
    return question

