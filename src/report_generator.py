"""HTML报告生成模块：使用Jinja2渲染比对报告"""

import pandas as pd
from pathlib import Path
from typing import Union
from jinja2 import Environment, FileSystemLoader, select_autoescape

from .diff_calculator import get_summary_stats


# 口径差类型常量（与diff_calculator保持一致）
DIFF_TYPE_FULL_MATCH = '完全匹配'


def generate_html_report(
    diff_df: pd.DataFrame,
    dept_loss_df: pd.DataFrame,
    output_dir: Union[str, Path],
    report_date: str = None,
    his_count: int = 0,
    catalog_count: int = 0,
    province: str = '全国版'
) -> str:
    """
    生成HTML比对报告。

    Args:
        diff_df: 差异分析结果DataFrame（来自diff_calculator.calculate_diff）
        dept_loss_df: 科室损失汇总DataFrame（来自diff_calculator.calculate_diff）
        output_dir: 报告输出目录
        report_date: 报告日期字符串，默认为当前日期
        his_count: HIS记录总数
        catalog_count: 医保目录记录总数
        province: 省份目录名称，用于报告中区分

    Returns:
        生成的HTML报告文件路径
    """
    from datetime import datetime

    if report_date is None:
        report_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 准备统计摘要
    stats = get_summary_stats(diff_df)

    total_count = stats['total_count']
    matched_count = stats['matched_count'] + stats['fuzzy_count']
    diff_count = stats['diff_count']
    total_loss = stats['total_loss']
    precise_match_count = stats['matched_count']
    fuzzy_match_count = stats['fuzzy_count']
    unmatched_count = stats['unmatched_count']

    # 国家目录vs省级增补目录匹配统计
    national_match_count = stats.get('national_match_count', 0)
    provincial_match_count = stats.get('provincial_match_count', 0)

    # 准备科室损失分布（Top 10）
    dept_stats = _prepare_dept_stats(dept_loss_df, total_loss)

    # 准备差异明细行（标准化列名以匹配模板）
    diff_rows = _prepare_diff_rows(diff_df)

    # 渲染HTML模板
    template_dir = Path(__file__).parent.parent / "templates"
    env = Environment(
        loader=FileSystemLoader(template_dir),
        autoescape=select_autoescape(['html', 'xml'])
    )

    template = env.get_template('report.html')

    html_content = template.render(
        report_date=report_date,
        total_count=total_count,
        his_count=his_count,
        catalog_count=catalog_count,
        matched_count=matched_count,
        diff_count=diff_count,
        total_loss=total_loss,
        precise_match_count=precise_match_count,
        fuzzy_match_count=fuzzy_match_count,
        unmatched_count=unmatched_count,
        dept_stats=dept_stats,
        diff_rows=diff_rows,
        province=province,
        national_match_count=national_match_count,
        provincial_match_count=provincial_match_count
    )

    # 写入HTML文件
    report_file = output_path / "diff_report.html"
    report_file.write_text(html_content, encoding='utf-8')

    return str(report_file)


def _prepare_dept_stats(dept_loss_df: pd.DataFrame, total_loss: float) -> list:
    """
    准备科室损失统计数据，供模板渲染使用。

    Args:
        dept_loss_df: 科室损失DataFrame
        total_loss: 总损失金额（用于计算百分比）

    Returns:
        科室统计数据列表
    """
    if dept_loss_df.empty:
        return []

    # 取Top 10
    top_depts = dept_loss_df.head(10)

    dept_stats = []
    for _, row in top_depts.iterrows():
        dept_name = str(row.get('科室', ''))
        loss_amount = float(row.get('总损失', 0.0))

        # 计算百分比
        if total_loss > 0:
            percentage = min(100.0, (loss_amount / total_loss) * 100)
        else:
            percentage = 0.0

        dept_stats.append({
            '科室': dept_name,
            '损失金额': loss_amount,
            'percentage': round(percentage, 1)
        })

    return dept_stats


def _prepare_diff_rows(diff_df: pd.DataFrame) -> list:
    """
    准备差异明细行数据，标准化列名以匹配HTML模板。

    Args:
        diff_df: 差异分析结果DataFrame

    Returns:
        标准化的差异行列表
    """
    if diff_df.empty:
        return []

    rows = []
    for _, row in diff_df.iterrows():
        # 标准化HIS金额列名（模板使用HIS金额，diff_df可能使用金额或金额_HIS）
        his_amount = row.get('金额', row.get('金额_HIS', 0.0))
        if pd.isna(his_amount):
            his_amount = 0.0
        his_amount = float(his_amount)

        # 标准化目录参考价列名（精确匹配用参考价格，模糊匹配用参考价格_目录）
        catalog_price = row.get('参考价格_目录', row.get('参考价格', 0.0))
        if pd.isna(catalog_price):
            catalog_price = 0.0
        catalog_price = float(catalog_price)

        # 口径差类型
        diff_type = str(row.get('口径差类型', ''))

        # 匹配来源
        match_source = str(row.get('匹配来源', ''))

        # 差异金额
        diff_amount = row.get('差异金额', 0.0)
        if pd.isna(diff_amount):
            diff_amount = 0.0
        diff_amount = float(diff_amount)

        rows.append({
            '计费流水号': str(row.get('计费流水号', '')),
            '患者ID': str(row.get('患者ID', '')),
            '科室': str(row.get('科室', '')),
            '耗材名称': str(row.get('耗材名称', '')),
            '规格型号': str(row.get('规格型号', '')),
            'HIS金额': his_amount,
            '目录参考价': catalog_price,
            '差异金额': diff_amount,
            '口径差类型': diff_type,
            '匹配来源': match_source
        })

    return rows
