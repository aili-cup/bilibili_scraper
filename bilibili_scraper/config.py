# -*- coding: utf-8 -*-
"""
配置文件模块

包含数据库配置、浏览器配置、运行参数等所有配置项
"""

# 数据库配置
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '666666',  # 请修改为您的MySQL密码
    'database': 'bilibili_data',
    'charset': 'utf8mb4'
}

# 浏览器配置
BROWSER_PATH = "C:\Program Files\Google\Chrome\Application\chrome.exe"

# 线程配置
MAX_WORKERS = 4  # 线程池大小，建议2-4个线程

# 多浏览器配置
MULTI_BROWSER_CONFIG = {
    'browser_count': 3,           # 浏览器实例数量（建议2-4个）
    'max_tabs_per_browser': 3,    # 每个浏览器的最大标签页数
    'load_balancing': 'round_robin',  # 负载均衡策略：round_robin（轮询）, load_based（基于负载）
    'browser_reuse': True,        # 是否重用浏览器实例
    'auto_port': True,            # 是否自动分配端口
}

# 超时配置
REQUEST_TIMEOUT = 10  # 请求超时时间（秒）
COMMENT_TIMEOUT = 5   # 评论监听超时时间（秒）

# 滚动配置
SCROLL_TIME = 10      # 页面滚动时间（秒）

# Cookies配置（如果需要登录，请在此处添加cookies）
COOKIES = []

# 日志配置
LOG_LEVEL = 'INFO'  # DEBUG, INFO, WARNING, ERROR

# 搜索配置
SEARCH_CONFIG = {
    'default_keyword': '白丝',           # 默认搜索关键词
    'max_search_pages': 3,             # 最大搜索页数
    'search_browsers': 1,               # 用于搜索的浏览器数量
    'search_timeout': 10,               # 搜索超时时间（秒）
}

# 博主采集配置
BLOGGER_CONFIG = {
    'default_blogger': '小夜猫老师',      # 默认采集的博主名
    'max_blogger_pages': 3,              # 最大采集页数
    'blogger_browsers': 1,                # 用于博主采集的浏览器数量
    'blogger_timeout': 10,                # 采集超时时间（秒）
}

# 程序运行模式配置
RUN_MODE = 'homepage'  # 默认运行模式：homepage（主页模式）, search（搜索模式）, blogger（博主模式）