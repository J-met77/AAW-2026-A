#!/usr/bin/env python3
"""Build the rule-required factual AI-use record; no invented full transcript."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from pypdf import PdfReader

BASE=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',default='/tmp/mathorcup-unified-tools/tectonic')
    args=p.parse_args()
    compiler=shutil.which(args.compiler) or args.compiler
    out=BASE/'results/disclosure';out.mkdir(parents=True,exist_ok=True)
    source=r'''\documentclass[11pt,a4paper,fontset=none]{ctexart}
\usepackage[margin=2.5cm]{geometry}
\setCJKmainfont{Songti SC}
\setCJKsansfont{Heiti SC}
\usepackage{enumitem,hyperref}
\hypersetup{pdfauthor={},pdftitle={AI工具使用详情说明},colorlinks=false}
\begin{document}
\begin{center}\LARGE\textbf{AI工具使用详情说明}\end{center}
\section*{一、工具与使用范围}
本说明对应2026年10月26日形成的联合稿。使用DeepSeek Harness会话及智能体团队辅助：运行时不同时点回执列出的路由包含gpt-6.1-sol与glm-5.3-flash；具体单次调用版本和完整轨迹以平台原始会话记录为准。数值计算由Python 3.9.6环境执行，主要库版本及源码见论文附录和依赖清单。Tectonic 0.17.0用于本轮PDF构建。未把AI生成的评价意见或内部评分当作竞赛评审结果。

使用范围包括仓库版本识别、官方提交规范核对、旧代码审查、合并方案讨论、新程序实现、结果表核对、单元测试、文字修订和排版。已有两条研究线的计算产物来自本队先前工作，本轮将其固定为可核验输入；主文已区分历史结果复用和新增计算，不将本轮回放说成新的外部实验。
\section*{二、关键交互摘要}
以下是关键输入与采纳修改的摘要，不冒充逐字完整对话或缺失的历史日志。
\begin{enumerate}[leftmargin=*]
\item 队员要求合并两篇独立发展论文，并明确只交一篇。用户随后要求启动智能体团队，核实队友仓库中两篇更新稿。
\item 用户提供队友要求截图：交付包严格遵守赛题，版式及附录参照队友稿，不增加无关提交项。实际采纳为独立合并分支、保留原稿、六章模板、按真实代码清单直引附录，并对上传包采用白名单。
\item 智能体审查发现旧附件缺少十配置逐轮/逐风格评估明细，旧等级映射存在端点定义冲突，统计锚的似然表达不规范，copula存在并列秩及方差规范问题。实际修改为完整补件、重新实现明示假设的单调化学锚与ECDF回退、平均秩与单位对角相关、最终输出重检。
\item 新增逐风格copula及两阴性对照置于同一九轮A/B/C评价。实测新copula未改善主能量距离，两阴性同样过门。论文保留该负结果，没有采纳“过门即真实性”或“构造等级即原始评分”的说法。
\item 部署画像重拟合最初未逐值复现。没有放宽容差；按原训练高级索引还原目标数组内存布局后，拟合预测最大绝对差降至约$4.44\times10^{-16}$。随后生成谱画像与迁移的化学证书和五代理筛查分别复核。
\item 程序测试、保存谱的能量距离重算和干净目录复跑记录随支撑材料提供。文件哈希只证明文件一致性，不替代独立模型重算、盲品或工艺实验。
\end{enumerate}
\section*{三、采纳与核查边界}
没有让AI补造原始0--6标签、未知阈值、聚合恒等公式、实验成功率、真实队号、签名或已上传状态。原始量表未识别、两项缺失源化学值、极小风格样本、失败/证据不足及不利指标均保留。预测画像与代理筛查不是品评实测；五代理全部不增是内部选择规则带来的自洽，不是独立感官成功率。

正式提交前仍需核实真实报名队号和文件命名，完成全员签名承诺书。该说明只记录本轮可核实的工具使用，不声称已提交赛事系统。
\end{document}
'''
    tex=out/'AI工具使用详情说明.tex';tex.write_text(source,encoding='utf-8')
    subprocess.run([compiler,'--keep-logs','--outdir',str(out),str(tex)],cwd=str(out),check=True)
    pdf=out/'AI工具使用详情说明.pdf';reader=PdfReader(pdf)
    assert 'AI工具使用详情说明' in ''.join((reader.pages[0].extract_text() or '').split())
    print(json.dumps({'pdf':str(pdf),'pages':len(reader.pages)},ensure_ascii=False))


if __name__=='__main__':main()
