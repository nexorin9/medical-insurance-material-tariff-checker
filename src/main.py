"""主程序入口：医保耗材计费-报销口径差自动比对台

提供核心函数供外部调用：
- load_data: 加载HIS数据和医保目录
- run_matching: 执行精确匹配+模糊匹配+差异计算
- generate_report: 生成HTML报告和CSV台账
"""

from pathlib import Path
from typing import Tuple, Union

import pandas as pd

from .data_loader import load_his_billing, load_insurance_catalog
from .precise_matcher import precise_match
from .fuzzy_matcher import fuzzy_match_batch
from .diff_calculator import calculate_diff, get_summary_stats
from .report_generator import generate_html_report
from .csv_exporter import export_diff_csv
from . import cli


# 默认数据文件路径
DEFAULT_DATA_DIR = Path(__file__).parent.parent / "data"
DEFAULT_HIS_FILE = DEFAULT_DATA_DIR / "his_material_billing_sample.csv"
DEFAULT_CATALOG_FILE = DEFAULT_DATA_DIR / "insurance_material_catalog_sample.csv"
DEFAULT_OUTPUT_DIR = "./output"


def load_data(
    his_file: Union[str, Path] = None,
    catalog_file: Union[str, Path] = None
) -> Tuple[pd.DataFrame, pd.DataFrame, int, int]:
    """
    加载HIS计费数据和医保耗材报销目录。

    Args:
        his_file: HIS计费数据文件路径，默认使用示例数据
        catalog_file: 医保报销目录文件路径，默认使用示例数据

    Returns:
        (his_df, catalog_df, his_skipped, cat_skipped):
        - his_df: HIS数据DataFrame
        - catalog_df: 医保目录DataFrame
        - his_skipped: HIS数据加载时跳过的行数
        - cat_skipped: 医保目录加载时跳过的行数
    """
    his_path = str(his_file) if his_file else str(DEFAULT_HIS_FILE)
    catalog_path = str(catalog_file) if catalog_file else str(DEFAULT_CATALOG_FILE)

    his_df, his_skipped = load_his_billing(his_path)
    catalog_df, cat_skipped = load_insurance_catalog(catalog_path)

    return his_df, catalog_df, his_skipped, cat_skipped


def run_matching(
    his_df: pd.DataFrame,
    catalog_df: pd.DataFrame,
    fuzzy_threshold: float = 85.0
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    执行精确匹配+模糊匹配+差异计算。

    Args:
        his_df: HIS计费数据DataFrame
        catalog_df: 医保耗材目录DataFrame
        fuzzy_threshold: 模糊匹配阈值(0-100)，默认85

    Returns:
        (precise_matched, fuzzy_matched, unmatched_his, diff_df):
        - precise_matched: 精确匹配成功的记录
        - fuzzy_matched: 模糊匹配成功的记录
        - unmatched_his: 完全无法匹配的HIS记录
        - diff_df: 完整的差异分析结果（含所有HIS记录）
    """
    # 精确匹配
    precise_matched, unmatched_his = precise_match(his_df, catalog_df)

    # 模糊匹配
    fuzzy_matched, final_unmatched = fuzzy_match_batch(
        unmatched_his, catalog_df, threshold=fuzzy_threshold
    )

    # 差异计算
    diff_df, dept_loss_df = calculate_diff(
        precise_matched, fuzzy_matched, final_unmatched
    )

    return precise_matched, fuzzy_matched, final_unmatched, diff_df


def generate_report(
    diff_df: pd.DataFrame,
    dept_loss_df: pd.DataFrame,
    output_dir: Union[str, Path] = DEFAULT_OUTPUT_DIR,
    report_date: str = None,
    his_count: int = 0,
    catalog_count: int = 0
) -> Tuple[str, str]:
    """
    生成HTML比对报告和CSV差异台账。

    Args:
        diff_df: 差异分析结果DataFrame
        dept_loss_df: 科室损失汇总DataFrame
        output_dir: 输出目录，默认 ./output
        report_date: 报告日期字符串，默认为当前日期时间
        his_count: HIS记录总数（用于报告统计）
        catalog_count: 医保目录记录总数（用于报告统计）

    Returns:
        (html_report_path, csv_ledger_path): HTML报告路径和CSV台账路径
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 生成HTML报告
    if report_date is None:
        from datetime import datetime
        report_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    html_path = generate_html_report(
        diff_df=diff_df,
        dept_loss_df=dept_loss_df,
        output_dir=output_path,
        report_date=report_date,
        his_count=his_count,
        catalog_count=catalog_count
    )

    # 导出CSV台账
    csv_path = export_diff_csv(diff_df, str(output_path))

    return html_path, csv_path


def main():
    """主入口函数，调用CLI主流程"""
    return cli.main()


if __name__ == '__main__':
    import sys
    sys.exit(main())
