"""精确匹配模块：以国家医保耗材编码为键进行内连接"""

import pandas as pd
from typing import Tuple


def precise_match(his_df: pd.DataFrame, catalog_df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    以『国家医保耗材编码』为精确匹配键，对HIS数据和医保目录做内连接。

    Args:
        his_df: HIS计费数据DataFrame
        catalog_df: 医保耗材目录DataFrame

    Returns:
        (matched_df, unmatched_his_df):
        - matched_df: 精确匹配成功的行（含HIS数据和目录数据的合并）
        - unmatched_his_df: 未能精确匹配的HIS行（供模糊匹配使用）
    """
    # 确保编码列为字符串并去除空格
    his_df = his_df.copy()
    catalog_df = catalog_df.copy()

    his_df['国家医保耗材编码'] = his_df['国家医保耗材编码'].astype(str).str.strip()
    catalog_df['国家医保耗材编码'] = catalog_df['国家医保耗材编码'].astype(str).str.strip()

    # 确保省级增补标记列存在
    if '省级增补标记' not in catalog_df.columns:
        catalog_df['省级增补标记'] = '否'

    # 过滤掉空编码
    his_valid = his_df[his_df['国家医保耗材编码'] != ''].copy()
    his_empty = his_df[his_df['国家医保耗材编码'] == ''].copy()

    # 内连接：精确匹配
    matched_df = pd.merge(
        his_valid,
        catalog_df,
        on='国家医保耗材编码',
        how='inner',
        suffixes=('_HIS', '_目录')
    )

    # 标记匹配来源：区分国家目录和省级增补目录
    matched_df = _mark_catalog_source(matched_df)

    # 如果同一编码同时匹配了国家目录和省级增补目录（省级覆盖国家），取省级
    matched_df = _prioritize_provincial(matched_df)

    # 未匹配HIS行：原始HIS数据中找不到目录匹配的
    matched_codes = set(matched_df['国家医保耗材编码'].unique())
    unmatched_his_df = his_valid[~his_valid['国家医保耗材编码'].isin(matched_codes)].copy()

    # 合并空编码行到未匹配
    if len(his_empty) > 0:
        unmatched_his_df = pd.concat([unmatched_his_df, his_empty], ignore_index=True)

    return matched_df, unmatched_his_df


def _mark_catalog_source(matched_df: pd.DataFrame) -> pd.DataFrame:
    """
    标记每条匹配记录的目录来源。

    省级增补目录优先级高于国家目录。
    """
    def get_source(row):
        provincial_flag = str(row.get('省级增补标记', '否')).strip()
        if provincial_flag == '是':
            return '省级增补目录匹配'
        else:
            return '国家目录匹配'

    matched_df['匹配来源'] = matched_df.apply(get_source, axis=1)
    return matched_df


def _prioritize_provincial(matched_df: pd.DataFrame) -> pd.DataFrame:
    """
    当同一医保编码同时匹配了国家目录和省级增补目录时，优先保留省级增补目录的记录。

    省级目录的参考价格和报销政策会覆盖国家目录。
    """
    if matched_df.empty:
        return matched_df

    # 找出有重复编码的记录
    code_counts = matched_df['国家医保耗材编码'].value_counts()
    duplicate_codes = code_counts[code_counts > 1].index.tolist()

    if not duplicate_codes:
        return matched_df

    # 对每个重复编码，优先保留省级增补目录的记录
    rows_to_keep = []
    rows_to_remove = []

    for code in duplicate_codes:
        code_rows = matched_df[matched_df['国家医保耗材编码'] == code]
        provincial_rows = code_rows[code_rows['省级增补标记'] == '是']

        if not provincial_rows.empty:
            # 有省级增补记录，保留第一条省级记录，标记其余为待删除
            rows_to_keep.append(provincial_rows.iloc[0].name)
            # 如果有多条省级记录，也只保留第一条
            if len(provincial_rows) > 1:
                rows_to_remove.extend(provincial_rows.iloc[1:].index.tolist())
            # 国家目录记录全部标记为待删除
            national_rows = code_rows[code_rows['省级增补标记'] != '是']
            rows_to_remove.extend(national_rows.index.tolist())
        else:
            # 没有省级记录，保留第一条国家目录记录
            rows_to_keep.append(code_rows.index[0])
            if len(code_rows) > 1:
                rows_to_remove.extend(code_rows.index[1:].tolist())

    # 合并保留和删除的索引
    all_indices = set(rows_to_keep) | set(rows_to_remove)
    indices_to_drop = [idx for idx in rows_to_remove if idx in all_indices and idx not in rows_to_keep]

    if indices_to_drop:
        matched_df = matched_df.drop(index=indices_to_drop)

    return matched_df