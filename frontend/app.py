import os
import requests
import streamlit as st
from graph_viz import show_graph

# 兼容无 secrets.toml 的场景：优先用环境变量 BACKEND_URL，否则默认本地后端
DEFAULT_BACKEND = os.environ.get("BACKEND_URL", "http://127.0.0.1:8000")

st.set_page_config(page_title="KBQA Demo", layout="wide")
st.title("学术KBQA演示")
st.caption("后端：FastAPI + DuckDB/Neo4j · 数据源：papers/authors/journals CSV · 返回含溯源 source")

with st.sidebar:
    st.subheader("后端设置")
    backend_url = st.text_input("后端地址", DEFAULT_BACKEND)
    st.caption("默认 http://127.0.0.1:8000")

tab1, tab2, tab3, tab4 = st.tabs(["关键词检索", "按作者检索", "问答(LLM)", "知识图谱"])

with tab1:
    st.subheader("关键词检索（title/abstract）")
    col1, col2 = st.columns([4,1])
    with col1:
        q = st.text_input("关键词", value="photon")
    with col2:
        limit = st.number_input("返回条数", min_value=1, max_value=100, value=10, step=1)
    if st.button("搜索", type="primary"):
        try:
            r = requests.get(f"{backend_url}/search", params={"q": q, "limit": limit}, timeout=60)
            r.raise_for_status()
            data = r.json()
            st.success(f"共返回 {len(data)} 条")
            if data:
                st.dataframe(data, use_container_width=True, hide_index=True)
        except Exception as e:
            st.error(f"请求失败：{e}")

with tab2:
    st.subheader("按作者检索（作者→论文→期刊）")
    col1, col2 = st.columns([4,1])
    with col1:
        name = st.text_input("作者名（支持模糊）", value="Theran")
    with col2:
        limit2 = st.number_input("返回条数 ", min_value=1, max_value=100, value=10, step=1, key="limit2")
    if st.button("查作者论文", type="primary"):
        try:
            r = requests.get(f"{backend_url}/by_author", params={"name": name, "limit": limit2}, timeout=60)
            r.raise_for_status()
            data = r.json()
            st.success(f"共返回 {len(data)} 条")
            if data:
                st.dataframe(data, use_container_width=True, hide_index=True)
        except Exception as e:
            st.error(f"请求失败：{e}")

with tab3:
    st.subheader("自然语言问答（支持多轮对话）")
    
    # 初始化会话
    if "session_id" not in st.session_state:
        st.session_state.session_id = None
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    
    # 显示对话历史 - 对话流式布局
    if st.session_state.chat_history:
        st.markdown("### 对话历史")
        for i, item in enumerate(st.session_state.chat_history[-5:]):  # 只显示最近5轮
            # 1. 用户问题
            with st.chat_message("user"):
                st.write(item["question"])
            
            # 2. 处理过程（可折叠）
            with st.expander("🔍 处理过程", expanded=False):
                col_proc1, col_proc2 = st.columns(2)
                
                with col_proc1:
                    st.markdown("**意图识别**")
                    if item.get("intent"):
                        st.markdown(f"意图: `{item['intent']}`")
                    if item.get("entities"):
                        st.json({"实体": item["entities"]})
                    
                    # 显示问题增强
                    if item.get("enhanced_question") and item.get("enhanced_question") != item.get("question"):
                        st.markdown("**问题增强**")
                        st.caption(f"原始: {item['question']}")
                        st.caption(f"增强: {item['enhanced_question']}")
                    
                    # LLM原始响应 - 意图识别
                    if item.get("thinking", {}).get("intent_recognition", {}).get("raw_response"):
                        st.markdown("**意图识别原始响应**")
                        st.code(item["thinking"]["intent_recognition"]["raw_response"], language="json")
                
                with col_proc2:
                    query_lang = item.get("query_language", "sql")
                    st.markdown(f"**{query_lang.upper()}生成**")
                    query = item.get("query") or item.get("sql") or item.get("cypher")
                    if query:
                        st.code(query, language=query_lang)
                    if item.get("rows"):
                        st.caption(f"返回 {len(item['rows'])} 条数据")
                    
                    # LLM原始响应 - 查询生成
                    if item.get("thinking", {}).get("query_generation", {}).get("raw_response"):
                        st.markdown(f"**{query_lang.upper()}生成原始响应**")
                        st.code(item["thinking"]["query_generation"]["raw_response"], language="json")
            
            # 3. 助手回答
            with st.chat_message("assistant"):
                st.write(item["answer"])
                
                # 显示数据详情
                if item.get("rows"):
                    with st.expander("查看数据详情", expanded=False):
                        st.dataframe(item["rows"], use_container_width=True, hide_index=True)
                
                # 显示知识图谱可视化
                if item.get("graph") and item["graph"].get("nodes"):
                    with st.expander("知识图谱可视化", expanded=False):
                        show_graph(item["graph"]["nodes"], item["graph"]["edges"], height="500px")
            
            st.divider()
    
    # 输入区域
    col1, col2 = st.columns([4, 1])
    with col1:
        q3 = st.text_input("请输入问题", value="", key="qa_input", placeholder="例如：列出包含 photon 的论文")
    with col2:
        topk = st.number_input("TopK", min_value=1, max_value=50, value=10, step=1)
    
    colA, colB = st.columns([1, 1])
    with colA:
        if st.button("提问", type="primary"):
            if not q3:
                st.warning("请输入问题")
            else:
                try:
                    params = {"question": q3, "top_k": int(topk)}
                    if st.session_state.session_id:
                        params["session_id"] = st.session_state.session_id
                    
                    r = requests.post(f"{backend_url}/qa", params=params, timeout=120)
                    r.raise_for_status()
                    resp = r.json()
                    
                    # 保存会话ID和历史
                    st.session_state.session_id = resp.get("session_id")
                    st.session_state.chat_history.append({
                        "question": q3,
                        "answer": resp.get("answer", ""),
                        "intent": resp.get("intent"),
                        "entities": resp.get("entities", {}),
                        "clarified_question": resp.get("clarified_question"),
                        "enhanced_question": resp.get("enhanced_question"),
                        "rows": resp.get("rows", []),
                        "thinking": resp.get("thinking", {}),
                        "query": resp.get("query", ""),
                        "query_language": resp.get("query_language", "sql"),
                        "graph": resp.get("graph", {}),
                        "sql": resp.get("sql", "")  # 向后兼容
                    })
                    st.rerun()
                except Exception as e:
                    st.error(f"请求失败：{e}")
    
    with colB:
        if st.button("清空对话"):
            st.session_state.session_id = None
            st.session_state.chat_history = []
            st.rerun()

with tab4:
    st.subheader("知识图谱概览")
    col1, col2 = st.columns([3, 1])
    with col1:
        limit = st.slider("显示节点数量", min_value=10, max_value=200, value=50, step=10)
    with col2:
        if st.button("刷新图谱", type="primary"):
            st.rerun()
    
    try:
        r = requests.get(f"{backend_url}/graph/sample", params={"limit": limit}, timeout=60)
        r.raise_for_status()
        graph_data = r.json()
        
        if graph_data.get("nodes"):
            st.success(f"显示 {len(graph_data['nodes'])} 个节点，{len(graph_data.get('edges', []))} 条关系")
            show_graph(graph_data["nodes"], graph_data.get("edges", []), height="700px")
        else:
            st.info("暂无图数据")
    except Exception as e:
        st.error(f"加载图谱失败：{e}")


