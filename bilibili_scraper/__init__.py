# -*- coding: utf-8 -*-
"""
B站视频评论采集工具

一个基于Python的B站视频评论采集工具，支持多浏览器并行处理，
能够高效地从B站获取视频信息和评论数据。
"""

__version__ = "0.1.0"
__author__ = "刘要伟"
__email__ = "aili.xauat@163.vip.com"

from .config import DB_CONFIG, BROWSER_PATH, MAX_WORKERS, COOKIES, MULTI_BROWSER_CONFIG, SCROLL_TIME, SEARCH_CONFIG, BLOGGER_CONFIG, RUN_MODE

__all__ = [
    "DB_CONFIG", "BROWSER_PATH", "MAX_WORKERS", "COOKIES", 
    "MULTI_BROWSER_CONFIG", "SCROLL_TIME", "SEARCH_CONFIG", 
    "BLOGGER_CONFIG", "RUN_MODE"
]