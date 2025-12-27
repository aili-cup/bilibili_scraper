# -*- coding: utf-8 -*-
"""
主程序入口

B站视频评论采集工具的主程序入口，支持命令行参数和多种运行模式
"""

import asyncio
import argparse
import atexit

from bilibili_scraper.logger import setup_logger
from bilibili_scraper.database import DatabaseManager, init_database_tables, get_database_stats
from bilibili_scraper.browser_manager import MultiBrowserManager
from bilibili_scraper.fetchers import SearchFetcher, BloggerFetcher, HomepageFetcher
from bilibili_scraper.config import RUN_MODE, SEARCH_CONFIG, BLOGGER_CONFIG, MULTI_BROWSER_CONFIG

logger = setup_logger()

# 全局数据库管理器实例
db_manager = DatabaseManager()

# 添加清理标志，防止多次清理
cleanup_called = False


# 程序退出时的清理函数
def cleanup_on_exit():
    """程序退出时的清理函数"""
    global cleanup_called
    if cleanup_called:
        return  # 防止多次调用
    
    cleanup_called = True
    try:
        # 关闭所有浏览器
        if 'multi_browser_manager' in globals() and multi_browser_manager:
            multi_browser_manager.close_all_browsers()
        
        # 关闭数据库连接池
        if 'db_manager' in globals() and db_manager:
            db_manager.close_all()
        
        logger.info("程序已正常退出")
    except Exception as e:
        logger.error(f"程序退出时清理资源失败: {e}")


# 注册退出时的清理函数
atexit.register(cleanup_on_exit)


async def get_video_list(mode: str = None, keyword: str = None, blogger: str = None) -> list:
    """获取视频列表"""
    # 确定运行模式
    if mode is None:
        mode = RUN_MODE
    
    # 确定搜索关键词或博主名
    if mode == 'search' and keyword is None:
        keyword = SEARCH_CONFIG['default_keyword']
    elif mode == 'blogger' and blogger is None:
        blogger = BLOGGER_CONFIG['default_blogger']
    
    logger.info(f"运行模式: {mode}")
    if mode == 'search':
        logger.info(f"搜索关键词: {keyword}")
    elif mode == 'blogger':
        logger.info(f"采集博主: {blogger}")
    
    # 获取视频列表
    video_list = []
    if mode == 'search':
        # 搜索模式：使用搜索功能获取视频
        logger.info("正在搜索视频...")
        fetcher = SearchFetcher()
        video_list = fetcher.fetch_all_videos(keyword, SEARCH_CONFIG['max_search_pages'])
    elif mode == 'blogger':
        # 博主模式：使用博主采集功能获取视频
        logger.info("正在采集博主视频...")
        fetcher = BloggerFetcher()
        video_list = fetcher.fetch_all_videos(blogger, BLOGGER_CONFIG['max_blogger_pages'])
    else:
        # 主页模式：使用原有的主页获取功能
        logger.info("正在获取主页视频...")
        fetcher = HomepageFetcher()
        video_list = await fetcher.fetch_all_videos()
    
    if not video_list:
        logger.error("未获取到任何视频，程序退出")
        return []
    
    logger.info(f"成功获取 {len(video_list)} 个视频")
    return video_list


async def main_parallel(mode: str = None, keyword: str = None, blogger: str = None):
    """并行主函数 - 使用多浏览器多线程真正并行处理视频"""
    logger.info("正在初始化数据存储...")
    
    # 确保数据库表存在
    try:
        init_database_tables(db_manager)
    except Exception as e:
        logger.error(f"数据库表初始化失败: {e}")
        return
    
    logger.info("数据存储初始化成功！")
    
    # 获取视频列表
    video_list = await get_video_list(mode, keyword, blogger)
    
    if not video_list:
        return
    
    # 创建多浏览器管理器
    logger.info("\n创建多浏览器管理器...")
    global multi_browser_manager
    multi_browser_manager = MultiBrowserManager(MULTI_BROWSER_CONFIG)
    
    # 并行处理视频（使用多浏览器）
    success_count, fail_count = multi_browser_manager.process_videos_in_parallel(video_list)

    # 显示最终结果
    logger.info("=" * 60)
    logger.info(f"所有视频处理完成！成功: {success_count}, 失败: {fail_count}, 总计: {len(video_list)}")
    
    # 显示失败视频数量
    failed_count = len(multi_browser_manager.get_failed_videos())
    if failed_count > 0:
        logger.info(f"未能处理的视频有 {failed_count} 个（详见日志文件）")
    
    # 多浏览器状态和详细错误信息只记录到日志文件
    multi_browser_manager.display_status()
    _display_failed_videos_multi(multi_browser_manager)
    
    # 显示统计信息
    _display_database_stats()
    
    # 主动关闭所有浏览器
    multi_browser_manager.close_all_browsers()
    
    # 主动关闭数据库连接池
    db_manager.close_all()


def _display_failed_videos_multi(multi_browser_manager):
    """显示多浏览器管理器的处理失败的视频列表"""
    failed_videos = multi_browser_manager.get_failed_videos()
    if failed_videos:
        logger.info(f"\n有 {len(failed_videos)} 个视频处理失败")
        
        # 详细错误信息只记录到日志文件
        for title, link, error_msg in failed_videos:
            logger.error(f"失败视频: {title}")
            logger.error(f"  链接: {link}")
            logger.error(f"  错误: {error_msg}")


def _display_database_stats():
    """显示数据库统计信息"""
    video_count, comment_count = get_database_stats(db_manager)
    if video_count is not None and comment_count is not None:
        logger.info("\n数据统计:")
        logger.info(f"数据库视频总数: {video_count}")
        logger.info(f"数据库评论总数: {comment_count}")
        
        # 记录详细信息到日志文件
        logger.debug(f"成功保存的视频数量: {video_count}")
        logger.debug(f"成功保存的评论数量: {comment_count}")


def parse_arguments():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description='B站视频评论采集工具')
    parser.add_argument('--mode', type=str, choices=['homepage', 'search', 'blogger'], 
                        help='运行模式: homepage(主页模式), search(搜索模式) 或 blogger(博主模式)')
    parser.add_argument('--keyword', type=str, 
                        help='搜索关键词（仅在搜索模式下有效）')
    parser.add_argument('--blogger', type=str,
                        help='博主名（仅在博主模式下有效）')
    return parser.parse_args()


def main():
    """主函数入口"""
    try:
        # 解析命令行参数
        args = parse_arguments()
        
        # 运行主程序
        asyncio.run(main_parallel(mode=args.mode, keyword=args.keyword, blogger=args.blogger))
    except KeyboardInterrupt:
        logger.info("\n程序被用户中断")
    except Exception as e:
        logger.error(f"程序运行出错: {e}")


if __name__ == "__main__":
    main()