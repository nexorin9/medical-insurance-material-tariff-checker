"""日志配置模块：配置日志输出到 logs/matching.log"""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path


def setup_logger(name: str = "medical_insurance_checker", verbose: bool = False) -> logging.Logger:
    """
    配置并返回项目logger

    Args:
        name: logger名称
        verbose: 是否设置DEBUG级别（详细输出），否则为INFO级别

    Returns:
        配置好的logger实例
    """
    logger = logging.getLogger(name)

    # 避免重复添加handler
    if logger.handlers:
        return logger

    # 设置日志级别
    level = logging.DEBUG if verbose else logging.INFO
    logger.setLevel(level)

    # 创建 logs 目录
    log_dir = Path(__file__).parent.parent / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "matching.log"

    # 文件handler：rotatingFileHandler，maxBytes=5MB
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=5 * 1024 * 1024,  # 5MB
        backupCount=3,
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    file_handler.setFormatter(file_formatter)

    # 控制台handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_formatter = logging.Formatter(
        '%(levelname)s: %(message)s'
    )
    console_handler.setFormatter(console_formatter)

    # 添加handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


def get_logger(name: str = "medical_insurance_checker") -> logging.Logger:
    """
    获取已配置的logger实例

    Args:
        name: logger名称

    Returns:
        logger实例
    """
    return logging.getLogger(name)