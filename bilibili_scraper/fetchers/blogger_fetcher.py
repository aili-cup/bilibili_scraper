# -*- coding: utf-8 -*-
"""
博主采集器 - 负责从指定博主页面获取视频列表
"""

import time
import logging
import traceback
from typing import List, Tuple, Optional
from DrissionPage import Chromium, ChromiumOptions
from DrissionPage.common import Keys
from lxml import etree

from bilibili_scraper.fetchers.base_fetcher import BaseFetcher
from bilibili_scraper.config import BROWSER_PATH, COOKIES, BLOGGER_CONFIG

logger = logging.getLogger(__name__)


def is_last_page_xpath(html_content: str) -> bool:
    """
    用XPath判断是否到达最后一页
    """
    try:
        if not html_content:
            logger.warning("HTML内容为空，无法判断是否为最后一页")
            return True
            
        tree = etree.HTML(html_content)
        
        # XPath定位："下一页"按钮 且 包含禁用标识
        # 匹配条件：文本=下一页 + (有disabled属性 OR 类包含vui_button--disabled)
        last_page_xpath = """
        //button[
            text()='下一页' 
            and contains(@class, 'vui_pagenation--btn-side') 
            and (@disabled or contains(@class, 'vui_button--disabled'))
        ]
        """
        
        # 查找符合"最后一页"特征的按钮
        disabled_btns = tree.xpath(last_page_xpath)
        
        # 存在则是最后一页，否则不是
        is_last = len(disabled_btns) > 0
        logger.debug(f"是否为最后一页: {is_last}")
        return is_last
        
    except Exception as e:
        logger.error(f"判断是否为最后一页时出错: {str(e)}")
        # 出错时假设是最后一页，防止无限循环
        return True


class BloggerFetcher(BaseFetcher):
    """博主视频获取器 - 负责从指定博主页面获取视频"""
    
    def __init__(self):
        super().__init__()
        self.config = BLOGGER_CONFIG
        self.browser = None
        self.search_tab = None
        self.results_tab = None
        self.blogger_tab = None
        self.video_list_tab = None
        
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
            logger.info("正在初始化博主采集浏览器...")
            self.browser = Chromium(co)
            
            # 设置cookies
            for cookie in COOKIES[0]:  # COOKIES 是列表的列表
                self.browser.set.cookies(cookie)
            
            logger.info("博主采集浏览器初始化成功")
            return True
            
        except Exception as e:
            logger.error(f"初始化博主采集浏览器失败: {str(e)}")
            return False
    
    def search_blogger(self, blogger_name: str) -> bool:
        """
        搜索博主并进入博主页面
        返回：是否成功
        """
        try:
            # 获取主标签页
            self.search_tab = self.browser.latest_tab
            
            # 访问B站主页
            logger.info(f"正在访问B站首页搜索博主: {blogger_name}")
            self.search_tab.get('https://bilibili.com/')
            
            # 查找搜索框并输入博主名
            logger.info("正在搜索博主...")
            try:
                search_input = self.search_tab.ele("x://input", timeout=10)
                if not search_input:
                    logger.error("无法找到搜索输入框")
                    return False
                    
                search_input.input(blogger_name)
                self.search_tab.actions.key_down(Keys.ENTER)
                logger.info(f"已提交搜索请求: {blogger_name}")
            except Exception as e:
                logger.error(f"搜索操作失败: {str(e)}")
                return False
            
            # 等待搜索结果加载
            time.sleep(3)
            
            # 切换到最新的标签页（搜索结果页）
            self.results_tab = self.browser.latest_tab
            
            # # 验证是否成功切换到搜索结果页
            # current_url = self.results_tab.url
            # if "search.bilibili.com" not in current_url:
            #     logger.warning(f"可能未正确切换到搜索结果页，当前URL: {current_url}")
            #     # 尝试重新获取标签页
            #     try:
            #         time.sleep(1)
            #         self.results_tab = self.browser.latest_tab
            #         logger.info(f"重新获取标签页，当前URL: {self.results_tab.url}")
            #     except Exception as e:
            #         logger.error(f"重新获取标签页失败: {str(e)}")
            
            # logger.info(f"搜索成功，当前页面: {self.results_tab.url}")
            
            # 切换到博主页面
            return self._go_to_blogger_page()
            
        except Exception as e:
            logger.error(f"搜索博主失败: {blogger_name} - {str(e)}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            return False
    
    def _go_to_blogger_page(self) -> bool:
        """
        进入博主个人页面
        返回：是否成功
        """
        try:
            logger.info("正在切换到博主页面...")
            
            # 点击博主头像进入博主页面
            try:
                avatar_element = self.results_tab.ele('x://div[@class="avatar-inner"]/div[@class="bili-avatar"]', timeout=10)
                if not avatar_element:
                    logger.error("无法找到博主头像元素")
                    return False
                    
                avatar_element.click()
                logger.info("已点击博主头像")
            except Exception as e:
                logger.error(f"点击博主头像失败: {str(e)}")
                return False
            
            # 等待页面加载
            time.sleep(3)
            
            # 切换到博主页面标签页
            self.blogger_tab = self.browser.latest_tab
            
            # 进入视频列表页面
            return self._go_to_video_list_page()
            
        except Exception as e:
            logger.error(f"进入博主页面失败: {str(e)}")
            return False
    
    def _go_to_video_list_page(self) -> bool:
        """
        进入博主的视频列表页面
        返回：是否成功
        """
        try:
            logger.info("正在切换到视频列表页面...")
            
            # 点击视频按钮
            try:
                video_button = self.blogger_tab.ele('x://button[@class="vui_button"]/span[1]', timeout=10)
                if not video_button:
                    logger.error("无法找到视频按钮")
                    return False
                    
                video_button.click()
                logger.info("已点击视频按钮")
            except Exception as e:
                logger.error(f"点击视频按钮失败: {str(e)}")
                return False
            
            # 等待页面加载
            time.sleep(3)
            
            # 切换到视频列表页面标签页
            self.video_list_tab = self.browser.latest_tab
            
            logger.info("成功进入博主视频列表页面")
            return True
            
        except Exception as e:
            logger.error(f"进入视频列表页面失败: {str(e)}")
            return False
    
    def fetch_videos_from_page(self, page_num: int) -> List[Tuple[str, str]]:
        """
        从当前页面获取视频列表
        返回：视频(标题, 链接)列表
        """
        video_data = []
        seen_links = set()  # 用于去重的集合
        
        try:
            logger.info(f"正在获取第 {page_num} 页的视频...")
            
            # 视频卡片选择器
            video_selector = 'x://div[@class="bili-video-card__details"]'
            
            # 获取当前页面的视频卡片
            video_elements = self.video_list_tab.eles(video_selector, timeout=10)
            
            if not video_elements:
                logger.warning(f"第 {page_num} 页未找到视频元素")
                return video_data
                
            logger.info(f"找到 {len(video_elements)} 个视频元素")
            
            # 提取每个视频的信息
            for idx, ele in enumerate(video_elements):
                try:
                    # 提取视频标题
                    title_element = ele.ele('x:/div[@class="bili-video-card__title"]')
                    if not title_element:
                        logger.warning(f"第 {page_num} 页第 {idx+1} 个视频缺少标题")
                        continue
                        
                    title = title_element.text
                    
                    # 提取视频链接并修剪长度
                    link_element = ele.ele('x:/div[@class="bili-video-card__title"]/a')
                    if not link_element:
                        logger.warning(f"第 {page_num} 页第 {idx+1} 个视频缺少链接")
                        continue
                        
                    # 修剪链接长度，只保留前200个字符
                    link = link_element.link[:200] if len(link_element.link) > 200 else link_element.link
                    
                    # 去重：只添加未出现过的视频链接
                    if link not in seen_links:
                        video_data.append((title, link))
                        seen_links.add(link)
                        logger.debug(f"采集到视频: {title} - {link}")
                    else:
                        logger.debug(f"跳过重复视频: {title}")
                    
                except Exception as e:
                    logger.error(f"提取第 {page_num} 页第 {idx+1} 个视频信息时出错: {str(e)}")
                    continue
            
            return video_data
            
        except Exception as e:
            logger.error(f"获取第 {page_num} 页视频时出错: {str(e)}")
            return video_data
    
    def go_to_next_page(self) -> bool:
        """
        跳转到下一页
        返回：是否成功跳转（False表示已是最后一页）
        """
        try:
            # 查找下一页按钮
            next_button = self.video_list_tab.ele('x://button[contains(text(), "下一页")]', timeout=5)
            if not next_button:
                logger.info("未找到下一页按钮，可能已到最后一页")
                return False
                
            # 判断是否为最后一页
            if is_last_page_xpath(next_button.html):
                logger.info("已到达最后一页")
                return False
                
            # 点击下一页
            logger.info("正在点击下一页...")
            self.video_list_tab.actions.click(next_button)
            
            # 等待页面加载
            time.sleep(2)
            return True
            
        except Exception as e:
            logger.error(f"跳转到下一页时出错: {str(e)}")
            return False
    
    def fetch_all_videos(self, blogger_name: str, max_pages: Optional[int] = None) -> List[Tuple[str, str]]:
        """
        获取博主所有页面的视频
        返回：所有视频的(标题, 链接)列表
        """
        if max_pages is None:
            max_pages = self.config['max_blogger_pages']
        
        all_videos = []
        seen_links = set()  # 用于去重的集合
        
        # 初始化浏览器
        if not self.init_browser():
            return all_videos
        
        try:
            # 搜索博主并进入视频列表页面
            if not self.search_blogger(blogger_name):
                return all_videos
            
            current_page = 1
            
            while current_page <= max_pages:
                try:
                    logger.info(f"正在处理第 {current_page}/{max_pages} 页...")
                    
                    # 获取当前页面的视频
                    page_videos = self.fetch_videos_from_page(current_page)
                    
                    # 去重：只添加未出现过的视频链接
                    for title, link in page_videos:
                        if link not in seen_links:
                            all_videos.append((title, link))
                            seen_links.add(link)
                            logger.debug(f"添加视频: {title}")
                    
                    logger.info(f"第 {current_page} 页获取到 {len(page_videos)} 个视频，实际添加 {len(all_videos)} 个")
                    
                    # 尝试跳转到下一页
                    if not self.go_to_next_page():
                        logger.info("已到达最后一页，停止采集")
                        break
                    
                    current_page += 1
                    
                except Exception as e:
                    logger.error(f"处理第 {current_page} 页时出错: {str(e)}")
                    break
            
            logger.info(f"博主视频采集完成！共获取 {len(all_videos)} 个视频")
            
            # 记录详细信息到日志文件
            logger.debug(f"获取视频总数: {len(all_videos)}，去重后数量: {len(all_videos)}")
            
            return all_videos
            
        except Exception as e:
            logger.error(f"获取博主所有视频时出错: {str(e)}")
            return all_videos
        finally:
            # 清理资源
            self.cleanup()
    
    def cleanup(self):
        """清理浏览器资源"""
        try:
            if self.browser:
                self.browser.quit()
                logger.info("博主采集浏览器已关闭")
        except Exception as e:
            logger.error(f"关闭博主采集浏览器时出错: {str(e)}")


# 测试代码
if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)
    
    fetcher = BloggerFetcher()
    videos = fetcher.fetch_all_videos(BLOGGER_CONFIG['default_blogger'], max_pages=BLOGGER_CONFIG['max_blogger_pages'])
    
    print(f"\n获取到 {len(videos)} 个视频:")
    for i, (title, link) in enumerate(videos[:5], 1):  # 只显示前5个
        print(f"{i}. {title}")
        print(f"   链接: {link}")
    
    if len(videos) > 5:
        print(f"... 还有 {len(videos) - 5} 个视频")