# -*- coding: utf-8 -*-
"""
主页采集器 - 负责从B站主页获取推荐视频列表
"""

import asyncio
import logging
from typing import List, Tuple
from DrissionPage import Chromium, ChromiumOptions

from bilibili_scraper.fetchers.base_fetcher import BaseFetcher
from bilibili_scraper.config import BROWSER_PATH, COOKIES, SCROLL_TIME

logger = logging.getLogger(__name__)


class HomepageFetcher(BaseFetcher):
    """主页视频获取器 - 负责从B站主页获取推荐视频"""
    
    def __init__(self):
        super().__init__()
        self.browser = None
        
    def init_browser(self) -> bool:
        """初始化浏览器"""
        try:
            # 配置浏览器选项
            co = ChromiumOptions()
            co.no_imgs(False).mute(True)
            co.auto_port(True)
            if BROWSER_PATH:
                co.set_browser_path(BROWSER_PATH)
            
            # 创建浏览器实例
            logger.info("正在初始化主页采集浏览器...")
            self.browser = Chromium(co)
            
            # 设置cookies
            for cookie in COOKIES[0]:  # COOKIES 是列表的列表
                self.browser.set.cookies(cookie)
            
            logger.info("主页采集浏览器初始化成功")
            return True
            
        except Exception as e:
            logger.error(f"初始化主页采集浏览器失败: {str(e)}")
            return False
    
    async def fetch_all_videos(self) -> List[Tuple[str, str]]:
        """获取主页推荐的所有视频"""
        # 初始化浏览器
        if not self.init_browser():
            return []
        
        try:
            tab = self.browser.latest_tab
            tab.get("https://www.bilibili.com/")
            
            # 等待页面加载完成
            logger.info("等待页面加载完成...")
            await asyncio.sleep(3)

            # 自动下滑获取视频
            tab.run_js('window.myInter=setInterval(function(){window.scrollBy(0, 100)}, 100);')
            await asyncio.sleep(SCROLL_TIME)
            tab.run_js('clearInterval(window.myInter);')

            # 收集所有视频信息
            video_list = []
            filtered_count = 0  # 记录过滤掉的视频数量
            # //section[@class="note-item"]
            for ele in tab.eles('x://div[@class="bili-feed-card"]'):
                try:
                    title = ele.ele('x://h3/a').text
                    # 提取链接并修剪长度，只保留前200个字符
                    link_element = ele.ele('x://h3/a')
                    link = link_element.link[:200] if len(link_element.link) > 200 else link_element.link
                    
                    # //a[@class="cover mask ld"]  
                    # //a[@class="title"]/span   //h3/a
                    # 检查是否为直播或广告
                    is_filtered = False
                    
                    # 检查标题中是否包含直播相关关键词
                    if any(keyword in title for keyword in ["直播", "live", "Live"]):
                        is_filtered = True
                        filtered_count += 1
                        logger.debug(f"过滤直播视频: {title}")
                    
                    # 检查标题中是否包含广告关键词
                    if any(keyword in title for keyword in ["广告","魔兽世界"]):
                        is_filtered = True
                        filtered_count += 1
                        logger.debug(f"过滤广告视频: {title}")
                    
                    # 检查链接中是否包含直播相关关键词
                    if not is_filtered and link and ("live.xiaohongshu.com" in link or "live" in link or "cm.xiaohongshu.com" in link):
                        is_filtered = True
                        filtered_count += 1
                        logger.debug(f"过滤直播视频(链接检测): {title}")
                    
                    # 如果没有被过滤，则添加到视频列表
                    if not is_filtered:
                        # 只记录到日志文件，不显示在控制台
                        logger.debug(f"准备处理视频: {title} - 链接: {link}")
                        video_list.append((title, link))
                except Exception as e:
                    logger.error("获取视频信息失败", e)
                    continue

            # 关闭主浏览器
            self.browser.quit()
            
            # 在控制台显示获取到的视频数量和过滤情况
            if filtered_count > 0:
                logger.info(f"成功获取 {len(video_list)} 个视频链接，已过滤 {filtered_count} 个直播/广告视频")
            else:
                logger.info(f"成功获取 {len(video_list)} 个视频链接")
            
            # 记录详细信息到日志文件
            logger.debug(f"获取视频总数: {len(video_list) + filtered_count}，过滤数量: {filtered_count}，实际处理数量: {len(video_list)}")
            
            return video_list
            
        except Exception as e:
            logger.error(f"获取主页视频时出错: {str(e)}")
            return []
        finally:
            # 清理资源
            self.cleanup()
    
    def cleanup(self):
        """清理浏览器资源"""
        try:
            if self.browser:
                self.browser.quit()
                logger.info("主页采集浏览器已关闭")
        except Exception as e:
            logger.error(f"关闭主页采集浏览器时出错: {str(e)}")


# 测试代码
if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)
    
    fetcher = HomepageFetcher()
    
    async def test():
        videos = await fetcher.fetch_all_videos()
        
        print(f"\n获取到 {len(videos)} 个视频:")
        for i, (title, link) in enumerate(videos[:5], 1):  # 只显示前5个
            print(f"{i}. {title}")
            print(f"   链接: {link}")
        
        if len(videos) > 5:
            print(f"... 还有 {len(videos) - 5} 个视频")
    
    asyncio.run(test())