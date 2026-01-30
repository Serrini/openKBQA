# 数据库切换说明

项目现在支持在DuckDB和Neo4j之间无缝切换。

## 配置方式

通过环境变量 `DB_TYPE` 选择数据库类型：

### 使用DuckDB（默认）

```bash
# .env 文件或环境变量
DB_TYPE=duckdb  # 或不设置（默认）
```

### 使用Neo4j

```bash
# .env 文件
DB_TYPE=neo4j
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password
```

## Neo4j数据导入

首次使用Neo4j前，需要导入数据：

```bash
# 1. 安装依赖
pip install neo4j

# 2. 设置环境变量
export NEO4J_URI=bolt://localhost:7687
export NEO4J_USER=neo4j
export NEO4J_PASSWORD=your_password

# 3. 导入数据（会清空现有数据）
python scripts/import_to_neo4j.py --clear

# 或不清空，直接追加
python scripts/import_to_neo4j.py
```

## 查询语言

- **DuckDB**: 使用SQL查询
- **Neo4j**: 使用Cypher查询

系统会根据 `DB_TYPE` 自动选择对应的查询语言生成提示词。

## 注意事项

1. Neo4j需要先启动服务（Neo4j Desktop或Docker）
2. 确保Neo4j连接信息正确
3. 数据导入可能需要一些时间，取决于数据量大小

