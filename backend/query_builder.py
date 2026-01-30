"""查询生成提示词构建器"""
from typing import Dict


def build_sql_schema_hint() -> str:
    """SQL Schema提示"""
    return """
Tables and columns (DuckDB):
- papers(id:ID(Paper), title, abstract, doi, journal_ref, submitter, update_date, source)
- authors(name:ID(Author), first_name, last_name, source)
- writes(:START_ID(Author), :END_ID(Paper), source) - 作者与论文的关系
- journals(name:ID(Journal), ref, source)
- published_in(:START_ID(Paper), :END_ID(Journal), source) - 论文与期刊的关系
- categories(name:ID(Category), source) - 论文分类，如cs.AI, cs.IT, math.CO等
- belongs_to(:START_ID(Paper), :END_ID(Category), source) - 论文与分类的关系
- coauthor(:START_ID(Author), :END_ID(Author), paper_id, source) - 作者之间的合作关系

Notes:
- Use lower(...) and LIKE for keyword matching.
- Join writes to link authors→papers; published_in to link papers→journals.
- Join belongs_to and categories to find papers by category/domain.
- Join coauthor to find coauthors (合作关系是双向的，需要查询 :START_ID 或 :END_ID).
- Category format: cs.* (computer science), math.*, physics.*, etc. Specific categories: cs.CV, cs.AI, cs.IT, etc.
- For domain queries (like "CS领域"), use: JOIN belongs_to bt ON p."id:ID(Paper)" = bt.":START_ID(Paper)" JOIN categories c ON bt.":END_ID(Category)" = c."name:ID(Category)" WHERE c."name:ID(Category)" LIKE 'cs.%'
- For specific category queries (like "cs.AI" or "cs.CV"), use EXACT MATCH with original case: WHERE c."name:ID(Category)" = 'cs.AI' (NOT 'cs.ai' or LIKE 'cs.ai.%')
- IMPORTANT: Category names are case-sensitive! Use exact match (=) for specific categories, preserve original case (e.g., 'cs.AI' not 'cs.ai')
- For statistical queries (count, max, top-N):
  * Use COUNT, GROUP BY, ORDER BY DESC, LIMIT
  * Example: "最多" → ORDER BY COUNT(...) DESC LIMIT 1
  * Example: "统计数量" → SELECT COUNT(...)
- For coauthor queries: JOIN coauthor co ON (a."name:ID(Author)" = co.":START_ID(Author)" OR a."name:ID(Author)" = co.":END_ID(Author)")
- Always LIMIT rows (e.g., 20) for list queries, but for statistical queries (top-1, count), LIMIT may be 1 or omitted.
"""


def build_cypher_schema_hint() -> str:
    """Cypher Schema提示"""
    return """
Neo4j Graph Schema:
- Nodes:
  * Paper: {id, title, abstract, doi, journal_ref, source}
  * Author: {name, first_name, last_name, source}
  * Journal: {name, ref, source}
  * Category: {name, source}
- Relationships:
  * (Author)-[:WRITES]->(Paper)
  * (Paper)-[:PUBLISHED_IN]->(Journal)
  * (Paper)-[:BELONGS_TO]->(Category)
  * (Author)-[:COAUTHOR]-(Author) - bidirectional

Notes:
- Use toLower() and CONTAINS for keyword matching in Cypher.
- MATCH patterns: (a:Author)-[:WRITES]->(p:Paper) for author-paper relationships.
- Use WHERE for filtering: WHERE toLower(p.title) CONTAINS 'keyword'
- For domain category queries (like "CS领域"): MATCH (p:Paper)-[:BELONGS_TO]->(c:Category) WHERE c.name STARTS WITH 'cs.'
- For specific category queries (like "cs.AI" or "cs.CV"): MATCH (p:Paper)-[:BELONGS_TO]->(c:Category {name: 'cs.AI'}) - use exact match with original case
- IMPORTANT: Category names are case-sensitive! Use exact match ({name: 'cs.AI'}) for specific categories, preserve original case
- For coauthor queries: MATCH (a1:Author)-[:COAUTHOR]-(a2:Author) WHERE a1.name = 'X' RETURN a2.name
- For statistical queries: RETURN count(p) AS count, or RETURN a.name, count(p) AS paper_count ORDER BY paper_count DESC LIMIT 1
- Always use LIMIT for list queries, but for statistical queries (top-1, count), LIMIT may be 1 or omitted.
"""


def build_sql_prompt(question: str, top_k: int = 10) -> str:
    """构建SQL生成提示"""
    return f"""
You are a data expert. Generate a single SQL for DuckDB to answer the user's question using the given schema.
Return ONLY a JSON object with fields: query (string), columns (array of strings), purpose (short string).
Top-k rows: {top_k}.

Important rules:
1. When searching for keywords/domains/fields:
   - ALWAYS search in BOTH title AND abstract using LIKE with wildcards (%)
   - Use lower() for case-insensitive matching
   - Example: "CSV领域" → search for '%csv%' in title/abstract

2. SQL format:
   - Always use: WHERE lower(p.title) LIKE '%keyword%' OR lower(p.abstract) LIKE '%keyword%'
   - Include paper_id, title, abstract (if needed), journal_ref, source in SELECT
   - Always add LIMIT {top_k}

Schema:
{build_sql_schema_hint()}

Examples:
Q: Find papers about photon.
{{"query":"SELECT p.\"id:ID(Paper)\" AS paper_id, p.title, p.abstract, p.journal_ref, p.source FROM papers p WHERE lower(p.title) LIKE '%photon%' OR lower(p.abstract) LIKE '%photon%' LIMIT {top_k}", "columns":["paper_id","title","abstract","journal_ref","source"], "purpose":"keyword search"}}

Q: 帮我找到一些CS领域的论文.
{{"query":"SELECT p.\"id:ID(Paper)\" AS paper_id, p.title, p.abstract, p.journal_ref, p.source FROM papers p JOIN belongs_to bt ON p.\"id:ID(Paper)\" = bt.\":START_ID(Paper)\" JOIN categories c ON bt.\":END_ID(Category)\" = c.\"name:ID(Category)\" WHERE c.\"name:ID(Category)\" LIKE 'cs.%' LIMIT {top_k}", "columns":["paper_id","title","abstract","journal_ref","source"], "purpose":"category search"}}

Q: 列出cs.AI领域的论文.
{{"query":"SELECT p.\"id:ID(Paper)\" AS paper_id, p.title, p.abstract, p.journal_ref, p.source FROM papers p JOIN belongs_to bt ON p.\"id:ID(Paper)\" = bt.\":START_ID(Paper)\" JOIN categories c ON bt.\":END_ID(Category)\" = c.\"name:ID(Category)\" WHERE c.\"name:ID(Category)\" = 'cs.AI' LIMIT {top_k}", "columns":["paper_id","title","abstract","journal_ref","source"], "purpose":"specific category search"}}

Q: cs.CV领域，paper最多的作者是谁.
{{"query":"SELECT w.\":START_ID(Author)\" AS author_name, COUNT(DISTINCT w.\":END_ID(Paper)\") AS paper_count FROM writes w JOIN belongs_to bt ON w.\":END_ID(Paper)\" = bt.\":START_ID(Paper)\" JOIN categories c ON bt.\":END_ID(Category)\" = c.\"name:ID(Category)\" WHERE c.\"name:ID(Category)\" = 'cs.CV' GROUP BY w.\":START_ID(Author)\" ORDER BY paper_count DESC LIMIT 1", "columns":["author_name","paper_count"], "purpose":"statistical query"}}

Now the real question:
Q: {question}
"""


def build_cypher_prompt(question: str, top_k: int = 10) -> str:
    """构建Cypher生成提示"""
    return f"""
You are a data expert. Generate a single Cypher query for Neo4j to answer the user's question using the given schema.
Return ONLY a JSON object with fields: query (string), columns (array of strings), purpose (short string).
Top-k rows: {top_k}.

Important rules:
1. When searching for keywords/domains/fields:
   - ALWAYS search in BOTH title AND abstract using CONTAINS
   - Use toLower() for case-insensitive matching
   - Example: "CSV领域" → WHERE toLower(p.title) CONTAINS 'csv' OR toLower(p.abstract) CONTAINS 'csv'

2. Cypher format:
   - Use MATCH patterns: MATCH (p:Paper) WHERE ...
   - Return specific fields: RETURN p.id AS paper_id, p.title, p.abstract, p.journal_ref, p.source
   - Always add LIMIT {top_k}

Schema:
{build_cypher_schema_hint()}

Examples:
Q: Find papers about photon.
{{"query":"MATCH (p:Paper) WHERE toLower(p.title) CONTAINS 'photon' OR toLower(p.abstract) CONTAINS 'photon' RETURN p.id AS paper_id, p.title, p.abstract, p.journal_ref, p.source LIMIT {top_k}", "columns":["paper_id","title","abstract","journal_ref","source"], "purpose":"keyword search"}}

Q: 帮我找到一些CS领域的论文.
{{"query":"MATCH (p:Paper)-[:BELONGS_TO]->(c:Category) WHERE c.name STARTS WITH 'cs.' RETURN p.id AS paper_id, p.title, p.abstract, p.journal_ref, p.source LIMIT {top_k}", "columns":["paper_id","title","abstract","journal_ref","source"], "purpose":"category search"}}

Q: 列出cs.AI领域的论文.
{{"query":"MATCH (p:Paper)-[:BELONGS_TO]->(c:Category {{name: 'cs.AI'}}) RETURN p.id AS paper_id, p.title, p.abstract, p.journal_ref, p.source LIMIT {top_k}", "columns":["paper_id","title","abstract","journal_ref","source"], "purpose":"specific category search"}}

Q: cs.CV领域，paper最多的作者是谁.
{{"query":"MATCH (a:Author)-[:WRITES]->(p:Paper)-[:BELONGS_TO]->(c:Category {{name: 'cs.CV'}}) RETURN a.name AS author_name, count(DISTINCT p) AS paper_count ORDER BY paper_count DESC LIMIT 1", "columns":["author_name","paper_count"], "purpose":"statistical query"}}

Now the real question:
Q: {question}
"""


def build_query_prompt(question: str, query_language: str, top_k: int = 10) -> str:
    """根据查询语言类型构建提示"""
    if query_language == "cypher":
        return build_cypher_prompt(question, top_k)
    else:
        return build_sql_prompt(question, top_k)

