# B站视频爬虫脚本

## 项目简介

这是一个基于Python的B站视频数据采集工具，能够自动获取B站视频信息并收集评论区数据。支持多种采集模式，包括关键词搜索、博主视频采集和主页推荐视频采集。

## 功能特性

### 🔍 多模式采集
- **关键词搜索**: 通过指定关键词搜索相关视频
- **博主采集**: 从指定博主的主页获取所有视频
- **主页推荐**: 从B站首页获取推荐视频

### ⚡ 高性能架构
- **多浏览器并行处理**: 支持多个浏览器实例同时处理视频
- **多标签页并发**: 每个浏览器实例可开启多个标签页并行处理
- **负载均衡**: 智能分配任务到不同的浏览器实例

### 🛡️ 智能过滤
- 自动过滤直播内容和广告视频
- 支持自定义过滤关键词
- 链接去重机制，避免重复采集

### 💾 数据存储
- MySQL数据库存储视频和评论数据
- 连接池管理，提高数据库访问效率
- 自动处理链接长度限制（最大200字符）

## 项目结构

```
bilibili_scraper/
├── bilibili_scraper/          # 主程序包
│   ├── __init__.py           # 包初始化文件
│   ├── browser_manager.py    # 浏览器管理器（核心）
│   ├── config.py             # 配置文件
│   ├── database.py           # 数据库操作
│   ├── logger.py             # 日志配置
│   ├── main.py               # 主程序入口
│   └── fetchers/             # 数据采集器
│       ├── __init__.py
│       ├── base_fetcher.py   # 采集器基类
│       ├── blogger_fetcher.py # 博主采集器
│       ├── homepage_fetcher.py # 主页采集器
│       └── search_fetcher.py  # 搜索采集器               
├── pyproject.toml            # 依赖配置
└── README.md                 # 说明文档
```

## 快速开始

### 环境要求

- Python 3.8+
- MySQL 5.7+
- Chrome浏览器

### 安装依赖

```bash
# 使用uv包管理器（推荐）
uv sync

# 或使用pip
pip install -r requirements.txt
```

### 数据库配置

1. 创建MySQL数据库
```sql
CREATE DATABASE bilibili_scraper CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

2. 修改配置文件 `config.py`
```python
# 数据库配置
DB_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'your_username',
    'password': 'your_password',
    'database': 'bilibili_scraper',
    'charset': 'utf8mb4'
}
```

### 运行程序

```bash
# 主页无目的视频推荐模式
uv run -m bilibili_scraper.main --mode homepage

# 关键词搜索模式
uv run -m bilibili_scraper.main --mode search --keyword "Python教程"

# 博主采集模式
uv run -m bilibili_scraper.main --mode blogger --blogger "老番茄"
```

## 配置说明

### 核心配置 (config.py)

```python
# 数据库配置
DB_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'username',
    'password': 'password',
    'database': 'bilibili_scraper',
    'charset': 'utf8mb4'
}

# 浏览器配置
BROWSER_CONFIG = {
    'browser_count': 2,           # 浏览器实例数量
    'max_tabs_per_browser': 4,    # 每个浏览器最大标签页数
    'scroll_time': 10,            # 页面滚动时间（秒）
    'load_balancing': 'round_robin'  # 负载均衡策略
}

# 搜索配置
SEARCH_CONFIG = {
    'default_keyword': 'Python编程',
    'max_search_pages': 3
}

# 博主配置
BLOGGER_CONFIG = {
    'default_blogger': '老番茄',
    'max_blogger_pages': 5
}

#获取主页推荐视频和评论获取个数采集配置 时间越长 获取的视频越多 获取的评论越多
SCROLL_TIME = 10  # 页面滚动时间（秒）
```

### 浏览器配置

- **browser_count**: 同时运行的浏览器实例数量（建议1-3个）
- **max_tabs_per_browser**: 每个浏览器的最大并发标签页数（建议2-5个）
- **scroll_time**: 页面滚动加载评论的时间（秒）

## 使用示例

### 1. 关键词搜索模式

```python
from bilibili_scraper.fetchers.search_fetcher import SearchFetcher

fetcher = SearchFetcher()
videos = fetcher.fetch_all_videos('Python教程', max_pages=2)
```

### 2. 博主采集模式

```python
from bilibili_scraper.fetchers.blogger_fetcher import BloggerFetcher

fetcher = BloggerFetcher()
videos = fetcher.fetch_all_videos('老番茄', max_pages=3)
```

### 3. 主页推荐模式

```python
from bilibili_scraper.fetchers.homepage_fetcher import HomepageFetcher

fetcher = HomepageFetcher()
videos = await fetcher.fetch_all_videos()
```

### 4. 完整数据处理

```python
from bilibili_scraper.browser_manager import MultiBrowserManager

# 初始化多浏览器管理器
browser_manager = MultiBrowserManager({
    'browser_count': 2,
    'max_tabs_per_browser': 3
})

# 处理视频列表
success_count, fail_count = browser_manager.process_videos_in_parallel(video_list)

# 显示统计信息
browser_manager.display_status()
```

## 数据库结构

### videos表（视频信息）
```sql
CREATE TABLE videos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(500) NOT NULL,
    link VARCHAR(200) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### comments表（评论信息）
```sql
CREATE TABLE comments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    video_id INT NOT NULL,
    username VARCHAR(100) NOT NULL,
    comment TEXT NOT NULL,
    likes INT DEFAULT 0,
    comment_time DATETIME NOT NULL,
    ip_location VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (video_id) REFERENCES videos(id) ON DELETE CASCADE
);
```

## 高级功能

### 自定义过滤规则

在采集器配置中添加自定义过滤关键词：

```python
# 在相应的fetcher类中添加过滤逻辑
filter_keywords = ["直播", "广告", "魔兽世界", "免费领取"]
```

### 性能调优

1. **调整并发数**: 根据网络和硬件配置调整浏览器和标签页数量
2. **优化超时设置**: 调整页面加载和请求超时时间
3. **数据库优化**: 使用连接池和适当的索引

### 错误处理

- 自动重试机制（最多3次）
- 详细的错误日志记录
- 失败视频列表记录和重试功能

## 故障排除

### 常见问题

1. **浏览器启动失败**
   - 检查Chrome浏览器是否安装
   - 确认浏览器路径配置正确

2. **数据库连接失败**
   - 检查MySQL服务是否运行
   - 验证数据库连接参数

3. **页面加载超时**
   - 检查网络连接
   - 调整超时时间配置

### 日志查看

程序运行日志保存在 `logs/` 目录下：
- `scraper.log`: 主程序日志
- `browser.log`: 浏览器操作日志
- `database.log`: 数据库操作日志

## 开发指南

### 添加新的采集模式

1. 继承 `BaseFetcher` 基类
2. 实现 `fetch_all_videos` 方法
3. 在配置文件中添加相应配置

### 扩展功能

- 支持更多数据源（如抖音、YouTube等）
- 添加数据分析功能
- 实现Web界面管理

## 许可证

本项目采用MIT许可证。

## 贡献

欢迎提交Issue和Pull Request来改进这个项目。

## 联系方式

如有问题或建议，请通过以下方式联系：
- 提交GitHub Issue
- 发送邮件至项目维护者

---

**注意**: 请遵守B站的使用条款和 robots.txt 规定，合理使用爬虫功能。