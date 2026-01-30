import os
import sys
import duckdb

"""
将 CSV 一次性固化为 DuckDB 文件，运行时只读该库以避免文件锁。
优先使用 ./import 下的全量CSV，否则使用 ./import_sample。
输出：./data/data.duckdb （自动创建目录）。
用法：
    python scripts/build_duckdb.py
"""

try:
    sys.stdout.reconfigure(encoding='utf-8')
except:
    pass


def find_import_dir() -> str:
    base = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
    full_path = os.path.join(base, 'import')
    sample_path = os.path.join(base, 'import_sample')
    return full_path if os.path.isdir(full_path) else sample_path


def main():
    try:
        sys.stdout.write('=' * 50 + '\n')
        sys.stdout.write('开始构建 DuckDB 数据库...\n')
        sys.stdout.write('=' * 50 + '\n')
        sys.stdout.flush()
        
        print('=' * 50)
        print('开始构建 DuckDB 数据库...')
        print('=' * 50)
        
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
        src = find_import_dir()
        print(f'使用CSV目录: {src}')
        
        out_dir = os.path.join(root, 'data')
        os.makedirs(out_dir, exist_ok=True)
        db_path = os.path.join(out_dir, 'data.duckdb')

        # 若已存在，先删除重建
        if os.path.isfile(db_path):
            print(f'删除旧数据库文件: {db_path}')
            os.remove(db_path)

        print('正在创建数据库...')
        con = duckdb.connect(database=db_path)
        con.execute("PRAGMA threads=4;")

        def csv(name):
            path = os.path.join(src, f'{name}.csv')
            return path.replace('\\', '/')

        # 建表并导入
        print('加载 papers 表...')
        con.execute(f"CREATE TABLE papers AS SELECT * FROM read_csv_auto('{csv('papers')}', HEADER=TRUE);")
        print('加载 authors 表...')
        con.execute(f"CREATE TABLE authors AS SELECT * FROM read_csv_auto('{csv('authors')}', HEADER=TRUE);")
        print('加载 journals 表...')
        con.execute(f"CREATE TABLE journals AS SELECT * FROM read_csv_auto('{csv('journals')}', HEADER=TRUE);")
        print('加载 writes 表...')
        con.execute(f"CREATE TABLE writes AS SELECT * FROM read_csv_auto('{csv('writes')}', HEADER=TRUE);")
        print('加载 published_in 表...')
        con.execute(f"CREATE TABLE published_in AS SELECT * FROM read_csv_auto('{csv('published_in')}', HEADER=TRUE);")
        
        # 加载分类表（如果存在）
        if os.path.exists(csv('categories')):
            print('加载 categories 表...')
            con.execute(f"CREATE TABLE categories AS SELECT * FROM read_csv_auto('{csv('categories')}', HEADER=TRUE);")
        else:
            print('警告: categories.csv 不存在')
            
        if os.path.exists(csv('belongs_to')):
            print('加载 belongs_to 表...')
            con.execute(f"CREATE TABLE belongs_to AS SELECT * FROM read_csv_auto('{csv('belongs_to')}', HEADER=TRUE);")
        else:
            print('警告: belongs_to.csv 不存在')
            
        # 加载合作关系表（如果存在）
        if os.path.exists(csv('coauthor')):
            print('加载 coauthor 表...')
            con.execute(f"CREATE TABLE coauthor AS SELECT * FROM read_csv_auto('{csv('coauthor')}', HEADER=TRUE);")
        else:
            print('警告: coauthor.csv 不存在')

        # 简单统计输出
        print('统计数据...')
        counts = {
            'papers': con.execute('SELECT COUNT(*) FROM papers').fetchone()[0],
            'authors': con.execute('SELECT COUNT(*) FROM authors').fetchone()[0],
            'journals': con.execute('SELECT COUNT(*) FROM journals').fetchone()[0],
            'writes': con.execute('SELECT COUNT(*) FROM writes').fetchone()[0],
            'published_in': con.execute('SELECT COUNT(*) FROM published_in').fetchone()[0],
        }
        
        # 统计新增的表
        if os.path.exists(csv('categories')):
            counts['categories'] = con.execute('SELECT COUNT(*) FROM categories').fetchone()[0]
        if os.path.exists(csv('belongs_to')):
            counts['belongs_to'] = con.execute('SELECT COUNT(*) FROM belongs_to').fetchone()[0]
        if os.path.exists(csv('coauthor')):
            counts['coauthor'] = con.execute('SELECT COUNT(*) FROM coauthor').fetchone()[0]
            
        con.close()

        print(f'\n✓ DuckDB 已生成: {db_path}')
        print('行数统计:', counts)
        print('\n数据库构建完成！')
        
    except Exception as e:
        print(f'错误: {e}')
        import traceback
        traceback.print_exc()
        raise


if __name__ == '__main__':
    print('脚本开始执行...', flush=True)
    try:
        main()
        print('脚本执行完成！', flush=True)
    except Exception as e:
        print(f'脚本执行出错: {e}', flush=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)


