import asyncio

from ..core import SocialError, redact_html, sanitize_html, validate_url


class PgyAdapter:
    name = "pgy"
    capabilities = ["open", "read", "click_text", "search", "search_creator", "select_brand", "screenshot"]
    hosts = {"pgy.xiaohongshu.com"}
    allowed_clicks = {
        "找博主", "查看更多", "换一批", "下一页", "上一页", "搜索", "查找", "筛选",
        "笔记博主推荐", "直播博主推荐", "平台优选博主", "行业博主推荐", "新锐博主推荐",
        "图文", "视频", "用户", "综合", "确定", "取消", "搜笔记", "搜昵称",
        "立即选择", "去选择合作品牌",
    }

    def __init__(self, hub):
        self.hub = hub
        self.lock = asyncio.Lock()

    async def open(self, url):
        validate_url(url, self.hosts)
        return await self.hub.call("open", {"url": url})

    async def read(self, include_html=False):
        data = await self.hub.call("read", {"includeHtml": include_html})
        if include_html and data.get("html"):
            html = redact_html(sanitize_html(data["html"]))
            data["html"] = html[:30000]
            data["html_truncated"] = len(html) > 30000
        data["platform"] = self.name
        return data

    async def click_text(self, text):
        if text not in self.allowed_clicks:
            raise SocialError("ACTION_NOT_ALLOWED", "只允许点击导航、筛选和分页控件")
        return await self.hub.call("click_text", {"text": text})

    async def search(self, keyword):
        keyword = keyword.strip()
        if not keyword or len(keyword) > 100:
            raise SocialError("INVALID_ARGUMENT", "关键词需为 1-100 个字符")
        await self.hub.call("click_text", {"text": "搜笔记"})
        return await self.hub.call("fill", {
            "placeholder": "按笔记关键词找博主", "text": keyword, "pressEnter": True,
        })

    async def search_creator(self, nickname):
        nickname = nickname.strip()
        if not nickname or len(nickname) > 100:
            raise SocialError("INVALID_ARGUMENT", "博主昵称需为 1-100 个字符")
        await self.hub.call("fill", {
            "placeholder": "按博主昵称找博主", "text": nickname, "pressEnter": False,
        })
        return await self.hub.call("click_near_placeholder", {"placeholder": "按博主昵称找博主"})

    async def select_brand(self, brand):
        brand = brand.strip()
        if not brand or len(brand) > 100:
            raise SocialError("INVALID_ARGUMENT", "品牌名称需为 1-100 个字符")
        await self.hub.call("fill", {
            "placeholder": "支持品牌ID/名称搜索", "text": brand, "pressEnter": False,
        })
        await self.hub.call("click_text", {"text": brand})
        return await self.hub.call("click_text", {"text": "确定"})

    async def inspect_input(self, placeholder):
        return await self.hub.call("inspect_placeholder", {"placeholder": placeholder})

    async def screenshot(self):
        return await self.hub.call("screenshot")

    async def close(self):
        return None
