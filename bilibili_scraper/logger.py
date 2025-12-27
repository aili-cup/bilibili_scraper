# -*- coding: utf-8 -*-
"""
日志管理模块

负责日志系统的配置和管理
"""

import os
import datetime
import logging

from bilibili_scraper.config import LOG_LEVEL


class LoggerManager:
    """日志管理器"""
    
    def __init__(self, log_dir: str = "logs"):
        self.log_dir = log_dir
        self._setup_log_dir()
        self.loggers = {}
    
    def _setup_log_dir(self):
        """创建日志目录"""
        if not os.path.exists(self.log_dir):
            os.makedirs(self.log_dir)
    
    def get_logger(self, name: str = "bilibili_scraper") -> logging.Logger:
        """获取或创建日志记录器"""
        if name in self.loggers:
            return self.loggers[name]
        
        # 创建日志记录器
        logger = logging.getLogger(name)
        logger.setLevel(logging.DEBUG)
        
        # 防止重复添加处理器
        if logger.handlers:
            # 清除现有处理器，避免重复
            logger.handlers.clear()
        
        # 创建日志文件路径
        current_time = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = os.path.join(self.log_dir, f"{name}_{current_time}.log")
        
        # 创建文件处理器
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        
        # 创建控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(getattr(logging, LOG_LEVEL))
        
        # 创建格式化器
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        console_formatter = logging.Formatter('%(levelname)s: %(message)s')
        
        # 设置处理器格式
        file_handler.setFormatter(file_formatter)
        console_handler.setFormatter(console_formatter)
        
        # 添加处理器到日志记录器
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
        # 缓存日志记录器
        self.loggers[name] = logger
        
        return logger


# 全局日志管理器实例
_logger_manager = LoggerManager()


def get_logger(name: str = "bilibili_scraper") -> logging.Logger:
    """获取日志记录器"""
    return _logger_manager.get_logger(name)


def setup_logger() -> logging.Logger:
    """设置并获取默认日志记录器（兼容旧代码）"""
    return get_logger("bilibili_scraper")