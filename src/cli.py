"""CLI入口：医保耗材计费-报销口径差自动比对台"""

import argparse
import os
import sys
from pathlib import Path
from datetime import datetime

# 导入核心模块
from .data_loader import load_his_billing, load_insurance_catalog
from .precise_matcher import precise_match
from .fuzzy_matcher import fuzzy_match_batch
from .diff_calculator import calculate_diff, get_summary_stats
from .report_generator import generate_html_report
from .csv_exporter import export_diff_csv
from .logger import setup_logger


# 默认数据文件路径
DEFAULT_DATA_DIR = Path(__file__).parent.parent / "data"
DEFAULT_HIS_FILE = DEFAULT_DATA_DIR / "his_material_billing_sample.csv"
DEFAULT_CATALOG_FILE = DEFAULT_DATA_DIR / "insurance_material_catalog_sample.csv"
DEFAULT_OUTPUT_DIR = "./output"

# 省份目录映射
PROVINCE_CATALOG_MAP = {
    '全国版': 'insurance_material_catalog_sample.csv',
    '浙江': 'insurance_catalog_zhejiang_sample.csv',
    '浙江省': 'insurance_catalog_zhejiang_sample.csv',
    'Zhejiang': 'insurance_catalog_zhejiang_sample.csv',
}


def _get_province_catalog_file(province: str) -> Path:
    """根据省份名称获取对应的医保目录文件路径"""
    catalog_filename = PROVINCE_CATALOG_MAP.get(province, PROVINCE_CATALOG_MAP['全国版'])
    return DEFAULT_DATA_DIR / catalog_filename


def _is_provincial_catalog(province: str) -> bool:
    """判断是否为省级增补目录"""
    return province not in ('全国版', '全国', 'national')


def main():
    """CLI主入口函数"""
    parser = argparse.ArgumentParser(
        description="医保耗材计费-报销口径差自动比对台",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 使用默认示例数据运行
  python -m src.cli

  # 指定HIS数据和医保目录
  python -m src.cli --his-file data/his.csv --catalog-file data/catalog.csv

  # 指定输出目录和省份
  python -m src.cli --his-file data/his.csv --catalog-file data/catalog.csv \\
                     --output-dir ./output --province 浙江

  # 详细日志模式
  python -m src.cli --verbose
        """
    )

    parser.add_argument(
        '--his-file',
        type=str,
        default=None,
        help=f'HIS计费数据文件路径（CSV或Excel），默认: {DEFAULT_HIS_FILE}'
    )
    parser.add_argument(
        '--catalog-file',
        type=str,
        default=None,
        help=f'医保报销目录文件路径（CSV或Excel），默认: {DEFAULT_CATALOG_FILE}'
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        default=DEFAULT_OUTPUT_DIR,
        help=f'输出目录路径，默认: {DEFAULT_OUTPUT_DIR}'
    )
    parser.add_argument(
        '--province',
        type=str,
        default='全国版',
        help='省份目录标识，支持: 全国版、浙江（自动加载对应省级增补目录），默认: 全国版'
    )
    parser.add_argument(
        '--fuzzy-threshold',
        type=float,
        default=85.0,
        help='模糊匹配阈值(0-100)，默认: 85'
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='显示详细匹配信息'
    )

    args = parser.parse_args()

    # 设置日志（verbose模式会输出到控制台和文件）
    logger = setup_logger(verbose=args.verbose)

    # 确定省份目录
    province = args.province
    is_provincial = _is_provincial_catalog(province)

    # 确定数据文件路径
    his_file = args.his_file or str(DEFAULT_HIS_FILE)
    if args.catalog_file:
        # 用户指定了自定义目录文件
        catalog_file = args.catalog_file
        is_provincial = '省增补' in province or 'provincial' in province.lower()
    else:
        # 使用省份对应的目录文件
        catalog_file = str(_get_province_catalog_file(province))

    # 创建输出目录
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("医保耗材计费-报销口径差自动比对台")
    print("=" * 60)
    print(f"报告时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"省份目录: {province}")
    if is_provincial:
        print(f"         (含省级增补目录)")
    if args.verbose:
        print("(详细日志模式已开启)")
    print("-" * 60)

    try:
        # Step 1: 加载数据
        print(f"[1/5] 加载HIS计费数据: {his_file}")
        his_df, his_skipped = load_his_billing(his_file)
        print(f"      已加载 {len(his_df)} 条HIS记录" + (f"，跳过{his_skipped}行数据错误" if his_skipped > 0 else ""))
        logger.info(f"已加载HIS数据 {len(his_df)} 条" + (f"，跳过{his_skipped}行" if his_skipped > 0 else ""))

        print(f"[2/5] 加载医保报销目录: {catalog_file}")
        catalog_df, cat_skipped = load_insurance_catalog(catalog_file)
        print(f"      已加载 {len(catalog_df)} 条目录记录" + (f"，跳过{cat_skipped}行数据错误" if cat_skipped > 0 else ""))
        logger.info(f"已加载医保目录 {len(catalog_df)} 条" + (f"，跳过{cat_skipped}行" if cat_skipped > 0 else ""))

        # Step 2: 精确匹配
        print("[3/5] 执行精确匹配（国家医保耗材编码）...")
        precise_matched, unmatched_his = precise_match(his_df, catalog_df)
        print(f"      精确匹配: {len(precise_matched)} 条")
        print(f"      待模糊匹配: {len(unmatched_his)} 条")
        logger.info(f"精确匹配完成: 成功{len(precise_matched)}条, 待模糊匹配{len(unmatched_his)}条")

        # Step 3: 模糊匹配
        print("[4/5] 执行模糊匹配（耗材名称+规格）...")
        fuzzy_matched, final_unmatched = fuzzy_match_batch(
            unmatched_his, catalog_df, threshold=args.fuzzy_threshold, verbose=args.verbose
        )
        print(f"      模糊匹配: {len(fuzzy_matched)} 条")
        print(f"      完全无法匹配: {len(final_unmatched)} 条")
        logger.info(f"模糊匹配完成: 成功{len(fuzzy_matched)}条, 无法匹配{len(final_unmatched)}条")

        # Step 4: 差异计算
        print("[5/5] 计算差异与损失估算...")
        diff_df, dept_loss_df = calculate_diff(
            precise_matched, fuzzy_matched, final_unmatched
        )

        # 获取统计摘要
        stats = get_summary_stats(diff_df)

        # 打印统计摘要
        print("\n" + "=" * 60)
        print("比对统计摘要")
        print("=" * 60)
        print(f"  HIS记录总数:     {stats['total_count']}")
        print(f"  精确匹配:        {stats['matched_count']}")
        print(f"  模糊匹配:        {stats['fuzzy_count']}")
        print(f"  完全无法匹配:    {stats['unmatched_count']}")
        print("-" * 60)
        print(f"  完全匹配:        {stats['full_match_count']}")
        print(f"  名称差异:        {stats['name_diff_count']}")
        print(f"  价格差异:        {stats['price_diff_count']}")
        print(f"  完全缺失:        {stats['missing_count']}")
        print("-" * 60)
        print(f"  有差异记录:      {stats['diff_count']}")
        print(f"  估算总损失:      ¥{stats['total_loss']:,.2f}")
        print("=" * 60)

        # Step 5: 生成报告
        print("\n生成报告...")

        # 生成HTML报告
        report_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        report_filepath = generate_html_report(
            diff_df=diff_df,
            dept_loss_df=dept_loss_df,
            output_dir=output_dir,
            report_date=report_date,
            his_count=len(his_df),
            catalog_count=len(catalog_df),
            province=province
        )
        print(f"  HTML报告: {report_filepath}")

        # 导出CSV差异台账
        csv_filepath = export_diff_csv(diff_df, str(output_dir))
        print(f"  CSV台账: {csv_filepath}")

        print("\n比对完成！")
        print(f"输出目录: {output_dir.absolute()}")

        # 返回状态码（有差异记录时返回0，有错误时返回1）
        return 0

    except FileNotFoundError as e:
        print(f"\n错误: 文件未找到 - {e}", file=sys.stderr)
        print("提示: 请检查文件路径是否正确，或使用 --his-file 和 --catalog-file 指定数据文件", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"\n错误: 数据格式错误 - {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"\n错误: {e}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
