"""发现源解析：蜜柑搜索页的真实结构、Bangumi 直取条目与相关度。"""

from __future__ import annotations

import unittest

import httpx

from app.scrape.application.providers.bangumi import BangumiProvider, extract_subject_id
from app.scrape.application.providers.mikan import parse_search_hits

# 真实页面结构：标题在 div.an-text 的 title 属性里，海报在 data-src
MIKAN_HTML = """
<ul class="list-inline an-ul">
  <li>
    <a href="/Home/Bangumi/2335" target="_blank">
      <span data-src="/images/Bangumi/202012/0de4153a.jpg?width=400" class="b-lazy"></span>
      <div class="an-info"><div class="an-info-group">
        <div class="an-text" title="&#x8FDB;&#x51FB;&#x7684;&#x5DE8;&#x4EBA; &#x6700;&#x7EC8;&#x5B63;"
             style="white-space:nowrap;">&#x8FDB;&#x51FB;&#x7684;&#x5DE8;&#x4EBA;</div>
      </div></div>
    </a>
  </li>
  <li>
    <a href="/Home/Bangumi/2335" target="_blank"><div class="an-text" title="重复">重复</div></a>
  </li>
  <li>
    <a href="/Home/Bangumi/1948">无标题锚文本</a>
  </li>
</ul>
"""


class MikanParseTests(unittest.TestCase):
    def test_reads_nested_title_and_poster(self) -> None:
        hits = parse_search_hits(MIKAN_HTML, "进击的巨人", "https://mikanani.kas.pub")
        self.assertEqual([h.key for h in hits], ["mikan:2335", "mikan:1948"])
        self.assertEqual(hits[0].title, "进击的巨人 最终季")
        self.assertEqual(
            hits[0].thumbnail_url,
            "https://mikanani.kas.pub/images/Bangumi/202012/0de4153a.jpg?width=400",
        )
        # 没有 title 属性时退回锚文本
        self.assertEqual(hits[1].title, "无标题锚文本")

    def test_blank_title_falls_back_to_query(self) -> None:
        html = '<a href="/Home/Bangumi/7"><div class="an-info"><span></span></div></a>'
        hits = parse_search_hits(html, "搜索词", "https://mikanani.kas.pub")
        self.assertEqual(hits[0].title, "搜索词")
        self.assertIsNone(hits[0].thumbnail_url)


SUBJECT_JSON = {
    "id": 339326,
    "name": "異世界おじさん",
    "name_cn": "异世界舅舅",
    "date": "2022-07-06",
    "platform": "TV",
    "eps": 13,
    "summary": "简介",
    "tags": [{"name": "奇幻"}],
    "images": {"large": "https://lain.bgm.tv/pic/cover/l/1a/75/339326_v466V.jpg"},
    "rating": {"score": 7.8},
    "infobox": [{"key": "别名", "value": "异世界舅舅"}],
}

SEARCH_JSON = {
    "results": 2,
    "list": [
        {"id": 339326, "name_cn": "异世界舅舅", "images": {"large": "https://lain.bgm.tv/a.jpg"}},
        {"id": 10, "name_cn": "另一个", "images": {}},
    ],
}


class BangumiDirectTests(unittest.IsolatedAsyncioTestCase):
    def test_extract_subject_id(self) -> None:
        self.assertEqual(extract_subject_id("https://bgm.tv/subject/339326"), "339326")
        self.assertEqual(extract_subject_id("https://bangumi.tv/subject/12"), "12")
        self.assertEqual(extract_subject_id("bangumi:339326"), "339326")
        self.assertIsNone(extract_subject_id("86"))
        self.assertIsNone(extract_subject_id("异世界舅舅"))

    async def test_subject_url_returns_one_entry(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertIn("/v0/subjects/339326", str(request.url))
            return httpx.Response(200, json=SUBJECT_JSON)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            hits = await BangumiProvider(client).search("https://bgm.tv/subject/339326")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].key, "bangumi:339326")
        self.assertEqual(hits[0].title, "异世界舅舅")
        self.assertEqual(hits[0].relevance, 1.0)

    async def test_search_relevance_is_not_subject_id(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=SEARCH_JSON)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            hits = await BangumiProvider(client).search("异世界")
        self.assertEqual([h.relevance for h in hits], [1.0, 0.95])
        self.assertEqual(hits[0].key, "bangumi:339326")


if __name__ == "__main__":
    unittest.main()
