"""数据读取模块：加载HIS计费数据和医保耗材目录"""

import logging
import pandas as pd
from pathlib import Path
from typing import Union, Tuple

logger = logging.getLogger(__name__)


def load_his_billing(filepath: Union[str, Path]) -> Tuple[pd.DataFrame, int]:
    """
    加载HIS耗材计费数据

    Args:
        filepath: CSV或Excel文件路径

    Returns:
        (清洗后的DataFrame, 跳过的行数)
        列名统一为中文；单行数据问题记录日志并跳过，不中断整体加载
    """
    filepath = Path(filepath)

    # 根据扩展名判断读取方式
    if filepath.suffix.lower() == '.xlsx' or filepath.suffix.lower() == '.xls':
        df = pd.read_excel(filepath)
    else:
        df = pd.read_csv(filepath)

    # 标准化列名（去除空格）
    df.columns = df.columns.str.strip()

    # 定义标准列名映射（处理可能的列名差异）
    his_column_mapping = {
        '计费流水号': '计费流水号',
        '患者ID': '患者ID',
        '就诊日期': '就诊日期',
        '科室': '科室',
        '耗材名称': '耗材名称',
        '规格型号': '规格型号',
        '计费码_HIS': '计费码_HIS',
        '国家医保耗材编码': '国家医保耗材编码',
        '单价': '单价',
        '数量': '数量',
        '金额': '金额'
    }

    # 确保必需列存在
    required_cols = list(his_column_mapping.keys())
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        raise ValueError(f"HIS数据缺少必需列: {missing_cols}")

    # 选择并重命名列（确保顺序一致）
    df = df[required_cols].copy()

    # 处理缺失值
    df = df.fillna({
        '计费流水号': '',
        '患者ID': '',
        '就诊日期': '',
        '科室': '',
        '耗材名称': '',
        '规格型号': '',
        '计费码_HIS': '',
        '国家医保耗材编码': '',
        '单价': 0.0,
        '数量': 0,
        '金额': 0.0
    })

    # 转换数值列类型（捕获并记录单行数据问题）
    skipped_price = 0
    skipped_qty = 0
    skipped_amount = 0

    for idx, row in df.iterrows():
        try:
            price_val = pd.to_numeric(row['单价'], errors='raise')
            df.at[idx, '单价'] = price_val if not pd.isna(price_val) else 0.0
        except (ValueError, TypeError):
            skipped_price += 1
            df.at[idx, '单价'] = 0.0
            logger.warning(f"HIS数据第{idx+2}行单价格式错误，已设为0: {row['单价']}")

        try:
            qty_val = pd.to_numeric(row['数量'], errors='raise')
            df.at[idx, '数量'] = int(qty_val) if not pd.isna(qty_val) else 0
        except (ValueError, TypeError):
            skipped_qty += 1
            df.at[idx, '数量'] = 0
            logger.warning(f"HIS数据第{idx+2}行数量格式错误，已设为0: {row['数量']}")

        try:
            amt_val = pd.to_numeric(row['金额'], errors='raise')
            df.at[idx, '金额'] = amt_val if not pd.isna(amt_val) else 0.0
        except (ValueError, TypeError):
            skipped_amount += 1
            df.at[idx, '金额'] = 0.0
            logger.warning(f"HIS数据第{idx+2}行金额格式错误，已设为0: {row['金额']}")

    total_skipped = skipped_price + skipped_qty + skipped_amount
    if total_skipped > 0:
        logger.warning(f"HIS数据加载完成，共跳过{total_skipped}行数值转换错误")

    return df, total_skipped


def load_insurance_catalog(filepath: Union[str, Path]) -> Tuple[pd.DataFrame, int]:
    """
    加载医保耗材报销目录

    Args:
        filepath: CSV或Excel文件路径

    Returns:
        (清洗后的DataFrame, 跳过的行数)
        列名统一为中文；单行数据问题记录日志并跳过，不中断整体加载
    """
    filepath = Path(filepath)

    # 根据扩展名判断读取方式
    if filepath.suffix.lower() == '.xlsx' or filepath.suffix.lower() == '.xls':
        df = pd.read_excel(filepath)
    else:
        df = pd.read_csv(filepath)

    # 标准化列名（去除空格）
    df.columns = df.columns.str.strip()

    # 定义标准列名映射
    catalog_column_mapping = {
        '国家医保耗材编码': '国家医保耗材编码',
        '耗材名称': '耗材名称',
        '规格': '规格型号',  # 统一为规格型号
        '报销类别': '报销类别',
        '报销比例': '报销比例',
        '参考价格': '参考价格',
        '省级增补标记': '省级增补标记'
    }

    # 确保必需列存在
    required_cols = ['国家医保耗材编码', '耗材名称', '规格', '报销类别', '报销比例', '参考价格']
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        raise ValueError(f"医保目录缺少必需列: {missing_cols}")

    # 选择并重命名列
    df = df.rename(columns=catalog_column_mapping)

    # 选择最终列
    final_cols = ['国家医保耗材编码', '耗材名称', '规格型号', '报销类别', '报销比例', '参考价格', '省级增补标记']
    # 如果省级增补标记不存在，使用默认值
    if '省级增补标记' not in df.columns:
        df['省级增补标记'] = '否'

    df = df[[col for col in final_cols if col in df.columns]].copy()

    # 处理缺失值
    df = df.fillna({
        '国家医保耗材编码': '',
        '耗材名称': '',
        '规格型号': '',
        '报销类别': '',
        '报销比例': '',
        '参考价格': 0.0,
        '省级增补标记': '否'
    })

    # 转换数值列类型（捕获并记录单行数据问题）
    skipped_price = 0

    for idx, row in df.iterrows():
        try:
            price_val = pd.to_numeric(row['参考价格'], errors='raise')
            df.at[idx, '参考价格'] = price_val if not pd.isna(price_val) else 0.0
        except (ValueError, TypeError):
            skipped_price += 1
            df.at[idx, '参考价格'] = 0.0
            logger.warning(f"医保目录第{idx+2}行参考价格格式错误，已设为0: {row['参考价格']}")

    if skipped_price > 0:
        logger.warning(f"医保目录加载完成，共跳过{skipped_price}行参考价格转换错误")

    return df, skipped_price
