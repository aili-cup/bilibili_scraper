# -*- coding: utf-8 -*-
"""
数据采集器模块

包含各种视频采集器：主页采集、搜索采集、博主采集等
"""

from bilibili_scraper.fetchers.base_fetcher import BaseFetcher
from bilibili_scraper.fetchers.search_fetcher import SearchFetcher
from bilibili_scraper.fetchers.blogger_fetcher import BloggerFetcher
from bilibili_scraper.fetchers.homepage_fetcher import HomepageFetcher

__all__ = ["BaseFetcher", "SearchFetcher", "BloggerFetcher", "HomepageFetcher"]