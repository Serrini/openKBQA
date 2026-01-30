"""
将CSV数据导入Neo4j图数据库

用法：
    python scripts/import_to_neo4j.py [--clear]

需要.env文件配置：
    NEO4J_URI=bolt://localhost:7687
    NEO4J_USER=neo4j
    NEO4J_PASSWORD=your_password
"""
import os
import sys
import csv
import argparse
from pathlib import Path
from dotenv import dotenv_values

try:
    from neo4j import GraphDatabase
except ImportError:
    print("错误: 请先安装neo4j包: pip install neo4j")
    sys.exit(1)


def find_import_dir():
    """查找导入目录"""
    base = Path(__file__).parent.parent
    full_path = base / 'import'
    sample_path = base / 'import_sample'
    return full_path if full_path.is_dir() else sample_path


def get_neo4j_driver():
    """获取Neo4j驱动（从.env文件读取配置）"""
    # 从项目根目录读取.env文件
    base = Path(__file__).parent.parent
    env_file = base / '.env'
    
    if env_file.exists():
        env = dotenv_values(env_file)
        uri = env.get('NEO4J_URI', 'bolt://localhost:7687').strip()
        user = env.get('NEO4J_USER', 'neo4j').strip()
        password = env.get('NEO4J_PASSWORD', 'password').strip()
    else:
        print(f"警告: 未找到.env文件 ({env_file})，使用默认配置")
        uri = 'bolt://localhost:7687'
        user = 'neo4j'
        password = 'password'
    
    print(f"连接Neo4j: {uri} (用户: {user})")
    return GraphDatabase.driver(uri, auth=(user, password))


def clear_database(driver):
    """清空数据库"""
    print("清空数据库...")
    with driver.session() as session:
        session.run("MATCH (n) DETACH DELETE n")
    print("✓ 数据库已清空")


def load_nodes(driver, import_dir):
    """加载节点"""
    print("\n加载节点...")
    
    with driver.session() as session:
        # Papers
        papers_file = import_dir / 'papers.csv'
        if papers_file.exists():
            print("  加载 Paper 节点...")
            with open(papers_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                count = 0
                for row in reader:
                    session.run("""
                        CREATE (p:Paper {
                            id: $id,
                            title: $title,
                            abstract: $abstract,
                            doi: $doi,
                            journal_ref: $journal_ref,
                            source: $source
                        })
                    """, {
                        'id': row.get('id:ID(Paper)', ''),
                        'title': row.get('title', ''),
                        'abstract': row.get('abstract', ''),
                        'doi': row.get('doi', ''),
                        'journal_ref': row.get('journal_ref', ''),
                        'source': row.get('source', '')
                    })
                    count += 1
                    if count % 1000 == 0:
                        print(f"    已加载 {count} 个Paper节点...")
            print(f"  ✓ 加载了 {count} 个Paper节点")
        
        # Authors
        authors_file = import_dir / 'authors.csv'
        if authors_file.exists():
            print("  加载 Author 节点...")
            with open(authors_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                count = 0
                for row in reader:
                    session.run("""
                        CREATE (a:Author {
                            name: $name,
                            first_name: $first_name,
                            last_name: $last_name,
                            source: $source
                        })
                    """, {
                        'name': row.get('name:ID(Author)', ''),
                        'first_name': row.get('first_name', ''),
                        'last_name': row.get('last_name', ''),
                        'source': row.get('source', '')
                    })
                    count += 1
                    if count % 1000 == 0:
                        print(f"    已加载 {count} 个Author节点...")
            print(f"  ✓ 加载了 {count} 个Author节点")
        
        # Journals
        journals_file = import_dir / 'journals.csv'
        if journals_file.exists():
            print("  加载 Journal 节点...")
            with open(journals_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                count = 0
                for row in reader:
                    session.run("""
                        CREATE (j:Journal {
                            name: $name,
                            ref: $ref,
                            source: $source
                        })
                    """, {
                        'name': row.get('name:ID(Journal)', ''),
                        'ref': row.get('ref', ''),
                        'source': row.get('source', '')
                    })
                    count += 1
            print(f"  ✓ 加载了 {count} 个Journal节点")
        
        # Categories
        categories_file = import_dir / 'categories.csv'
        if categories_file.exists():
            print("  加载 Category 节点...")
            with open(categories_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                count = 0
                for row in reader:
                    session.run("""
                        CREATE (c:Category {
                            name: $name,
                            source: $source
                        })
                    """, {
                        'name': row.get('name:ID(Category)', ''),
                        'source': row.get('source', '')
                    })
                    count += 1
            print(f"  ✓ 加载了 {count} 个Category节点")


def load_relationships(driver, import_dir):
    """加载关系"""
    print("\n加载关系...")
    
    with driver.session() as session:
        # WRITES关系
        writes_file = import_dir / 'writes.csv'
        if writes_file.exists():
            print("  加载 WRITES 关系...")
            with open(writes_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                count = 0
                for row in reader:
                    session.run("""
                        MATCH (a:Author {name: $author_id})
                        MATCH (p:Paper {id: $paper_id})
                        CREATE (a)-[:WRITES {source: $source}]->(p)
                    """, {
                        'author_id': row.get(':START_ID(Author)', ''),
                        'paper_id': row.get(':END_ID(Paper)', ''),
                        'source': row.get('source', '')
                    })
                    count += 1
                    if count % 1000 == 0:
                        print(f"    已加载 {count} 个WRITES关系...")
            print(f"  ✓ 加载了 {count} 个WRITES关系")
        
        # PUBLISHED_IN关系
        published_in_file = import_dir / 'published_in.csv'
        if published_in_file.exists():
            print("  加载 PUBLISHED_IN 关系...")
            with open(published_in_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                count = 0
                for row in reader:
                    session.run("""
                        MATCH (p:Paper {id: $paper_id})
                        MATCH (j:Journal {name: $journal_id})
                        CREATE (p)-[:PUBLISHED_IN {source: $source}]->(j)
                    """, {
                        'paper_id': row.get(':START_ID(Paper)', ''),
                        'journal_id': row.get(':END_ID(Journal)', ''),
                        'source': row.get('source', '')
                    })
                    count += 1
            print(f"  ✓ 加载了 {count} 个PUBLISHED_IN关系")
        
        # BELONGS_TO关系
        belongs_to_file = import_dir / 'belongs_to.csv'
        if belongs_to_file.exists():
            print("  加载 BELONGS_TO 关系...")
            with open(belongs_to_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                count = 0
                for row in reader:
                    session.run("""
                        MATCH (p:Paper {id: $paper_id})
                        MATCH (c:Category {name: $category_id})
                        CREATE (p)-[:BELONGS_TO {source: $source}]->(c)
                    """, {
                        'paper_id': row.get(':START_ID(Paper)', ''),
                        'category_id': row.get(':END_ID(Category)', ''),
                        'source': row.get('source', '')
                    })
                    count += 1
            print(f"  ✓ 加载了 {count} 个BELONGS_TO关系")
        
        # COAUTHOR关系（使用有向关系，查询时可通过双向匹配）
        coauthor_file = import_dir / 'coauthor.csv'
        if coauthor_file.exists():
            print("  加载 COAUTHOR 关系...")
            with open(coauthor_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                count = 0
                for row in reader:
                    author1 = row.get(':START_ID(Author)', '')
                    author2 = row.get(':END_ID(Author)', '')
                    paper_id = row.get('paper_id', '')
                    source = row.get('source', '')
                    
                    # 创建有向关系（只创建一个方向，查询时使用双向匹配）
                    session.run("""
                        MATCH (a1:Author {name: $author1})
                        MATCH (a2:Author {name: $author2})
                        MERGE (a1)-[r:COAUTHOR {paper_id: $paper_id}]->(a2)
                        SET r.source = $source
                    """, {
                        'author1': author1,
                        'author2': author2,
                        'paper_id': paper_id,
                        'source': source
                    })
                    count += 1
                    if count % 1000 == 0:
                        print(f"    已加载 {count} 个COAUTHOR关系...")
            print(f"  ✓ 加载了 {count} 个COAUTHOR关系")


def create_indexes(driver):
    """创建索引"""
    print("\n创建索引...")
    with driver.session() as session:
        indexes = [
            "CREATE INDEX paper_id IF NOT EXISTS FOR (p:Paper) ON (p.id)",
            "CREATE INDEX author_name IF NOT EXISTS FOR (a:Author) ON (a.name)",
            "CREATE INDEX journal_name IF NOT EXISTS FOR (j:Journal) ON (j.name)",
            "CREATE INDEX category_name IF NOT EXISTS FOR (c:Category) ON (c.name)",
        ]
        for idx in indexes:
            try:
                session.run(idx)
            except Exception as e:
                print(f"  警告: {idx} - {e}")
    print("✓ 索引创建完成")


def main():
    parser = argparse.ArgumentParser(description='导入CSV数据到Neo4j')
    parser.add_argument('--clear', action='store_true', help='清空数据库')
    args = parser.parse_args()
    
    import_dir = find_import_dir()
    print(f"使用CSV目录: {import_dir}")
    
    driver = get_neo4j_driver()
    
    try:
        # 验证连接
        with driver.session() as session:
            session.run("RETURN 1")
        print("✓ Neo4j连接成功")
        
        if args.clear:
            clear_database(driver)
        
        # 加载数据
        load_nodes(driver, import_dir)
        load_relationships(driver, import_dir)
        create_indexes(driver)
        
        # 统计
        print("\n统计信息:")
        with driver.session() as session:
            result = session.run("MATCH (n) RETURN labels(n)[0] AS label, count(n) AS count ORDER BY label")
            for record in result:
                print(f"  {record['label']}: {record['count']}")
        
        print("\n✓ 导入完成！")
        
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        driver.close()


if __name__ == '__main__':
    main()

