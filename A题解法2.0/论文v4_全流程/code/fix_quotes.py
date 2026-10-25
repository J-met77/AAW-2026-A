# -*- coding: utf-8 -*-
"""
fix_quotes.py —— P0-9（Phase E 修订轮）：sections/*.tex 中 ASCII 双引号成对替换为中文弯引号。

规则（主席清单 P0-9 + L01 决策 7）：
  1) 仅处理 论文v4_全流程/sections/*.tex；
  2) 每对 ASCII 双引号（"，U+0022）按出现次序"先开后闭"替换：第 1 个 -> “（U+201C），第 2 个 -> ”（U+201D）；
  3) 排除内容（原样保留、不做任何替换）：lstlisting / verbatim / verbatim* / lstinputlisting 环境、
     \\verb 内联参数、LaTeX 注释（整行注释与行内未转义 % 之后的内容）；
  4) 既有中文弯引号一律不动（仅扫描 ASCII 引号）；
  5) 写回时保留原文件的 BOM 与行尾（CRLF/LF）；保护区内容逐字回填，绝不丢失。

用法：python 论文v4_全流程/code/fix_quotes.py [--dry]   （工作目录任意；--dry 只报告不写回）
输出：逐文件替换对数 + 合计；若某行可见区引号为奇数（无法行内配对）则报警并跳过该文件。
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SECTIONS_DIR = os.path.normpath(os.path.join(HERE, os.pardir, "sections"))

OPEN_CURLY = "\u201c"   # “
CLOSE_CURLY = "\u201d"  # ”
ASCII_DQ = '"'

ENV_NAMES = r"(?:lstlisting|lstinputlisting|verbatim\*?)"
ENV_BEGIN = re.compile(r"\\begin\{" + ENV_NAMES + r"\}")
ENV_END = re.compile(r"\\end\{" + ENV_NAMES + r"\}")
VERB_RE = re.compile(r"\\verb\*?([^a-zA-Z\s]).*?\1", re.S)

MASK_CH = "\x00"  # 临时掩码字符（仅用于注释位置探测，不进入输出）


def find_comment_pos(line: str):
    """返回行内注释起点（未转义 % 的位置）；无注释返回 None。
    规则：'%' 前连续反斜杠个数为偶数（含 0）时为注释起始，奇数时为转义字符 \\%。"""
    i, n = 0, len(line)
    while i < n:
        ch = line[i]
        if ch == "\\":
            j = i
            while j < n and line[j] == "\\":
                j += 1
            if j < n and line[j] == "%" and (j - i) % 2 == 0:
                return j
            i = j + 1
            continue
        if ch == "%":
            return i
        i += 1
    return None


def compute_segs(line: str, in_env: bool):
    """计算本行需要保护（不做引号替换）的区间列表 [(a,b),...] 与新的 in_env 状态。
    保护区：环境体（跨行状态）、\\verb 参数、注释（用临时掩码行探测，避免 \\verb 内的 % 干扰）。"""
    segs = []
    rest_start = 0
    if in_env:
        m = ENV_END.search(line)
        if m:
            segs.append((0, m.end()))
            in_env = False
            rest_start = m.end()
        else:
            segs.append((0, len(line)))
            rest_start = len(line)
    # \verb 与 \begin{env}
    pos = rest_start
    while pos < len(line):
        mv = VERB_RE.search(line, pos)
        mb = ENV_BEGIN.search(line, pos)
        if mb and (not mv or mb.start() < mv.start()):
            segs.append((mb.start(), len(line)))
            in_env = True
            break
        if mv:
            segs.append((mv.start(), mv.end()))
            pos = mv.end()
            continue
        break
    # 临时掩码（遮掉 \verb 与环境体）后探测注释位置
    tmp = list(line)
    for a, b in segs:
        for k in range(a, b):
            tmp[k] = MASK_CH
    cpos = find_comment_pos("".join(tmp))
    if cpos is not None and not any(a <= cpos < b for a, b in segs):
        segs.append((cpos, len(line)))
    segs.sort()
    return segs, in_env


def convert_text(text: str, open_next: bool):
    """对一段可见文本做'先开后闭'成对替换。返回 (新文本, 对数, open_next)。"""
    out = []
    pairs = 0
    for ch in text:
        if ch == ASCII_DQ:
            out.append(OPEN_CURLY if open_next else CLOSE_CURLY)
            if not open_next:
                pairs += 1
            open_next = not open_next
        else:
            out.append(ch)
    return "".join(out), pairs, open_next


def convert_line(line: str, segs):
    """按保护区段切分：可见段替换引号，保护区段原样回填。返回 (新行, 对数, 行内是否失衡)。"""
    out = []
    pairs = 0
    open_next = True
    prev = 0
    for a, b in segs + [(len(line), len(line))]:
        vis, p, open_next = convert_text(line[prev:a], open_next)
        out.append(vis)
        pairs += p
        out.append(line[a:b])  # 保护区逐字回填
        prev = b
    return "".join(out), pairs, not open_next  # 失衡 = 行尾仍有未闭合的开引号


def main():
    dry = "--dry" in sys.argv
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    files = sorted(glob.glob(os.path.join(SECTIONS_DIR, "*.tex")))
    if not files:
        print(f"[ERROR] 未找到 sections/*.tex：{SECTIONS_DIR}")
        return 1
    total_pairs = 0
    total_files_changed = 0
    report = []
    for path in files:
        raw = open(path, "rb").read()
        has_bom = raw.startswith(b"\xef\xbb\xbf")
        text = raw.decode("utf-8-sig")
        eol = "\r\n" if "\r\n" in text else "\n"
        lines = text.split(eol)
        in_env = False
        new_lines = []
        file_pairs = 0
        bad = False
        for ln_i, line in enumerate(lines, 1):
            segs, in_env = compute_segs(line, in_env)
            new_line, pairs, unbalanced = convert_line(line, segs)
            if unbalanced:
                print(f"[WARN] {os.path.basename(path)}:{ln_i} 可见区引号为奇数，跳过整个文件。")
                bad = True
                break
            file_pairs += pairs
            new_lines.append(new_line)
        if bad:
            continue
        new_text = eol.join(new_lines)
        residue = sum(ln.count(ASCII_DQ) for ln in new_lines)  # 全文残留（含保护区）
        if new_text != text and not dry:
            out = new_text.encode("utf-8")
            if has_bom:
                out = b"\xef\xbb\xbf" + out
            with open(path, "wb") as f:
                f.write(out)
            total_files_changed += 1
        total_pairs += file_pairs
        report.append((os.path.basename(path), file_pairs, residue, new_text != text))
    print("=" * 66)
    for name, pairs, residue, changed in report:
        flag = "OK" if residue == 0 else f"残留 {residue} 个（lstlisting 代码内，属正常豁免）"
        act = "已写回" if (changed and not dry) else ("[dry] 需写回" if changed else "无改动")
        print(f"  {name:26s} 替换对数 = {pairs:3d}   全文残留检查: {flag:34s} {act}")
    print("=" * 66)
    print(f"  合计：替换 {total_pairs} 对 ASCII 双引号，写回 {total_files_changed} 个文件"
          + ("（--dry 试运行，未写盘）" if dry else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
