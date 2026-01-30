import os
import csv
import json
import sys

"""
将 arxiv-metadata-oai-snapshot.json（JSON Lines，每行一个JSON对象）
流式转换为 Neo4j 批量导入所需的多张 CSV（含溯源字段）。

用法（在项目根目录执行）：
    python scripts/convert_arxiv_jsonl_to_csv.py [input_json_path] [output_dir]

默认：
    input_json_path = ./arxiv-metadata-oai-snapshot.json
    output_dir = ./import
"""


def open_writer(path, header):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    f = open(path, 'w', newline='', encoding='utf-8')
    w = csv.writer(f)
    w.writerow(header)
    return f, w


def norm(s):
    return (s or "").strip()


def parse_author_name(a):
    # authors_parsed: [last, first, middle?]
    if not isinstance(a, list) or len(a) < 2:
        return None, None, None
    last = norm(a[0])
    first = norm(a[1])
    name = f"{first} {last}".strip()
    return name, first, last


def main():
    input_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join('.', 'arxiv-metadata-oai-snapshot.json')
    out_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join('.', 'import')

    fp_papers, w_papers = open_writer(os.path.join(out_dir, 'papers.csv'),
        ["id:ID(Paper)", "title", "abstract", "doi", "journal_ref", "submitter", "update_date", "source"])
    fp_authors, w_authors = open_writer(os.path.join(out_dir, 'authors.csv'),
        ["name:ID(Author)", "first_name", "last_name", "source"])
    fp_journals, w_journals = open_writer(os.path.join(out_dir, 'journals.csv'),
        ["name:ID(Journal)", "ref", "source"])
    fp_categories, w_categories = open_writer(os.path.join(out_dir, 'categories.csv'),
        ["name:ID(Category)", "source"])

    fp_writes, w_writes = open_writer(os.path.join(out_dir, 'writes.csv'),
        [":START_ID(Author)", ":END_ID(Paper)", "source"])
    fp_published_in, w_published_in = open_writer(os.path.join(out_dir, 'published_in.csv'),
        [":START_ID(Paper)", ":END_ID(Journal)", "source"])
    fp_belongs_to, w_belongs_to = open_writer(os.path.join(out_dir, 'belongs_to.csv'),
        [":START_ID(Paper)", ":END_ID(Category)", "source"])
    fp_coauthor, w_coauthor = open_writer(os.path.join(out_dir, 'coauthor.csv'),
        [":START_ID(Author)", ":END_ID(Author)", "paper_id", "source"])

    seen_authors = set()
    seen_journals = set()
    seen_categories = set()

    total = 0
    with open(input_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                paper = json.loads(line)
            except json.JSONDecodeError:
                # 跳过异常行
                continue

            pid = norm(paper.get('id'))
            title = norm(paper.get('title'))
            abstract = norm(paper.get('abstract'))
            doi = norm(paper.get('doi'))
            journal_ref = norm(paper.get('journal-ref') or paper.get('journal_ref'))
            submitter = norm(paper.get('submitter'))
            update_date = norm(paper.get('update_date'))
            categories = norm(paper.get('categories'))
            source = pid

            # 论文节点
            w_papers.writerow([pid, title, abstract, doi, journal_ref, submitter, update_date, source])

            # 期刊节点 + 关系
            if journal_ref:
                journal_name = journal_ref.split(',')[0].split(':')[0].strip()
                if journal_name and journal_name not in seen_journals:
                    seen_journals.add(journal_name)
                    w_journals.writerow([journal_name, journal_ref, source])
                if journal_name:
                    w_published_in.writerow([pid, journal_name, source])

            # 分类节点 + 关系
            for cat in categories.split():
                c = cat.strip()
                if not c:
                    continue
                if c not in seen_categories:
                    seen_categories.add(c)
                    w_categories.writerow([c, source])
                w_belongs_to.writerow([pid, c, source])

            # 作者节点 + 关系 + 合作关系
            authors_parsed = paper.get('authors_parsed') or []
            names = []
            for a in authors_parsed:
                name, first, last = parse_author_name(a)
                if not name:
                    continue
                if name not in seen_authors:
                    seen_authors.add(name)
                    w_authors.writerow([name, first, last, source])
                w_writes.writerow([name, pid, source])
                names.append(name)

            for i in range(len(names)):
                for j in range(i + 1, len(names)):
                    w_coauthor.writerow([names[i], names[j], pid, source])

            total += 1
            if total % 10000 == 0:
                print(f"processed {total}", file=sys.stderr)

    for fp in [fp_papers, fp_authors, fp_journals, fp_categories,
               fp_writes, fp_published_in, fp_belongs_to, fp_coauthor]:
        fp.close()

    print(f"done, papers ~ {total}")


if __name__ == '__main__':
    main()


