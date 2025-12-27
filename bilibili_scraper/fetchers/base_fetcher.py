# -*- coding: utf-8 -*-
"""
基础采集器类

定义所有采集器的通用接口和基础功能
"""

import logging
from abc import ABC, abstractmethod
from typing import List, Tuple

logger = logging.getLogger(__name__)


class BaseFetcher(ABC):
    """基础采集器抽象类"""
    
    def __init__(self):
        self.browser = None
        
    @abstractmethod
    def init_browser(self) -> bool:
        """初始化浏览器"""
        pass
    
    @abstractmethod
    def fetch_all_videos(self, *args, **kwargs) -> List[Tuple[str, str]]:
        """获取所有视频列表"""
        pass
    
    @abstractmethod
    def cleanup(self):
        """清理资源"""
        pass
    
    def _log_success(self, message: str):
        """记录成功日志"""
        logger.info(f"✓ {message}")
    
    def _log_error(self, message: str, error: Exception = None):
        """记录错误日志"""
        error_msg = f"{message}: {error}" if error else message
        logger.error(f"✗ {error_msg}")
    
    def _log_debug(self, message: str):
        """记录调试日志"""
        logger.debug(message)