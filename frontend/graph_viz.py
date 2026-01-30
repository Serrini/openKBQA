"""知识图谱可视化组件"""
from pyvis.network import Network
import streamlit.components.v1 as components


def visualize_graph(nodes: list, edges: list, height: str = "600px", width: str = "100%") -> str:
    """生成知识图谱可视化HTML"""
    net = Network(height=height, width=width, directed=True, bgcolor="#222222", font_color="white")
    
    # 添加节点
    for node in nodes:
        net.add_node(
            node["id"],
            label=node["label"],
            color=node.get("color", "#97c2fc"),
            title=node.get("label", node["id"]),
            shape=node.get("shape", "dot")
        )
    
    # 添加边
    for edge in edges:
        net.add_edge(
            edge["from"],
            edge["to"],
            label=edge.get("label", ""),
            color=edge.get("color", "#848484"),
            width=edge.get("width", 1)
        )
    
    # 设置物理引擎
    net.set_options("""
    {
      "physics": {
        "enabled": true,
        "stabilization": {"enabled": true, "iterations": 100},
        "barnesHut": {
          "gravitationalConstant": -2000,
          "centralGravity": 0.1,
          "springLength": 100,
          "springConstant": 0.04
        }
      }
    }
    """)
    
    # 生成HTML
    return net.generate_html()


def show_graph(nodes: list, edges: list, height: str = "600px"):
    """在Streamlit中显示知识图谱"""
    html = visualize_graph(nodes, edges, height)
    components.html(html, height=int(height.replace("px", "")))

