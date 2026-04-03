"""模糊匹配模块：对未精确匹配的HIS行，用耗材名称+规格做模糊匹配"""

import logging
import pandas as pd
from typing import Tuple, Optional
from rapidfuzz import fuzz

# 获取模块logger
logger = logging.getLogger(__name__)


def _calculate_similarity(name1: str, spec1: str, name2: str, spec2: str) -> Tuple[float, float, float]:
    """
    计算两条记录的名称+规格综合相似度

    Args:
        name1: HIS耗材名称
        spec1: HIS规格型号
        name2: 目录耗材名称
        spec2: 目录规格

    Returns:
        (综合得分, 名称得分, 规格得分)
    """
    # 名称相似度：使用 token_sort_ratio（词序无关）
    name_score = fuzz.token_sort_ratio(str(name1), str(name2))
    # 规格相似度：使用 partial_ratio（支持部分匹配，如"10cm×10cm"与"10*10cm"）
    spec_score = fuzz.partial_ratio(str(spec1), str(spec2))
    # 综合得分：名称权重0.6，规格权重0.4
    combined_score = name_score * 0.6 + spec_score * 0.4
    return combined_score, name_score, spec_score


def fuzzy_match_batch(
    unmatched_his_df: pd.DataFrame,
    catalog_df: pd.DataFrame,
    threshold: float = 85.0,
    verbose: bool = False
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    对未精确匹配的HIS行进行批量模糊匹配

    Args:
        unmatched_his_df: 未精确匹配的HIS数据DataFrame
        catalog_df: 医保耗材目录DataFrame
        threshold: 相似度阈值 (0-100)，默认85，低于此值标记为『无法匹配』
        verbose: 是否输出详细匹配信息到日志

    Returns:
        (fuzzy_matched_df, unmatched_final_df):
        - fuzzy_matched_df: 模糊匹配成功的行（含相似度得分和目录信息）
        - unmatched_final_df: 完全无法匹配的行
    """
    if unmatched_his_df.empty or catalog_df.empty:
        # 无数据可匹配
        logger.info("无数据可匹配，返回空结果")
        return pd.DataFrame(), unmatched_his_df.copy()

    unmatched_his_df = unmatched_his_df.copy()
    catalog_df = catalog_df.copy()

    # 标准化字符串列
    for col in ['耗材名称', '规格型号']:
        unmatched_his_df[col] = unmatched_his_df[col].astype(str).str.strip()
        catalog_df[col] = catalog_df[col].astype(str).str.strip()

    # 确保省级增补标记列存在
    if '省级增补标记' not in catalog_df.columns:
        catalog_df['省级增补标记'] = '否'

    # 转换为列表加速遍历
    catalog_records = catalog_df.to_dict('records')

    matched_rows = []
    unmatched_indices = []
    match_errors = 0

    for idx, his_row in unmatched_his_df.iterrows():
        try:
            best_score = 0
            best_name_score = 0
            best_spec_score = 0
            best_match = None
            best_cat_name = ""
            best_cat_spec = ""

            his_name = str(his_row['耗材名称']).strip() if pd.notna(his_row['耗材名称']) else ''
            his_spec = str(his_row['规格型号']).strip() if pd.notna(his_row['规格型号']) else ''
            his_seq = his_row.get('计费流水号', idx)

            for catalog_row in catalog_records:
                cat_name = str(catalog_row['耗材名称']).strip() if catalog_row.get('耗材名称') else ''
                cat_spec = str(catalog_row['规格型号']).strip() if catalog_row.get('规格型号') else ''

                combined, name_score, spec_score = _calculate_similarity(
                    his_name, his_spec, cat_name, cat_spec
                )

                if combined > best_score:
                    best_score = combined
                    best_name_score = name_score
                    best_spec_score = spec_score
                    best_match = catalog_row
                    best_cat_name = cat_name
                    best_cat_spec = cat_spec

            if best_score >= threshold and best_match is not None:
                # 匹配成功，构建合并行
                matched_row = his_row.to_dict()

                # 标记模糊匹配的目录来源（省级增补vs国家目录）
                provincial_flag = str(best_match.get('省级增补标记', '否')).strip()
                if provincial_flag == '是':
                    matched_row['匹配来源'] = '模糊匹配(省级增补目录)'
                else:
                    matched_row['匹配来源'] = '模糊匹配'

                matched_row['相似度得分'] = round(best_score, 2)
                matched_row['名称得分'] = round(best_name_score, 2)
                matched_row['规格得分'] = round(best_spec_score, 2)
                # 合并目录信息（加后缀）
                for key, value in best_match.items():
                    matched_row[f'{key}_目录'] = value
                # 计算规格差异
                if his_spec != best_match['规格型号']:
                    matched_row['规格差异'] = f"HIS:{his_spec} → 目录:{best_match['规格型号']}"
                else:
                    matched_row['规格差异'] = ''
                matched_rows.append(matched_row)

                # 详细日志
                if verbose:
                    logger.info(
                        f"模糊匹配成功 [流水号:{his_seq}] "
                        f"HIS({his_name}, {his_spec}) → "
                        f"目录({best_cat_name}, {best_cat_spec}) | "
                        f"综合:{best_score:.1f}(名称:{best_name_score:.1f},规格:{best_spec_score:.1f})"
                    )
            else:
                # 无法匹配
                unmatched_indices.append(idx)
                if verbose:
                    logger.info(
                        f"无法匹配 [流水号:{his_seq}] "
                        f"HIS({his_name}, {his_spec}) | 最佳得分:{best_score:.1f}"
                    )
        except Exception as e:
            match_errors += 1
            logger.warning(
                f"模糊匹配异常 [流水号:{his_row.get('计费流水号', idx)}] "
                f"错误: {type(e).__name__}: {e}，跳过该记录"
            )
            unmatched_indices.append(idx)

    # 构建返回DataFrame
    if matched_rows:
        fuzzy_matched_df = pd.DataFrame(matched_rows)
    else:
        fuzzy_matched_df = pd.DataFrame()

    unmatched_final_df = unmatched_his_df.loc[unmatched_indices].copy() if unmatched_indices else pd.DataFrame()

    logger.info(f"模糊匹配完成: 成功{len(matched_rows)}条, 无法匹配{len(unmatched_indices)}条, 异常{match_errors}条")

    return fuzzy_matched_df, unmatched_final_df


def fuzzy_match_single(
    his_name: str,
    his_spec: str,
    catalog_df: pd.DataFrame,
    threshold: float = 85.0
) -> Tuple[dict, float]:
    """
    对单条HIS记录进行模糊匹配（供外部调用）

    Args:
        his_name: HIS耗材名称
        his_spec: HIS规格型号
        catalog_df: 医保耗材目录DataFrame
        threshold: 相似度阈值

    Returns:
        (best_match_dict, best_score): 最佳匹配目录项和得分，若无匹配则返回({}, 0)
    """
    catalog_df = catalog_df.copy()
    for col in ['耗材名称', '规格型号']:
        catalog_df[col] = catalog_df[col].astype(str).str.strip()

    best_score = 0
    best_match = {}

    for _, catalog_row in catalog_df.iterrows():
        combined, _, _ = _calculate_similarity(
            his_name, his_spec,
            catalog_row['耗材名称'], catalog_row['规格型号']
        )
        if combined > best_score:
            best_score = combined
            best_match = catalog_row.to_dict()

    if best_score >= threshold:
        return best_match, best_score
    else:
        return {}, 0