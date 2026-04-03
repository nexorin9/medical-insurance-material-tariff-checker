"""CSV差异台账导出模块"""

import os
from datetime import datetime
from typing import Optional

import pandas as pd


def export_diff_csv(
    diff_df: pd.DataFrame,
    output_dir: str,
    filename: Optional[str] = None
) -> str:
    """
    将差异明细导出为CSV格式的差异台账。

    Args:
        diff_df: 差异分析结果DataFrame（来自 diff_calculator.calculate_diff）
        output_dir: 输出目录路径
        filename: 可选的输出文件名，默认使用 timestamp_diff_ledger.csv

    Returns:
        导出CSV文件的完整路径

    Note:
        仅导出有差异的记录（口径差类型≠完全匹配）
    """
    # 创建输出目录（如果不存在）
    os.makedirs(output_dir, exist_ok=True)

    # 筛选有差异的记录
    diff_only = diff_df[diff_df['口径差类型'] != '完全匹配'].copy()

    if diff_only.empty:
        # 无差异记录时，创建空文件或返回空文件路径
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = filename or f'{timestamp}_diff_ledger.csv'
        filepath = os.path.join(output_dir, filename)
        # 创建只有表头的CSV
        pd.DataFrame(columns=[
            '计费流水号', '患者ID', '科室', '耗材名称', '规格型号',
            'HIS金额', '目录参考价', '差异金额', '口径差类型', '匹配来源', '估算损失'
        ]).to_csv(filepath, index=False, encoding='utf-8-sig')
        return filepath

    # 准备导出列
    export_df = _prepare_export_data(diff_only)

    # 生成输出文件名
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = filename or f'{timestamp}_diff_ledger.csv'
    filepath = os.path.join(output_dir, filename)

    # 导出CSV（使用utf-8-sig确保Excel打开时中文正常显示）
    export_df.to_csv(filepath, index=False, encoding='utf-8-sig')

    return filepath


def _prepare_export_data(diff_df: pd.DataFrame) -> pd.DataFrame:
    """
    准备导出的数据格式，统一列名和字段。

    Args:
        diff_df: 差异分析DataFrame

    Returns:
        符合导出规范的DataFrame
    """
    # 需要的基础字段（注意：精确匹配用'参考价格'，模糊匹配用'参考价格_目录'）
    base_columns = [
        '计费流水号', '患者ID', '科室', '耗材名称', '规格型号',
        '金额', '差异金额', '口径差类型', '匹配来源', '估算损失'
    ]

    # 筛选存在的列
    available_columns = [col for col in base_columns if col in diff_df.columns]

    # 处理目录参考价列名（精确匹配用参考价格，模糊匹配用参考价格_目录）
    if '参考价格_目录' in diff_df.columns:
        available_columns.append('参考价格_目录')
        has_catalog_price = '参考价格_目录'
    elif '参考价格' in diff_df.columns:
        available_columns.append('参考价格')
        has_catalog_price = '参考价格'
    else:
        has_catalog_price = None

    export_df = diff_df[available_columns].copy()

    # 重命名列
    column_mapping = {}
    if '金额' in export_df.columns:
        column_mapping['金额'] = 'HIS金额'
    if has_catalog_price == '参考价格_目录':
        column_mapping['参考价格_目录'] = '目录参考价'
    elif has_catalog_price == '参考价格':
        column_mapping['参考价格'] = '目录参考价'
    if column_mapping:
        export_df = export_df.rename(columns=column_mapping)

    # 按计费流水号排序
    if '计费流水号' in export_df.columns:
        export_df = export_df.sort_values('计费流水号')

    # 确保数值列保留两位小数
    numeric_columns = ['HIS金额', '目录参考价', '差异金额', '估算损失']
    for col in numeric_columns:
        if col in export_df.columns:
            export_df[col] = export_df[col].round(2)

    return export_df
