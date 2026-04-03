"""差异计算与损失估算模块"""

import pandas as pd
from typing import Tuple


# 口径差类型常量
DIFF_TYPE_FULL_MATCH = '完全匹配'
DIFF_TYPE_NAME_DIFF = '名称差异'
DIFF_TYPE_PRICE_DIFF = '价格差异'
DIFF_TYPE_MISSING = '完全缺失'


def calculate_diff(
    precise_matched: pd.DataFrame,
    fuzzy_matched: pd.DataFrame,
    unmatched_his: pd.DataFrame
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    合并精确匹配和模糊匹配结果，计算差异和估算损失。

    Args:
        precise_matched: 精确匹配结果DataFrame（含HIS数据和目录数据的合并）
        fuzzy_matched: 模糊匹配结果DataFrame
        unmatched_his: 完全无法匹配的HIS行

    Returns:
        (diff_df, dept_loss_df):
        - diff_df: 包含所有HIS记录的差异分析结果
        - dept_loss_df: 按科室汇总的损失统计
    """
    result_rows = []

    # 处理精确匹配结果
    if not precise_matched.empty:
        for _, row in precise_matched.iterrows():
            diff_type, loss = _classify_precise_diff(row)
            row_dict = row.to_dict()
            row_dict['口径差类型'] = diff_type
            row_dict['差异金额'] = loss
            row_dict['估算损失'] = abs(loss) if loss > 0 else 0.0
            result_rows.append(row_dict)

    # 处理模糊匹配结果
    if not fuzzy_matched.empty:
        for _, row in fuzzy_matched.iterrows():
            diff_type, loss = _classify_fuzzy_diff(row)
            row_dict = row.to_dict()
            row_dict['口径差类型'] = diff_type
            row_dict['差异金额'] = loss
            row_dict['估算损失'] = abs(loss) if loss > 0 else 0.0
            result_rows.append(row_dict)

    # 处理完全无法匹配的行
    if not unmatched_his.empty:
        for _, row in unmatched_his.iterrows():
            row_dict = row.to_dict()
            row_dict['口径差类型'] = DIFF_TYPE_MISSING
            row_dict['差异金额'] = 0.0
            # 完全缺失时，HIS计费金额全部计为潜在损失（无法报销）
            row_dict['估算损失'] = float(row_dict.get('金额', 0.0))
            row_dict['匹配来源'] = '无法匹配'
            result_rows.append(row_dict)

    if not result_rows:
        return pd.DataFrame(), pd.DataFrame()

    diff_df = pd.DataFrame(result_rows)

    # 计算科室损失汇总
    dept_loss_df = _calculate_dept_loss(diff_df)

    return diff_df, dept_loss_df


def _classify_precise_diff(row: pd.Series) -> Tuple[str, float]:
    """
    分类精确匹配记录的差异类型并计算差异金额。

    Returns:
        (diff_type, diff_amount): 差异类型和差异金额
        差异金额 = HIS金额 - 目录参考价格（正数表示HIS收费高于目录）

    口径差分类规则：
        - 完全匹配：医保编码+名称+规格+价格均一致
        - 价格差异：医保编码+名称+规格一致，但价格不一致
        - 名称近似差异：医保编码一致，但名称/规格有差异
    """
    his_amount = float(row.get('金额', 0.0))
    catalog_price = float(row.get('参考价格', 0.0))
    his_name = str(row.get('耗材名称_HIS', '')).strip()
    catalog_name = str(row.get('耗材名称_目录', '')).strip()
    his_spec = str(row.get('规格型号_HIS', '')).strip()
    catalog_spec = str(row.get('规格型号_目录', '')).strip()

    # 计算差异金额
    diff_amount = his_amount - catalog_price

    # 判断名称/规格是否一致（精确匹配前提下）
    name_and_spec_same = (his_name == catalog_name) and (his_spec == catalog_spec)
    price_different = abs(diff_amount) > 0.01  # 容忍浮点精度误差

    # 口径差分类
    if name_and_spec_same and price_different:
        # 医保编码+名称+规格均匹配，但价格不一致
        return DIFF_TYPE_PRICE_DIFF, diff_amount
    elif not name_and_spec_same:
        # 医保编码匹配，但名称/规格有差异
        return DIFF_TYPE_NAME_DIFF, diff_amount
    else:
        # 完全匹配
        return DIFF_TYPE_FULL_MATCH, 0.0


def _classify_fuzzy_diff(row: pd.Series) -> Tuple[str, float]:
    """
    分类模糊匹配记录的差异类型并计算差异金额。

    Returns:
        (diff_type, diff_amount): 差异类型和差异金额

    口径差分类规则（模糊匹配场景）：
        - 名称近似差异：模糊匹配命中，名称/规格与目录有差异（模糊匹配本身说明名称/规格相近但不同）
        - 价格差异：名称/规格相近，且价格存在差异
        - 完全匹配：极罕见（模糊匹配通常意味着名称/规格不完全一致）
    """
    his_amount = float(row.get('金额', 0.0))
    # 模糊匹配结果中目录列有_目录后缀，精确匹配结果中目录列无后缀
    catalog_price = float(row.get('参考价格_目录', row.get('参考价格', 0.0)))
    his_name = str(row.get('耗材名称_HIS', row.get('耗材名称', ''))).strip()
    catalog_name = str(row.get('耗材名称_目录', '')).strip()
    his_spec = str(row.get('规格型号_HIS', row.get('规格型号', ''))).strip()
    catalog_spec = str(row.get('规格型号_目录', '')).strip()
    similarity = float(row.get('相似度得分', 0.0))

    # 计算差异金额
    diff_amount = his_amount - catalog_price

    # 判断名称/规格是否一致
    name_and_spec_same = (his_name == catalog_name) and (his_spec == catalog_spec)
    price_different = abs(diff_amount) > 0.01

    # 口径差分类
    # 模糊匹配场景下，名称/规格有差异是常态
    if name_and_spec_same and price_different:
        # 名称/规格相同但价格不同（少见，模糊匹配阈值较高时可能发生）
        return DIFF_TYPE_PRICE_DIFF, diff_amount
    else:
        # 名称/规格有差异，归类为名称近似差异
        return DIFF_TYPE_NAME_DIFF, diff_amount


def _calculate_dept_loss(diff_df: pd.DataFrame) -> pd.DataFrame:
    """
    按科室汇总损失金额。

    Returns:
        包含科室损失统计的DataFrame，包括：
        - 科室
        - 总损失（累计损失金额）
        - 差异笔数（有差异的记录数）
        - 平均损失（平均每笔损失）
        - 最大单笔损失
        - 主要差异类型（出现最多的差异类型）
    """
    if diff_df.empty:
        return pd.DataFrame(columns=[
            '科室', '总损失', '差异笔数', '平均损失', '最大单笔损失', '主要差异类型'
        ])

    # 只统计有损失的记录（差异金额 > 0 表示HIS收费高于目录）
    loss_rows = diff_df[diff_df['差异金额'] > 0.01].copy()

    if loss_rows.empty:
        return pd.DataFrame(columns=[
            '科室', '总损失', '差异笔数', '平均损失', '最大单笔损失', '主要差异类型'
        ])

    # 按科室聚合损失
    dept_stats = loss_rows.groupby('科室').agg(
        总损失=('估算损失', 'sum'),
        差异笔数=('计费流水号', 'count'),
        平均损失=('估算损失', 'mean'),
        最大单笔损失=('估算损失', 'max')
    ).reset_index()

    # 计算每个科室的主要差异类型（出现频次最多的类型）
    def get_main_diff_type(grp):
        if grp.empty:
            return '未知'
        return grp['口径差类型'].value_counts().idxmax()

    main_diff_types = loss_rows.groupby('科室').apply(get_main_diff_type, include_groups=False).reset_index()
    main_diff_types.columns = ['科室', '主要差异类型']

    # 合并主要差异类型
    dept_stats = dept_stats.merge(main_diff_types, on='科室', how='left')

    # 按总损失降序排列
    dept_stats = dept_stats.sort_values('总损失', ascending=False)

    return dept_stats


def get_summary_stats(diff_df: pd.DataFrame) -> dict:
    """
    从差异分析结果中提取统计摘要。

    Returns:
        包含统计指标的字典
    """
    if diff_df.empty:
        return {
            'total_count': 0,
            'matched_count': 0,
            'fuzzy_count': 0,
            'unmatched_count': 0,
            'diff_count': 0,
            'full_match_count': 0,
            'name_diff_count': 0,
            'price_diff_count': 0,
            'missing_count': 0,
            'total_loss': 0.0,
            'national_match_count': 0,
            'provincial_match_count': 0
        }

    total_count = len(diff_df)
    # 精确匹配包括：国家目录匹配、省级增补目录匹配（原精确匹配基础上增加了来源标记）
    precise_count = len(diff_df[diff_df['匹配来源'].isin(['精确匹配', '国家目录匹配', '省级增补目录匹配'])])
    fuzzy_count = len(diff_df[diff_df['匹配来源'] == '模糊匹配'])
    unmatched_count = len(diff_df[diff_df['匹配来源'] == '无法匹配'])

    # 国家目录vs省级增补目录匹配统计
    # 精确匹配来源
    national_match_count = len(diff_df[diff_df['匹配来源'] == '国家目录匹配'])
    provincial_match_count = len(diff_df[diff_df['匹配来源'] == '省级增补目录匹配'])
    # 模糊匹配来源（省级增补目录的模糊匹配）
    provincial_match_count += len(diff_df[diff_df['匹配来源'] == '模糊匹配(省级增补目录)'])

    diff_only = diff_df[diff_df['口径差类型'] != DIFF_TYPE_FULL_MATCH]
    diff_count = len(diff_only)

    full_match_count = len(diff_df[diff_df['口径差类型'] == DIFF_TYPE_FULL_MATCH])
    name_diff_count = len(diff_df[diff_df['口径差类型'] == DIFF_TYPE_NAME_DIFF])
    price_diff_count = len(diff_df[diff_df['口径差类型'] == DIFF_TYPE_PRICE_DIFF])
    missing_count = len(diff_df[diff_df['口径差类型'] == DIFF_TYPE_MISSING])

    total_loss = float(diff_only['估算损失'].sum())

    return {
        'total_count': total_count,
        'matched_count': precise_count,
        'fuzzy_count': fuzzy_count,
        'unmatched_count': unmatched_count,
        'diff_count': diff_count,
        'full_match_count': full_match_count,
        'name_diff_count': name_diff_count,
        'price_diff_count': price_diff_count,
        'missing_count': missing_count,
        'total_loss': round(total_loss, 2),
        'national_match_count': national_match_count,
        'provincial_match_count': provincial_match_count
    }
