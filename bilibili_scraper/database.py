# -*- coding: utf-8 -*-
"""
数据库管理模块

负责数据库连接池管理、表结构初始化、数据操作等
"""

import pymysql
import threading
import queue
import logging
from contextlib import contextmanager

from bilibili_scraper.config import DB_CONFIG

logger = logging.getLogger(__name__)


class DatabaseManager:
    """数据库连接池管理器，使用单例模式确保只有一个连接池"""
    
    _instance = None
    _lock = threading.Lock()
    _pool = None
    _max_connections = 10
    _connection_queue = None
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialize_pool()
        return cls._instance
    
    def _initialize_pool(self):
        """初始化连接池"""
        self._connection_queue = queue.Queue(maxsize=self._max_connections)
        
        # 预先创建一些连接
        for _ in range(2):  # 最小空闲连接数
            try:
                conn = self._create_connection()
                self._connection_queue.put(conn)
            except Exception as e:
                logger.error(f"创建初始数据库连接失败: {e}")
        
        logger.info("✓ 数据库连接池初始化成功")
    
    def _create_connection(self):
        """创建新的数据库连接"""
        return pymysql.connect(
            host=DB_CONFIG['host'],
            port=3306,
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password'],
            database=DB_CONFIG['database'],
            charset=DB_CONFIG['charset'],
            autocommit=True
        )
    
    def get_connection(self):
        """获取数据库连接"""
        try:
            # 尝试从队列获取连接
            if not self._connection_queue.empty():
                try:
                    conn = self._connection_queue.get_nowait()
                    # 检查连接是否仍然有效
                    try:
                        conn.ping(reconnect=True)
                        return conn
                    except:
                        # 连接无效，创建新的
                        conn.close()
                        return self._create_connection()
                except queue.Empty:
                    pass
            
            # 队列为空，创建新连接
            return self._create_connection()
        except Exception as e:
            logger.error(f"获取数据库连接失败: {e}")
            raise
    
    def return_connection(self, conn):
        """归还数据库连接到连接池"""
        try:
            if conn and self._connection_queue.qsize() < self._max_connections:
                # 检查连接是否仍然有效
                try:
                    conn.ping(reconnect=True)
                    self._connection_queue.put(conn)
                except:
                    conn.close()
            else:
                if conn:
                    conn.close()
        except Exception as e:
            logger.error(f"归还数据库连接失败: {e}")
            if conn:
                conn.close()
    
    @contextmanager
    def get_cursor(self):
        """获取数据库连接的上下文管理器"""
        conn = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            yield cursor
            conn.commit()
        except Exception:
            if conn:
                conn.rollback()
            raise
        finally:
            if conn:
                self.return_connection(conn)
    
    def execute_query(self, query: str, params: tuple = None, fetch_one: bool = False):
        """执行查询并返回结果"""
        with self.get_cursor() as cursor:
            cursor.execute(query, params or ())
            if fetch_one:
                return cursor.fetchone()
            return cursor.fetchall()
    
    def execute_update(self, query: str, params: tuple = None) -> int:
        """执行更新操作并返回影响的行数"""
        with self.get_cursor() as cursor:
            cursor.execute(query, params or ())
            return cursor.rowcount
    
    def close_all(self):
        """关闭所有连接"""
        if not self._connection_queue:
            return  # 已经关闭
        
        # 标记为已关闭
        connection_queue = self._connection_queue
        self._connection_queue = None
        
        if connection_queue:
            while not connection_queue.empty():
                try:
                    conn = connection_queue.get_nowait()
                    if conn:
                        conn.close()
                except:
                    pass
            logger.debug("数据库连接池已关闭")


# 表结构SQL常量
_VIDEOS_TABLE_SQL = """
    CREATE TABLE IF NOT EXISTS videos (
        id INT AUTO_INCREMENT PRIMARY KEY,
        title VARCHAR(500) NOT NULL,
        link VARCHAR(1000) NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

_COMMENTS_TABLE_SQL = """
    CREATE TABLE IF NOT EXISTS comments (
        id INT AUTO_INCREMENT PRIMARY KEY,
        video_id INT NOT NULL,
        username VARCHAR(100) NOT NULL,
        comment TEXT NOT NULL,
        likes INT DEFAULT 0,
        comment_time DATETIME,
        ip_location VARCHAR(50),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (video_id) REFERENCES videos(id) ON DELETE CASCADE,
        KEY idx_video_id (video_id),
        KEY idx_username (username),
        KEY idx_comment_time (comment_time)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""


def init_database_tables(db_manager: DatabaseManager):
    """初始化数据库表结构（使用连接池）"""
    try:
        # 创建视频表
        db_manager.execute_update(_VIDEOS_TABLE_SQL)
        
        # 创建评论表
        db_manager.execute_update(_COMMENTS_TABLE_SQL)
        
        # 修改现有表的link字段长度（如果表已存在）
        db_manager.execute_update("""
            ALTER TABLE videos 
            MODIFY COLUMN link VARCHAR(1000) NOT NULL
        """)
        
        logger.info("数据库表初始化完成")
    except Exception as e:
        logger.error(f"数据库表初始化失败: {e}")
        raise


def get_database_stats(db_manager: DatabaseManager):
    """获取数据库统计信息（使用连接池）"""
    try:
        # 获取视频数量
        video_count = _get_table_count(db_manager, "videos")
        
        # 获取评论数量
        comment_count = _get_table_count(db_manager, "comments")
        
        return video_count, comment_count
    except Exception as e:
        logger.error(f"获取数据库统计失败: {e}")
        return None, None


def _get_table_count(db_manager: DatabaseManager, table_name: str) -> int:
    """获取指定表的记录数量"""
    result = db_manager.execute_query(
        f"SELECT COUNT(*) FROM {table_name}",
        fetch_one=True
    )
    return result[0] if result else 0