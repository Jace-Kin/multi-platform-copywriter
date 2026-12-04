#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
multi-platform-copywriter 一致性自检脚本
每次升级后运行：python scripts/consistency-check.py
检查项：
1. SKILL.md 中声明的 FP 数量 == ai-fingerprint.md 实际最大 FP 编号
2. SKILL.md 索引中的模式数 == review-checklist.md 实际模式数
3. 所有 references 相对链接有效
4. 团队协作规则编号连续（1-8）
5. 专家数量声明与专家团索引一致
6. 语气/形式专项资产存在性（案例档案/写作原则26-31章/模式57-64/FP-49~56）
"""
import io, os, re, sys

# Windows 终端默认 GBK，打印 ✅/❌/⚠️ 会 UnicodeEncodeError；强制 UTF-8 输出
try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(BASE, 'SKILL.md')
REF_DIR = os.path.join(BASE, 'references')
errors = []
warnings = []

def read(p):
    with io.open(p, encoding='utf-8') as f:
        return f.read()

def main():
    skill = read(SKILL)

    # ---------- 检查1：FP数量一致性 ----------
    fp_file = os.path.join(REF_DIR, 'ai-fingerprint.md')
    fp_content = read(fp_file)
    fp_nums = set()
    for m in re.finditer(r'FP-(\d+(?:\.\d+)?)', fp_content):
        try:
            fp_nums.add(float(m.group(1)))
        except ValueError:
            pass
    actual_max = int(max(fp_nums)) if fp_nums else 0
    # SKILL.md 索引区中 "FP-01到FP-XX" 或 "全部N项指纹"
    idx = skill.find('## 十、参考文件索引')
    if idx != -1:
        next_sec = skill.find('\n## ', idx + 2)
        index_section = skill[idx:next_sec if next_sec != -1 else len(skill)]
    else:
        index_section = ''
    declared = re.findall(r'FP-01到FP-(\d+)|全部(\d+)项指纹', index_section)
    declared_nums = set()
    for a, b in declared:
        if a: declared_nums.add(int(a))
        if b: declared_nums.add(int(b))
    for d in sorted(declared_nums):
        if d != actual_max:
            errors.append(f'FP数量不一致：SKILL.md声明FP-01到FP-{d}，ai-fingerprint实际最大FP-{actual_max}')

    # ---------- 检查2：模式数一致性（仅索引区，跳过升级/历史记录）----------
    checklist_file = os.path.join(REF_DIR, 'review-checklist.md')
    checklist = read(checklist_file)
    actual_modes = len(re.findall(r'^### 模式\d+', checklist, re.M))
    idx = skill.find('## 十、参考文件索引')
    if idx != -1:
        next_sec = skill.find('\n## ', idx + 2)
        index_section = skill[idx:next_sec if next_sec != -1 else len(skill)]
    else:
        index_section = ''
    declared_modes = re.findall(r'(\d+)个修改模式', index_section)
    for d in declared_modes:
        if int(d) != actual_modes:
            errors.append(f'索引声明模式{d}个，review-checklist实际{actual_modes}个')
    # 文档内部头部声明
    internal_modes = re.findall(r'共收录(\d+)个修改模式', checklist)
    for d in internal_modes:
        if int(d) != actual_modes:
            errors.append(f'review-checklist内部声明{int(d)}个，实际{actual_modes}个')

    # ---------- 检查3：references链接有效性 ----------
    for m in re.finditer(r'\]\((references/[^)#]+)(?:#[^)]*)?\)', skill):
        rel = m.group(1)
        full = os.path.join(BASE, rel.replace('/', os.sep))
        if not os.path.exists(full):
            errors.append(f'SKILL.md链接失效：{rel}')
    # 各参考文件内的 references 链接（跳过 fenced code block 内的行）
    for fname in os.listdir(REF_DIR):
        if not fname.endswith('.md'):
            continue
        content = read(os.path.join(REF_DIR, fname))
        # 去除 ``` 代码块
        lines = content.split('\n')
        out = []
        in_code = False
        for ln in lines:
            if ln.strip().startswith('```'):
                in_code = not in_code
                continue
            if not in_code:
                out.append(ln)
        content_no_code = '\n'.join(out)
        # 排除图片语法 ![alt](url)，只检查 [text](url) 链接
        for m in re.finditer(r'(?<!!)\]\(([^)#]+)(?:#[^)]*)?\)', content_no_code):
            rel = m.group(1)
            if rel.startswith(('http', 'C:', '#')):
                continue
            # 排除文档示例占位符（如 "![alt](绝对路径)" 中的 "绝对路径"）
            if rel in ('绝对路径', '示例路径', '占位', 'PLACEHOLDER'):
                continue
            # 若是 references 子文件互相引用，直接检查；若是 ../ 开头，检查上级目录
            if rel.startswith('../'):
                full = os.path.join(BASE, rel.replace('/', os.sep))
            else:
                full = os.path.join(REF_DIR, rel)
            if not os.path.exists(full):
                warnings.append(f'{fname} 内链接可能失效：{rel}')

    # ---------- 检查4：规则编号连续 ----------
    rules = re.findall(r'^### 规则(\d+)：', skill, re.M)
    rule_nums = [int(r) for r in rules]
    if rule_nums != list(range(1, len(rule_nums) + 1)):
        errors.append(f'团队协作规则编号不连续：实际{rule_nums}')

    # ---------- 检查5：专家数量 ----------
    declared_team = re.findall(r'内置(\d+)人专家团', skill)
    index_rows = len(re.findall(r'^\| \d+ \| \*\*', skill, re.M))
    for d in declared_team:
        if int(d) != 14:
            errors.append(f'专家团人数声明异常：{d}（应为14）')
    if index_rows != 14:
        errors.append(f'专家团索引行数异常：{index_rows}（应为14）')

    # ---------- 检查6：语气/形式专项资产存在性（2026-11-09 新增）----------
    case_file = os.path.join(REF_DIR, 'subject-combination-no-high-low-xhs-case-study.md')
    if not os.path.exists(case_file):
        errors.append('《组合没有高低》全量案例档案缺失（口气与形式专项）')
    else:
        case = read(case_file)
        for kw in ('装真人口气', '逐字采用', '交易导流', '样式统一三层法', '脚本 0 命中'):
            if kw not in case:
                warnings.append(f'案例档案缺少关键教训：{kw}')
    # 写作原则第26-31章
    wp = read(os.path.join(REF_DIR, 'writing-principles.md'))
    for ch in range(26, 32):
        if f'## {ch}.' not in wp:
            errors.append(f'writing-principles.md 缺少第{ch}章（语气与形式专项）')
    # 模式57-64
    checklist = read(os.path.join(REF_DIR, 'review-checklist.md'))
    for m in range(57, 65):
        if f'### 模式{m}：' not in checklist:
            errors.append(f'review-checklist.md 缺少模式{m}')
    # FP-49~56
    fp = read(os.path.join(REF_DIR, 'ai-fingerprint.md'))
    for n in range(49, 57):
        if f'FP-{n}：' not in fp:
            errors.append(f'ai-fingerprint.md 缺少 FP-{n} 定义段')

    # ---------- 输出 ----------
    print('=' * 50)
    print('multi-platform-copywriter 一致性自检')
    print('=' * 50)
    if errors:
        print(f'❌ 发现 {len(errors)} 个错误：')
        for e in errors:
            print('  -', e)
    else:
        print('✅ 一致性检查全部通过')
    if warnings:
        print(f'⚠️ {len(warnings)} 条警告（需人工确认）：')
        for w in warnings:
            print('  -', w)
    sys.exit(1 if errors else 0)

if __name__ == '__main__':
    main()
