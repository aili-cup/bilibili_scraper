# -*- coding: utf-8 -*-
"""
浏览器管理模块

负责浏览器实例管理、多标签页并行处理、资源清理等
"""

import time
import datetime
import threading
import queue
import logging
import subprocess
import sys
from typing import Optional, Dict, Any, List, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed

from DrissionPage import Chromium, ChromiumOptions

from bilibili_scraper.config import BROWSER_PATH, COOKIES, SCROLL_TIME
from bilibili_scraper.database import DatabaseManager

logger = logging.getLogger(__name__)


class ParallelBrowserManager:
    """并行浏览器管理器，管理单个浏览器实例和多个标签页的并行处理"""
    
    def __init__(self, max_concurrent_tabs):
        self.browser = None
        self.max_concurrent_tabs = max_concurrent_tabs
        self.failed_videos = []  # 记录处理失败的视频
        self.lock = threading.Lock()  # 线程锁，用于保护共享资源
        
    def _retry_operation(self, operation, max_retries=3, operation_name="操作"):
        """重试操作的通用方法"""
        for attempt in range(max_retries):
            try:
                return operation(attempt)
            except Exception as e:
                logger.warning(f"{operation_name} 第{attempt + 1}次尝试失败 - {e}")
                if attempt < max_retries - 1:
                    time.sleep(2)  # 等待后重试
                    continue
                else:
                    raise
        return None
        
    def init_browser(self):
        """初始化浏览器并设置cookies"""
        if not self.browser:
            # 创建独立的 ChromiumOptions 对象，确保每个浏览器实例有独立配置
            local_co = ChromiumOptions()
            local_co.no_imgs(False).mute(True)
            local_co.auto_port(True)  # 自动分配端口，确保每个浏览器实例端口不同
            if BROWSER_PATH:
                local_co.set_browser_path(BROWSER_PATH)
            
            # 创建独立的浏览器实例
            self.browser = Chromium(addr_or_opts=local_co)
            
            # 设置cookies到浏览器（所有标签页共享）
            for cookie in COOKIES[0]:
                self.browser.set.cookies(cookie)
            logger.debug("浏览器初始化成功，cookies已设置")
    
    def process_video_in_parallel(self, video_info, max_retries=3, timeout=30):
        """并行处理单个视频（同步方法，可在线程中运行）"""
        title, link = video_info
        
        def process_video_operation(attempt):
            """处理视频的内部操作"""
            tab = None
            try:
                # 创建新标签页
                with self.lock:
                    tab = self.browser.new_tab()
                logger.debug(f"第{attempt + 1}次尝试处理视频: {title}")
                
                # 处理视频（同步处理）
                result = self._process_video_in_tab_sync(tab, video_info, timeout)
                
                if "处理完成" in result:
                    logger.debug(f"视频处理成功: {title}")
                    return result
                else:
                    raise Exception(f"视频处理失败: {result}")
                    
            finally:
                # 确保标签页被关闭
                if tab:
                    try:
                        tab.close()
                    except Exception as e:
                        logger.error(f"关闭标签页时出错 - {e}")
        
        try:
            # 使用重试操作处理视频
            result = self._retry_operation(
                process_video_operation,
                max_retries=max_retries,
                operation_name=f"处理视频({title})"
            )
            return result
        except Exception as e:
            error_msg = f"视频 {title}: 处理失败 - {e}"
            with self.lock:
                self.failed_videos.append((title, link, error_msg))
            return error_msg
    
    def _save_video_to_db(self, title: str, link: str) -> Optional[int]:
        """使用连接池保存视频信息到数据库"""
        conn = None
        try:
            # 获取连接并开始事务
            conn = DatabaseManager().get_connection()
            with conn.cursor() as cursor:
                # 插入视频信息
                cursor.execute(
                    "INSERT INTO videos (title, link) VALUES (%s, %s)",
                    (title, link)
                )
                
                # 获取插入的视频ID
                video_id = cursor.lastrowid
                
                # 立即提交事务，确保video_id立即可用
                conn.commit()
                
                if video_id:
                    logger.debug(f"视频保存成功: {title} (ID: {video_id})")
                return video_id
                
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"保存视频失败: {title} - {e}")
            return None
        finally:
            if conn:
                DatabaseManager().return_connection(conn)
    
    def _save_comment_to_db(self, video_id: int, username: str, comment: str, likes: int, comment_time: datetime, ip_location: str) -> bool:
        """使用连接池保存评论到数据库"""
        conn = None
        try:
            # 首先验证 video_id 是否存在
            result = DatabaseManager().execute_query(
                "SELECT id FROM videos WHERE id = %s", 
                (video_id,), 
                fetch_one=True
            )
            
            if not result:
                logger.error(f"视频ID {video_id} 不存在，无法保存评论")
                return False
            
            # 获取连接并开始事务
            conn = DatabaseManager().get_connection()
            with conn.cursor() as cursor:
                # 重新验证 video_id（在事务中）
                cursor.execute("SELECT id FROM videos WHERE id = %s FOR UPDATE", (video_id,))
                if not cursor.fetchone():
                    logger.error(f"视频ID {video_id} 在事务中不存在")
                    return False
                
                # 插入新评论
                cursor.execute(
                    """INSERT INTO comments 
                    (video_id, username, comment, likes, comment_time, ip_location) 
                    VALUES (%s, %s, %s, %s, %s, %s)""",
                    (video_id, username, comment, likes, comment_time, ip_location)
                )
                
                conn.commit()
                return True
                
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"保存评论失败: {username} - {e}")
            return False
        finally:
            if conn:
                DatabaseManager().return_connection(conn)
    
    def _process_video_in_tab_sync(self, tab, video_info, timeout=30):
        """在指定标签页中同步处理单个视频"""
        title, link = video_info
        try:
            logger.debug(f"处理视频: {title}")
            
            # 保存视频信息到数据库
            video_id = self._save_video_to_db(title, link)
            if not video_id:
                return f"视频 {title}: 保存视频信息失败"
            
            # 启动评论监听
            self._start_comment_listener(tab)
            
            # 访问视频页面
            self._access_video_page(tab, link)
            
            # 滚动页面加载更多评论
            self._scroll_page_for_comments(tab)
            
            comment_count = 0
            saved_count = 0
            
            def process_comment_item(item):
                """处理单个评论项"""
                nonlocal comment_count, saved_count
                try:
                    # 获取评论信息
                    username = item['member']['uname']
                    comment = item['content']['message']
                    likes = item['like']
                    ctime = item['ctime']
                    local_time = datetime.datetime.fromtimestamp(ctime)
                    
                    

                    # 获取IP属地
                    ip_location = self._extract_ip_location(item)
                    
                    # 保存评论到数据库
                    db_success = self._save_comment_to_db(
                        video_id, username, comment, likes, local_time, ip_location
                    )
                    
                    if db_success:
                        saved_count += 1
                        if saved_count % 100 == 0:  # 每100条评论记录一次进度到日志文件
                            logger.debug(f"  已保存 {saved_count} 条评论...")
                    
                    comment_count += 1
                    return True
                except Exception as e:
                    logger.error(f"处理评论时出错 - {e}")
                    return False
            
            # 收集评论
            self._collect_comments_with_retry(tab, title, process_comment_item)
            
            # 清理标签页资源
            self._cleanup_tab_resources(tab)
            
            # 如果没有获取到评论，记录可能的原因
            if comment_count == 0:
                logger.debug(f"视频 {title} 未获取到任何评论，可能是无评论视频或评论加载失败")
            
            result = f"视频 {title}: 处理完成，获取 {comment_count} 条评论，数据库保存 {saved_count} 条"
            return result
            
        except Exception as e:
            return f"视频 {title}: 处理失败 - {e}"
    
    def _access_video_page(self, tab, link: str):
        """访问视频页面"""
        tab.get(link)
        time.sleep(3)  # 等待页面加载
    
    def _start_comment_listener(self, tab):
        """启动评论监听"""
        tab.listen.start(['https://api.bilibili.com/x/v2/reply/wbi/main','https://api.bilibili.com/x/v2/reply/reply'])
    def _scroll_page_for_comments(self, tab):
        """滚动页面加载更多评论"""
        tab.run_js('window.myInter=setInterval(function(){window.scrollBy(0, 200)}, 150);')
        time.sleep(SCROLL_TIME)
        tab.run_js('clearInterval(window.myInter);')
    
    def _collect_comments_with_retry(self, tab, title: str, process_comment_item):
        """使用重试方法收集评论"""
        def collect_comments(attempt):
            has_data = False
            for packet in tab.listen.steps(timeout=10):
                if packet.response and packet.response.body:
                    has_data = True
                    # 检查是否有评论数据
                    if 'data' in packet.response.body and 'replies' in packet.response.body['data']:
                        for item in packet.response.body['data']['replies']:
                            process_comment_item(item)
            # replies
            # 如果没有接收到任何数据包，记录该视频可能无评论
            if not has_data:
                logger.debug(f"视频 {title} 未接收到评论数据包，可能无评论或评论加载失败")
            
            return True
        
        try:
            self._retry_operation(
                collect_comments,
                max_retries=3,
                operation_name=f"收集评论({title})"
            )
        except Exception as e:
            logger.error(f"收集评论失败: {title} - {e}")
    
    def _extract_ip_location(self, item: Dict[str, Any]) -> str:
        """从评论项中提取IP属地"""
        try:
            ip_full = item['reply_control']['location']
            if ip_full and '：' in ip_full:
                return ip_full.split('：')[1]
            else:
                return ip_full or "未知"
        except (KeyError, TypeError):
            return "未知"
    
    def _cleanup_tab_resources(self, tab):
        """清理标签页资源"""
        try:
            tab.listen.clear()
        except Exception as e:
            logger.error(f"清理标签页资源时出错 - {e}")
    
    def close_browser(self):
        """关闭浏览器"""
        if self.browser:
            try:
                self.browser.quit()
                logger.debug("浏览器已关闭")
            except Exception as e:
                logger.error(f"关闭浏览器失败 - {e}")
        
        logger.debug("并行管理器已关闭")
    
    def get_failed_videos(self):
        """获取处理失败的视频列表"""
        return self.failed_videos


class MultiBrowserManager:
    """多浏览器管理器，管理多个浏览器实例，每个实例可以有自己的标签页池"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.browser_count = self.config.get('browser_count', 2)
        self.max_tabs_per_browser = self.config.get('max_tabs_per_browser', 4)
        self.load_balancing = self.config.get('load_balancing', 'round_robin')
        self.browser_reuse = self.config.get('browser_reuse', True)
        
        self.browser_managers: List[ParallelBrowserManager] = []
        self.browser_status: List[Dict[str, Any]] = []  # 每个浏览器的状态信息
        self.lock = threading.Lock()  # 线程锁，用于保护共享资源
        self.task_queue = queue.Queue()  # 任务队列
        self.failed_videos = []  # 所有浏览器处理失败的视频
        self._last_browser_index = -1  # 轮询索引初始化
        
        # 初始化浏览器管理器
        self._init_browser_managers()
    
    def _init_browser_managers(self):
        """初始化所有浏览器管理器"""
        logger.info(f"初始化 {self.browser_count} 个浏览器实例...")
        
        for i in range(self.browser_count):
            try:
                # 创建浏览器管理器
                browser_manager = ParallelBrowserManager(max_concurrent_tabs=self.max_tabs_per_browser)
                
                # 初始化浏览器
                browser_manager.init_browser()
                
                # 添加到管理器列表
                self.browser_managers.append(browser_manager)
                
                # 初始化状态信息
                self.browser_status.append({
                    'id': i,
                    'manager': browser_manager,
                    'active_tabs': 0,  # 当前活跃标签页数
                    'total_processed': 0,  # 总共处理的视频数
                    'failed_count': 0,  # 失败次数
                    'last_used': time.time(),  # 最后使用时间
                    'healthy': True  # 健康状态
                })
                
                logger.info(f"  浏览器实例 {i+1}/{self.browser_count} 初始化成功")
                
            except Exception as e:
                logger.error(f"初始化浏览器实例 {i+1} 失败", e)
                # 如果浏览器初始化失败，减少浏览器数量
                self.browser_count = len(self.browser_managers)
                break
        
        if self.browser_count > 0:
            logger.info(f"✓ 成功初始化 {self.browser_count} 个浏览器实例")
        else:
            raise Exception("无法初始化任何浏览器实例")
    
    def _get_next_browser_index(self) -> int:
        """根据负载均衡策略获取下一个浏览器的索引"""
        if self.load_balancing == 'load_based':
            # 基于负载的分配：选择活跃标签页最少的浏览器
            with self.lock:
                min_load = float('inf')
                selected_index = 0
                
                for i, status in enumerate(self.browser_status):
                    if not status['healthy']:
                        continue
                    
                    load = status['active_tabs']
                    if load < min_load:
                        min_load = load
                        selected_index = i
                
                return selected_index
        else:
            # 默认使用轮询分配
            with self.lock:
                for i in range(self.browser_count):
                    idx = (self._last_browser_index + i + 1) % self.browser_count
                    if self.browser_status[idx]['healthy']:
                        self._last_browser_index = idx
                        return idx
                
                # 如果没有健康的浏览器，返回第一个
                return 0
    
    def _update_browser_status(self, browser_index: int, active_tabs_delta: int = 0, 
                                processed_delta: int = 0, failed_delta: int = 0):
        """更新浏览器状态"""
        with self.lock:
            if 0 <= browser_index < len(self.browser_status):
                status = self.browser_status[browser_index]
                status['active_tabs'] = max(0, status['active_tabs'] + active_tabs_delta)
                status['total_processed'] += processed_delta
                status['failed_count'] += failed_delta
                status['last_used'] = time.time()
    
    def process_video(self, video_info: Tuple[str, str]) -> str:
        """处理单个视频（选择浏览器并分配任务）"""
        title, link = video_info
        
        # 选择浏览器
        browser_index = self._get_next_browser_index()
        browser_manager = self.browser_managers[browser_index]
        
        # 更新状态：增加活跃标签页
        self._update_browser_status(browser_index, active_tabs_delta=1)
        
        try:
            # 处理视频
            result = browser_manager.process_video_in_parallel(video_info)
            
            # 更新状态：减少活跃标签页，增加处理计数
            self._update_browser_status(browser_index, active_tabs_delta=-1, processed_delta=1)
            
            # 检查结果
            if "处理完成" in result:
                return result
            else:
                # 处理失败
                self._update_browser_status(browser_index, failed_delta=1)
                with self.lock:
                    self.failed_videos.append((title, link, result))
                return result
                
        except Exception as e:
            # 处理异常
            self._update_browser_status(browser_index, active_tabs_delta=-1, failed_delta=1)
            error_msg = f"视频 {title}: 处理异常 - {e}"
            with self.lock:
                self.failed_videos.append((title, link, error_msg))
            
            # 标记浏览器为不健康
            with self.lock:
                self.browser_status[browser_index]['healthy'] = False
            
            logger.error(f"浏览器实例 {browser_index} 处理失败，标记为不健康 - {e}")
            return error_msg
    
    def process_videos_in_parallel(self, video_list: List[Tuple[str, str]]) -> Tuple[int, int]:
        """并行处理视频列表（使用多浏览器）"""
        logger.info(f"\n开始使用多浏览器并行处理 {len(video_list)} 个视频...")
        logger.info(f"浏览器数量: {self.browser_count}, 每个浏览器最大标签页: {self.max_tabs_per_browser}")
        logger.info("=" * 60)
        
        success_count = 0
        fail_count = 0
        
        # 初始化轮询索引
        self._last_browser_index = -1
        
        # 计算最大并发数
        max_concurrent = min(len(video_list), self.browser_count * self.max_tabs_per_browser)
        logger.debug(f"最大并发数: {max_concurrent}")
        
        with ThreadPoolExecutor(max_workers=max_concurrent) as executor:
            # 提交所有任务到线程池
            future_to_video = {
                executor.submit(self.process_video, video): video 
                for video in video_list
            }
            
            # 等待所有任务完成
            for future in as_completed(future_to_video):
                video = future_to_video[future]
                title, link = video
                
                try:
                    result = future.result()
                    # 详细处理结果只记录到日志文件
                    logger.debug(result)
                    
                    if "处理完成" in result:
                        success_count += 1
                        # 每处理完10个视频在控制台显示一次进度
                        if (success_count + fail_count) % 10 == 0:
                            logger.info(f"进度: 成功 {success_count} 个，失败 {fail_count} 个")
                    else:
                        fail_count += 1
                except Exception as e:
                    # 详细错误只记录到日志文件
                    logger.error(f"视频 {title}: 处理异常 - {e}")
                    fail_count += 1
        
        return success_count, fail_count
    
    def get_overall_stats(self) -> Dict[str, Any]:
        """获取整体统计信息"""
        with self.lock:
            total_active_tabs = sum(status['active_tabs'] for status in self.browser_status)
            total_processed = sum(status['total_processed'] for status in self.browser_status)
            total_failed = sum(status['failed_count'] for status in self.browser_status)
            healthy_browsers = sum(1 for status in self.browser_status if status['healthy'])
            
            return {
                'total_browsers': self.browser_count,
                'healthy_browsers': healthy_browsers,
                'total_active_tabs': total_active_tabs,
                'total_processed': total_processed,
                'total_failed': total_failed,
                'failed_videos_count': len(self.failed_videos)
            }
    
    def display_status(self):
        """显示所有浏览器的状态"""
        stats = self.get_overall_stats()
        
        # 详细状态信息记录到日志文件
        logger.debug("\n" + "=" * 60)
        logger.debug("多浏览器管理器状态:")
        logger.debug(f"  总浏览器数: {stats['total_browsers']}")
        logger.debug(f"  健康浏览器数: {stats['healthy_browsers']}")
        logger.debug(f"  活跃标签页总数: {stats['total_active_tabs']}")
        logger.debug(f"  已处理视频总数: {stats['total_processed']}")
        logger.debug(f"  失败次数: {stats['total_failed']}")
        
        # 显示每个浏览器的详细状态（仅记录到日志文件）
        logger.debug("\n各个浏览器实例状态:")
        for i, status in enumerate(self.browser_status):
            health_status = "健康" if status['healthy'] else "不健康"
            logger.debug(
                f"  浏览器 {i+1}: 活跃标签页={status['active_tabs']}, "
                f"已处理={status['total_processed']}, 失败={status['failed_count']}, "
                f"状态={health_status}"
            )
    
    def get_failed_videos(self):
        """获取所有处理失败的视频列表"""
        with self.lock:
            # 合并所有浏览器的失败视频
            all_failed = self.failed_videos.copy()
            for browser_manager in self.browser_managers:
                all_failed.extend(browser_manager.get_failed_videos())
            return all_failed
    
    def close_all_browsers(self):
        """关闭所有浏览器 - 确保在所有情况下都能正确关闭"""
        # 检查是否已经关闭
        if not self.browser_managers:
            return
        
        # 只记录到日志文件，不在控制台显示
        logger.debug("正在关闭所有浏览器实例...")
        
        closed_count = 0
        for i, browser_manager in enumerate(self.browser_managers):
            try:
                # 尝试关闭浏览器
                if hasattr(browser_manager, 'browser') and browser_manager.browser:
                    try:
                        browser_manager.browser.quit()
                        logger.debug(f"浏览器 {i+1} 已关闭")
                        closed_count += 1
                    except Exception as e:
                        logger.error(f"关闭浏览器 {i+1} 失败 - {e}")
                
                # 也调用管理器的close_browser方法
                browser_manager.close_browser()
                
            except Exception as e:
                logger.error(f"关闭浏览器实例 {i+1} 时出错 - {e}")
        
        # 清理管理器列表
        self.browser_managers.clear()
        self.browser_status.clear()
        
        # 只在控制台显示最终结果
        logger.info(f"✓ 已关闭 {closed_count}/{self.browser_count} 个浏览器实例")
        logger.debug("所有浏览器实例已清理")
        
        # 强制清理可能残留的进程
        self._force_cleanup_browser_processes()
    
    def _force_cleanup_browser_processes(self):
        """强制清理浏览器进程"""
        try:
            if sys.platform == "win32":
                # 在Windows上强制关闭Chrome进程
                subprocess.run(["taskkill", "/IM", "chrome.exe", "/F"], 
                            capture_output=True, shell=True)
                subprocess.run(["taskkill", "/IM", "chromium.exe", "/F"], 
                            capture_output=True, shell=True)
                logger.debug("✓ 已强制清理浏览器进程")
        except Exception as e:
            logger.error("强制清理浏览器进程时出错", e)