import asyncio

from ..core import SocialError, redact_html, sanitize_html, validate_url


class PgyAdapter:
    name = "pgy"
    capabilities = ["open", "read", "click_text", "search", "search_creator", "select_brand", "add_selected", "screenshot"]
    hosts = {"pgy.xiaohongshu.com"}
    allowed_clicks = {
        "找博主", "查看更多", "换一批", "下一页", "上一页", "搜索", "查找", "筛选",
        "笔记博主推荐", "直播博主推荐", "平台优选博主", "行业博主推荐", "新锐博主推荐",
        "图文", "视频", "用户", "综合", "确定", "取消", "搜笔记", "搜昵称",
        "立即选择", "去选择合作品牌", "暂时忽略",
    }

    def __init__(self, hub):
        self.hub = hub
        self.lock = asyncio.Lock()

    async def call(self, command, args=None):
        return await self.hub.call(command, {**(args or {}), "host": "pgy.xiaohongshu.com"})

    async def open(self, url):
        validate_url(url, self.hosts)
        return await self.call("open", {"url": url})

    async def read(self, include_html=False):
        data = await self.call("read", {"includeHtml": include_html})
        if include_html and data.get("html"):
            html = redact_html(sanitize_html(data["html"]))
            data["html"] = html[:30000]
            data["html_truncated"] = len(html) > 30000
        data["platform"] = self.name
        return data

    async def click_text(self, text):
        if text not in self.allowed_clicks:
            raise SocialError("ACTION_NOT_ALLOWED", "只允许点击导航、筛选和分页控件")
        return await self.call("click_text", {"text": text})

    async def search(self, keyword):
        keyword = keyword.strip()
        if not keyword or len(keyword) > 100:
            raise SocialError("INVALID_ARGUMENT", "关键词需为 1-100 个字符")
        await self.call("click_text", {"text": "搜笔记"})
        return await self.call("trusted_search", {
            "placeholder": "按笔记关键词找博主", "text": keyword, "pressEnter": True,
        })

    async def search_creator(self, nickname):
        nickname = nickname.strip()
        if not nickname or len(nickname) > 100:
            raise SocialError("INVALID_ARGUMENT", "博主昵称需为 1-100 个字符")
        page = await self.call("read", {})
        if "暂时忽略" in page.get("text", ""):
            raise SocialError("NOTICE_BLOCKING", "请先手动关闭页面通知弹窗后重试", "pgy_read", True)
        result = await self.call("trusted_search", {
            "placeholder": "按博主昵称", "text": nickname, "pressEnter": True,
        })
        await asyncio.sleep(2)
        page = await self.call("read", {})
        if nickname not in page.get("text", ""):
            raise SocialError("SEARCH_NOT_APPLIED", "搜索尚未生效，请查看页面后重试", "pgy_read", True, result)
        result["verified"] = True
        return result

    async def add_selected(self, nickname, mode, content_type, settlement, confirm=False):
        options = {
            "mode": (mode, {"定制合作", "种收联动"}),
            "contentType": (content_type, {"图文笔记", "视频笔记"}),
            "settlement": (settlement, {"一口价"}),
        }
        for name, (value, allowed) in options.items():
            if value not in allowed:
                raise SocialError("INVALID_ARGUMENT", f"{name} 仅支持：{'、'.join(sorted(allowed))}")
        await self.search_creator(nickname)
        result = await self.call("cooperation", {
            "nickname": nickname.strip(), "mode": mode, "contentType": content_type,
            "settlement": settlement, "confirm": confirm is True,
        })
        await asyncio.sleep(1)
        return result

    async def select_brand(self, brand):
        brand = brand.strip()
        if not brand or len(brand) > 100:
            raise SocialError("INVALID_ARGUMENT", "品牌名称需为 1-100 个字符")
        await self.call("fill", {
            "placeholder": "支持品牌ID/名称搜索", "text": brand, "pressEnter": False,
        })
        await self.call("click_text", {"text": brand})
        return await self.call("click_text", {"text": "确定"})

    async def inspect_cooperation(self):
        data = await self.call("inspect_cooperation")
        if data.get("html"):
            data["html"] = redact_html(sanitize_html(data["html"]))
        return data

    async def inspect_input(self, placeholder):
        return await self.call("inspect_placeholder", {"placeholder": placeholder})

    async def screenshot(self):
        return await self.call("screenshot")

    async def close(self):
        return None
