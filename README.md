# openKBQA 项目 - 学术知识库问答系统

基于 DuckDB/Neo4j + FastAPI + Streamlit 的学术论文知识库问答系统。

支持在DuckDB（SQL）和Neo4j（Cypher）之间无缝切换。

## 环境配置

### 1. 创建虚拟环境

```bash
python -m venv venv
```

### 2. 激活虚拟环境

**Windows:**
```bash
venv\Scripts\activate
```

**Linux/Mac:**
```bash
source venv/bin/activate
```

### 3. 安装依赖

```bash
pip install -r requirements.txt python-dotenv
```

**依赖说明：**
- 基础依赖：FastAPI, Streamlit, DuckDB 等
- Neo4j支持：`neo4j==5.20.0`（已包含在requirements.txt中）
- 如果只使用DuckDB，Neo4j相关依赖不会影响使用

## 启动服务

### 推荐方式：分别启动（方便查看日志）

打开**两个终端窗口**，都先激活虚拟环境，然后分别执行：

**终端1 - 启动后端服务：**
```bash
uvicorn backend.app:app --host 127.0.0.1 --port 8000 --reload
```

如果app.py里面import db包有问题，手动export环境变量：
```
export PYTHONPATH="$(pwd):$(pwd)/backend"
```

windows的powershell环境中需要python -m方式启动
```bash
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000 --reload
```

**终端2 - 启动前端服务：**
```bash
streamlit run frontend/app.py --server.port 8501
```

### 其他启动方式

**后台启动（Linux/Mac）：**
```bash
# 后端
nohup uvicorn backend.app:app --host 127.0.0.1 --port 8000 --reload > backend.log 2>&1 &

# 前端
nohup streamlit run frontend/app.py --server.port 8501 > frontend.log 2>&1 &

# 查看日志
tail -f backend.log
tail -f frontend.log
```

## 访问地址

- **前端界面**: http://localhost:8501
- **后端 API**: http://127.0.0.1:8000
- **API 文档**: http://127.0.0.1:8000/docs

## 停止服务

### 前台运行的服务

在对应的终端窗口按 `Ctrl + C`

### 后台运行的服务

**Linux/Mac:**
```bash
# 查找进程
ps aux | grep uvicorn
ps aux | grep streamlit

# 或通过端口查找
lsof -i :8000  # 后端
lsof -i :8501  # 前端

# 终止进程
kill <PID>

# 或强制终止所有相关进程
pkill -f uvicorn
pkill -f streamlit
```

**Windows:**
```powershell
# 查找进程
netstat -ano | findstr :8000
netstat -ano | findstr :8501

# 终止进程（使用上面找到的 PID）
taskkill /F /PID <PID>
```

## 功能介绍

### 1. 关键词检索
在论文标题和摘要中搜索关键词，支持模糊匹配。

### 2. 按作者检索
根据作者名查找相关论文，支持模糊匹配。

### 3. 智能问答（需配置 OpenAI API）
使用自然语言提问，系统会：
1. 通过 LLM 生成查询（SQL或Cypher，取决于数据库类型）
2. 执行查询获取数据
3. 生成自然语言答案
4. 提供数据溯源

## 配置 OpenAI API（可选）

如需使用智能问答功能，在项目根目录创建 `.env` 文件：

```env
OPENAI_API_KEY=your-api-key-here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
```

## 项目结构

```
.
├── backend/              # FastAPI 后端
│   └── app.py           # 主应用
├── frontend/             # Streamlit 前端
│   └── app.py           # 前端界面
├── llm_integration/      # LLM 集成
│   └── openai_client.py
├── data/                 # 数据库文件
│   └── data.duckdb      # DuckDB 数据库
├── import_sample/        # 示例数据 CSV
├── scripts/              # 工具脚本
│   ├── build_duckdb.py   # 构建DuckDB数据库
│   └── import_to_neo4j.py # 导入数据到Neo4j
├── backend/              # FastAPI 后端
│   ├── db/              # 数据库抽象层
│   │   ├── base.py      # 抽象基类
│   │   ├── duckdb_client.py  # DuckDB客户端
│   │   ├── neo4j_client.py   # Neo4j客户端
│   │   └── factory.py   # 工厂函数
│   ├── query_builder.py # 查询生成器
│   └── app.py           # 主应用
├── requirements.txt      # Python 依赖
└── README.md            # 本文件
```

## 数据库表结构

- **papers** - 论文表
  - `id:ID(Paper)`, title, abstract, doi, journal_ref, submitter, update_date, source
  
- **authors** - 作者表
  - `name:ID(Author)`, first_name, last_name, source
  
- **journals** - 期刊表
  - `name:ID(Journal)`, ref, source
  
- **writes** - 作者-论文关系表
  - `:START_ID(Author)`, `:END_ID(Paper)`, source
  
- **published_in** - 论文-期刊关系表
  - `:START_ID(Paper)`, `:END_ID(Journal)`, source

## 技术栈

- **后端**: FastAPI + DuckDB/Neo4j + Uvicorn
- **前端**: Streamlit
- **LLM**: OpenAI API（可选）
- **数据源**: arXiv 学术论文数据
- **数据库**: 支持DuckDB（SQL）和Neo4j（Cypher）无缝切换

## 数据库配置

项目支持在DuckDB和Neo4j之间无缝切换。

### 使用DuckDB（默认）

无需额外配置，直接启动服务即可。系统会自动使用DuckDB数据库。

### 使用Neo4j

#### 1. 安装Neo4j

1. 创建 docker-compose.yml
<BASH>
mkdir neo4j-docker && cd neo4j-docker
nano docker-compose.yml
内容如下：

```
version: '3'
services:
  neo4j:
    image: neo4j:latest
    container_name: neo4j
    ports:
      - "7474:7474"
      - "7687:7687"
    volumes:
      - ./data:/data
      - ./logs:/logs
      - ./import:/var/lib/neo4j/import
    environment:
      - NEO4J_AUTH=neo4j/your_secure_password  # 替换为你的密码
      - NEO4J_dbms_memory_heap_max__size=2G    # 限制堆内存（按需调整）
    restart: unless-stopped
```

2. 启动服务
```docker-compose up -d```

3. 访问 Neo4j
打开浏览器进入： http://localhost:7474

   
#### 2. 配置环境变量

在项目根目录创建或编辑 `.env` 文件：

```env
# 数据库类型：duckdb 或 neo4j
DB_TYPE=neo4j

# Neo4j连接配置
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password
```

#### 3. 导入数据到Neo4j

首次使用Neo4j前，需要将CSV数据导入到Neo4j：

```bash
# 导入数据（会清空现有数据）
python scripts/import_to_neo4j.py --clear

# 或不清空，直接追加
python scripts/import_to_neo4j.py
```

导入过程会显示进度，包括：
- 节点创建（Paper, Author, Journal, Category）
- 关系创建（WRITES, PUBLISHED_IN, BELONGS_TO, COAUTHOR）
- 索引创建

#### 4. 验证连接

启动后端服务后，访问健康检查接口：

```bash
curl http://127.0.0.1:8000/health
```

返回结果中 `db_type` 应为 `"cypher"`，表示已成功切换到Neo4j。

#### 5. 查询语言

- **DuckDB**: 使用SQL查询
- **Neo4j**: 使用Cypher查询

系统会根据 `DB_TYPE` 自动选择对应的查询语言，LLM会自动生成SQL或Cypher查询。

#### Neo4j使用注意事项

1. **确保Neo4j服务运行**：使用前确保Neo4j数据库已启动
2. **连接信息正确**：检查 `.env` 文件中的连接信息是否正确
3. **数据导入时间**：数据量较大时，导入可能需要一些时间
4. **性能差异**：
   - Neo4j适合图遍历查询（多跳关系查询）
   - DuckDB适合聚合统计查询
5. **切换数据库**：修改 `.env` 中的 `DB_TYPE` 后重启服务即可切换

## 故障排除

### 端口被占用

查看并终止占用端口的进程（见"停止服务"章节）

### 缺少依赖

```bash
pip install -r requirements.txt python-dotenv
```

### 虚拟环境问题

```bash
# 删除旧环境
rm -rf venv          # Linux/Mac
rmdir /s /q venv     # Windows

# 重新创建
python -m venv venv
```

### 数据库文件不存在

**DuckDB**: 如果 `data/data.duckdb` 不存在，后端会自动从 `import_sample/` 目录加载 CSV 文件到内存。

**Neo4j**: 如果连接失败，检查：
1. Neo4j服务是否启动
2. `.env` 文件中的连接信息是否正确
3. 是否已导入数据（运行 `python scripts/import_to_neo4j.py --clear`）

### Neo4j连接失败

```bash
# 检查Neo4j服务状态
# Neo4j Desktop: 查看数据库是否运行
# Docker: docker ps | grep neo4j

# 测试连接
python -c "from neo4j import GraphDatabase; driver = GraphDatabase.driver('bolt://localhost:7687', auth=('neo4j', 'your_password')); driver.verify_connectivity(); print('连接成功')"
```

## 开发说明

- 后端使用 `--reload` 参数支持热重载，修改代码自动重启
- 前端 Streamlit 支持自动检测文件变化并提示重新运行
- 建议使用两个终端分别运行前后端，方便查看各自的日志输出
