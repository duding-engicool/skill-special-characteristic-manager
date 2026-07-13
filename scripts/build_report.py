# -*- coding: utf-8 -*-
"""
特殊特性识别报告生成器（纯文字 Markdown 版）

功能：将 Agent 从用户材料抽取并判定后的结构化结果，渲染为纯文字 Markdown 报告。
输入：JSON 文件（由 Agent 产出，字段见下方 SCHEMA）
输出：纯文字 Markdown（无 HTML），打印到 stdout 或 -o 指定文件

设计原则：
- 所有字段均可缺省，缺失时给出合理占位，绝不因缺字段崩溃
- 仅用标准库（json / sys / os / datetime），无外部依赖

JSON SCHEMA：
{
  "product": str,                  # 产品/项目名称
  "date": str,                     # 编制日期 YYYY-MM-DD
  "materials": [str],              # 材料来源清单（图纸/规范/邮件等）
  "characteristics": [             # 已识别特性
    {
      "id": str,                   # 编号 CC-01 / SC-01 / G-01
      "name": str,                 # 特性名称
      "type": "CC" | "SC" | "一般", # 级别
      "req": str,                  # 技术要求/公差
      "source": str,               # 来源材料（哪份材料/哪页）
      "basis": str,                # 判定依据（安全/法规/功能/性能/装配/外观/客户关注）
      "symbol": str,               # 符号 ◇ / ▽
      "confidence": str            # "confirmed" / "pending"（是否待确认）
    }
  ],
  "customer_symbol_map": [         # 客户符号 -> 自家体系映射
    {"customer_symbol": str, "our_level": str, "note": str, "confidence": str}
  ],
  "transfer_matrix": [             # 传递矩阵
    {"char_id": str, "process": str, "control_method": str}
  ],
  "gaps": [str],                   # 待企业补充（材料缺口）
  "pending_confirm": [str],        # 待确认（需责任人/客户拍板）
  "rule_refs": [str]               # 判定规则依据索引
}

运行：python build_report.py input.json [-o output.md]
"""

import json
import sys
import os
from datetime import datetime


def get(d, key, default=None):
    """安全取值，兼容非 dict 输入"""
    if not isinstance(d, dict):
        return default
    return d.get(key, default)


def get_list(d, key):
    """安全取列表，非 list 则回退空列表"""
    v = get(d, key, [])
    return v if isinstance(v, list) else []


def esc(v):
    """统一转字符串，None -> 空串"""
    return "" if v is None else str(v)


def is_pending(c):
    """是否待确认"""
    return esc(get(c, "confidence")).lower() == "pending"


def split_chars(chars):
    """按级别分类"""
    cc, sc, g = [], [], []
    for c in chars:
        t = esc(get(c, "type")).upper()
        if t in ("CC", "关键特性"):
            cc.append(c)
        elif t in ("SC", "重要特性"):
            sc.append(c)
        else:
            g.append(c)
    return cc, sc, g


def render_char_table(title, rows, symbol_label):
    """渲染单个级别的特性表"""
    out = []
    out.append(f"### {title}")
    out.append("")
    out.append("| 编号 | 特性名称 | 技术要求 | 判定依据 | 符号 | 来源 | 状态 |")
    out.append("|------|----------|----------|----------|------|------|------|")
    if rows:
        for c in rows:
            conf = "待确认" if is_pending(c) else "已确认"
            out.append(
                f"| {esc(get(c, 'id'))} | {esc(get(c, 'name'))} | "
                f"{esc(get(c, 'req'))} | {esc(get(c, 'basis'))} | "
                f"{esc(get(c, 'symbol'))} | {esc(get(c, 'source'))} | {conf} |"
            )
    else:
        out.append("| - | 暂无 | - | - | - | - | - |")
    out.append("")
    return out


def render(data):
    product = esc(get(data, "product")) or "（未填写）"
    date = esc(get(data, "date")) or datetime.now().strftime("%Y-%m-%d")
    materials = get_list(data, "materials")
    chars = get_list(data, "characteristics")
    cc, sc, g = split_chars(chars)

    L = []
    L.append("# 特殊特性识别报告")
    L.append("")
    L.append(f"**产品/项目**：{product}")
    L.append(f"**编制日期**：{date}")
    mat_str = "、".join(esc(m) for m in materials) if materials else "（未记录）"
    L.append(f"**材料来源**：{mat_str}")
    L.append("**说明**：本报告为建议稿，最终清单需企业责任人签字确认。")
    L.append("")

    # 一、已识别特性清单
    L.append("## 一、已识别特性清单")
    L.append("")
    L.extend(render_char_table("1.1 关键特性（CC）", cc, "◇"))
    L.append(f"**CC 合计**：{len(cc)} 项")
    L.append("")
    L.extend(render_char_table("1.2 重要特性（SC）", sc, "▽"))
    L.append(f"**SC 合计**：{len(sc)} 项")
    L.append("")
    L.extend(render_char_table("1.3 一般特性", g, "—"))
    L.append(f"**一般特性合计**：{len(g)} 项")
    L.append("")

    L.append("### 1.4 分类汇总")
    L.append("")
    total = len(chars)
    pct = lambda n: f"{n / total * 100:.1f}%" if total else "0%"
    L.append("| 类别 | 数量 | 占比 |")
    L.append("|------|------|------|")
    L.append(f"| 关键特性（CC） | {len(cc)} | {pct(len(cc))} |")
    L.append(f"| 重要特性（SC） | {len(sc)} | {pct(len(sc))} |")
    L.append(f"| 一般特性 | {len(g)} | {pct(len(g))} |")
    L.append(f"| **合计** | **{total}** | **100%** |")
    L.append("")

    # 二、客户符号映射
    sym_map = get_list(data, "customer_symbol_map")
    L.append("## 二、客户符号 → 自家体系映射")
    L.append("")
    if sym_map:
        L.append("| 客户符号 | 对应级别 | 说明 | 状态 |")
        L.append("|----------|----------|------|------|")
        for m in sym_map:
            conf = "待确认" if esc(get(m, "confidence")).lower() == "pending" else "已确认"
            L.append(
                f"| {esc(get(m, 'customer_symbol'))} | {esc(get(m, 'our_level'))} | "
                f"{esc(get(m, 'note'))} | {conf} |"
            )
    else:
        L.append("> 本次未投喂客户符号材料，或无需翻译。如涉及客户专用符号，请提供符号说明文件后补充。")
    L.append("")

    # 三、传递矩阵
    tm = get_list(data, "transfer_matrix")
    L.append("## 三、特殊特性传递矩阵")
    L.append("")
    L.append("> 特性需在 DFMEA → PFMEA → 控制计划 → SIP/SOP 中保持一致性与可追溯性。")
    L.append("")
    if tm:
        L.append("| 特性编号 | 关联过程 | 控制方法 |")
        L.append("|----------|----------|----------|")
        for r in tm:
            L.append(
                f"| {esc(get(r, 'char_id'))} | {esc(get(r, 'process'))} | "
                f"{esc(get(r, 'control_method'))} |"
            )
    else:
        L.append("> 未提供过程信息，暂仅列出特性级识别结果；过程设计阶段补充后可生成完整传递矩阵。")
    L.append("")

    # 四、控制方案建议（要点式，依据 rules.md 第 5 节）
    L.append("## 四、控制方案建议（按级别）")
    L.append("")
    L.append("| 控制要素 | CC（关键） | SC（重要） | 一般 |")
    L.append("|----------|-----------|-----------|------|")
    L.append("| 检验方式 | 100% 检验 | 高频抽检 | 首末件/巡检 |")
    L.append("| 检验频次 | 每件 | 每 30-60 分钟 | 每班首末件 |")
    L.append("| 最小 Cpk | ≥1.67（目标 2.0） | ≥1.33（目标 1.67） | ≥1.00 |")
    L.append("| SPC | 实时监控 | 关键点监控 | 视需要 |")
    L.append("| 防错 | 必须（Poka-Yoke） | 推荐 | 视情况 |")
    L.append("| 异常响应 | 立即停线 | 加严检验 | 常规处理 |")
    L.append("| 测量系统 | GRR≤10% | GRR≤20% | GRR≤30% |")
    L.append("")
    L.append("> 详细控制方案标准见 `references/special-characteristic-rules.md` 第 5 节。")
    L.append("")

    # 五、待补充 / 待确认
    gaps = get_list(data, "gaps")
    pending = get_list(data, "pending_confirm")
    L.append("## 五、待企业补充 / 待确认")
    L.append("")
    if gaps:
        L.append("**待企业补充（材料缺口）：**")
        L.append("")
        for i, x in enumerate(gaps, 1):
            L.append(f"{i}. {esc(x)}")
        L.append("")
    if pending:
        L.append("**待确认（需责任人 / 客户拍板）：**")
        L.append("")
        for i, x in enumerate(pending, 1):
            L.append(f"{i}. {esc(x)}")
        L.append("")
    if not gaps and not pending:
        L.append("> 本次识别信息完整，无显著缺口。仍建议正式发布前与客户确认 CC 清单。")
        L.append("")

    # 六、规则依据索引
    refs = get_list(data, "rule_refs")
    L.append("## 六、判定规则依据索引")
    L.append("")
    if refs:
        for i, x in enumerate(refs, 1):
            L.append(f"{i}. {esc(x)}")
    else:
        L.append("> 判定依据详见 `references/special-characteristic-rules.md`：")
        L.append("> - 第 1 节 特殊特性分类详解（CC/SC/一般定义与误区）")
        L.append("> - 第 2 节 产品特性识别规则（来源优先级、典型行业参考）")
        L.append("> - 第 8 节 客户符号映射方法（场景 B 翻译）")
    L.append("")

    return "\n".join(L)


def main():
    if len(sys.argv) < 2:
        sys.stderr.write("用法：python build_report.py <input.json> [-o output.md]\n")
        sys.exit(1)

    input_path = sys.argv[1]
    out_path = None
    if "-o" in sys.argv:
        idx = sys.argv.index("-o")
        if idx + 1 < len(sys.argv):
            out_path = sys.argv[idx + 1]

    if not os.path.isfile(input_path):
        sys.stderr.write(f"错误：找不到输入文件 {input_path}\n")
        sys.exit(1)

    try:
        with open(input_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        sys.stderr.write(f"错误：解析 JSON 失败 - {e}\n")
        sys.exit(1)

    if not isinstance(data, dict):
        sys.stderr.write("错误：JSON 根节点必须是对象\n")
        sys.exit(1)

    md = render(data)

    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(md)
        sys.stderr.write(f"已生成报告：{out_path}\n")
    else:
        sys.stdout.write(md + "\n")


if __name__ == "__main__":
    main()
