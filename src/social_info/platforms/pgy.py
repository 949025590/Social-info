import asyncio
import csv
import json
from datetime import datetime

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

    async def read(self, include_html=False, cursor=0, max_chars=30000):
        if cursor < 0 or not 1000 <= max_chars <= 100000:
            raise SocialError("INVALID_ARGUMENT", "cursor 需大于等于 0，max_chars 需为 1000-100000")
        data = await self.call("read", {"includeHtml": include_html})
        if include_html and data.get("html"):
            html = redact_html(sanitize_html(data["html"]))
            data["html"] = html[cursor:cursor + max_chars]
            data["html_length"] = len(html)
            data["html_truncated"] = cursor + max_chars < len(html)
            data["next_cursor"] = cursor + max_chars if cursor + max_chars < len(html) else None
        data["platform"] = self.name
        return data

    async def collect(self, kind):
        commands = {
            "profile": "pgy_profile", "notes": "pgy_notes", "fans": "pgy_fans",
            "dashboard": "pgy_dashboard", "creators": "pgy_creators",
            "live_list": "pgy_live_list", "selected_list": "pgy_selected_list", "charts": "pgy_charts",
            "pagination": "pgy_pagination", "navigation": "pgy_navigation",
        }
        if kind not in commands:
            raise SocialError("INVALID_ARGUMENT", f"不支持的数据类型：{kind}")
        return await self.call(commands[kind])

    async def open_creator(self, nickname):
        await self.open("https://pgy.xiaohongshu.com/solar/pre-trade/note/kol")
        await asyncio.sleep(2)
        await self.search_creator(nickname)
        result = await self.call("pgy_open_creator", {"nickname": nickname.strip()})
        await asyncio.sleep(2)
        page = await self.call("read", {})
        if "blogger-detail" not in page.get("url", ""):
            raise SocialError("OUTCOME_UNKNOWN", "详情页打开结果不确定，请查看页面", "pgy_read", True)
        result["url"] = page["url"]
        return result

    async def open_live_creator(self, nickname):
        await self.open("https://pgy.xiaohongshu.com/solar/pre-trade/live/kol")
        await asyncio.sleep(3)
        before = await self.call("read", {})
        result = await self.call("pgy_open_creator", {"nickname": nickname.strip(), "preferImage": True})
        await asyncio.sleep(2)
        page = await self.call("read", {})
        if page.get("url") == before.get("url"):
            raise SocialError("OUTCOME_UNKNOWN", "直播详情打开结果不确定，请查看页面", "pgy_read", True)
        result["url"] = page["url"]
        return result

    async def collect_pages(self, kind, max_pages=2):
        if kind not in {"creators", "live_list"} or not 1 <= max_pages <= 20:
            raise SocialError("INVALID_ARGUMENT", "连续采集支持 creators/live_list，页数需为 1-20")
        items, seen, pages = [], set(), 0
        for page_index in range(max_pages):
            data = await self.collect(kind)
            for table in data.get("tables", []):
                for row in table["rows"]:
                    if not row.get("header") and row["text"] not in seen:
                        seen.add(row["text"])
                        items.append({**row, "page": page_index + 1})
            pages = page_index + 1
            if page_index + 1 >= max_pages:
                break
            result = await self.page("next")
            if result.get("end"):
                break
        return {"kind": kind, "items": items, "returned": len(items), "pages": pages}

    async def switch_tab(self, tab):
        allowed = {"数据概览", "笔记数据", "粉丝分析", "笔记主页", "直播主页",
                   "日常笔记", "合作笔记", "按规模", "按成本", "按省份", "按城市"}
        if tab not in allowed:
            raise SocialError("ACTION_NOT_ALLOWED", "只允许切换只读数据页签")
        result = await self.call("click_text", {"text": tab})
        await asyncio.sleep(1)
        return result

    async def scroll(self, delta=1000):
        if not 100 <= abs(delta) <= 10000:
            raise SocialError("INVALID_ARGUMENT", "滚动距离需为 100-10000")
        result = await self.call("scroll", {"delta": delta})
        await asyncio.sleep(1)
        return result

    async def page(self, direction):
        if direction not in {"next", "previous"}:
            raise SocialError("INVALID_ARGUMENT", "direction 仅支持 next/previous")
        result = await self.call("pgy_page", {"direction": direction})
        await asyncio.sleep(2)
        return result

    async def open_note(self, index):
        if not 0 <= index < 100:
            raise SocialError("INVALID_ARGUMENT", "笔记序号需为 0-99")
        result = await self.call("pgy_open_note", {"index": index})
        await asyncio.sleep(2)
        page = await self.hub.call("read", {})
        if "pgy.xiaohongshu.com" in page.get("url", ""):
            raise SocialError("OUTCOME_UNKNOWN", "笔记未成功打开，请查看当前页面", "pgy_read", True)
        result["url"] = page["url"]
        return result

    async def navigate(self, target):
        urls = {
            "home": "https://pgy.xiaohongshu.com/",
            "note_kol": "https://pgy.xiaohongshu.com/solar/pre-trade/note/kol",
            "live_kol": "https://pgy.xiaohongshu.com/solar/pre-trade/live/kol",
        }
        if target in urls:
            return await self.open(urls[target])
        if target in {"workbench", "learning"}:
            text = "我的工作台" if target == "workbench" else "学内容"
            before = await self.call("read", {})
            result = await self.call("pgy_nav", {"text": text})
            await asyncio.sleep(2)
            after = await self.hub.call("read", {})
            if result.get("created"):
                return result
            if before.get("url") == after.get("url"):
                raise SocialError("OUTCOME_UNKNOWN", "导航结果不确定，请查看当前页面", "pgy_read", True)
            result["url"] = after["url"]
            return result
        if target == "selected":
            result = await self.call("pgy_open_selected")
            await asyncio.sleep(2)
            return result
        raise SocialError("ACTION_NOT_ALLOWED", "不支持的导航目标")

    async def filter(self, group, option):
        if not group.strip() or not option.strip() or len(group) > 50 or len(option) > 100:
            raise SocialError("INVALID_ARGUMENT", "筛选分组或选项无效")
        forbidden = {"操作", "立即下单", "发起合作", "发起邀约", "添加合作", "添加至已选博主",
                     "去充值", "邀约", "加入清单", "已读", "退出登录"}
        if group in forbidden or option in forbidden:
            raise SocialError("ACTION_NOT_ALLOWED", "该控件不属于只读筛选")
        result = await self.call("pgy_filter", {"group": group, "option": option})
        await asyncio.sleep(1.5)
        return result

    async def chart_hover(self, index, steps=8):
        if not 0 <= index < 100 or not 2 <= steps <= 30:
            raise SocialError("INVALID_ARGUMENT", "图表序号需为 0-99，采样点需为 2-30")
        return await self.call("pgy_chart_hover", {"index": index, "steps": steps})

    async def export(self, kind, output_format="json"):
        if output_format not in {"json", "csv"}:
            raise SocialError("INVALID_ARGUMENT", "导出格式仅支持 json/csv")
        data = await self.collect(kind)
        directory = self.hub.base / "exports"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"pgy-{kind}-{datetime.now():%Y%m%d-%H%M%S}.{output_format}"
        if output_format == "json":
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            items = data.get("items") or data.get("note_cases")
            if items is None and data.get("tables"):
                items = [row for table in data["tables"] for row in table["rows"]]
            if not isinstance(items, list) or not items:
                items = [data]
            rows = []
            for item in items:
                if not isinstance(item, dict):
                    item = {"value": item}
                rows.append({key: json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value
                             for key, value in item.items()})
            fields = list(dict.fromkeys(key for row in rows for key in row))
            with path.open("w", encoding="utf-8-sig", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(rows)
        return {"path": str(path), "format": output_format, "kind": kind}

    async def batch_profiles(self, nicknames, resume=True):
        if not isinstance(nicknames, list) or not 1 <= len(nicknames) <= 20:
            raise SocialError("INVALID_ARGUMENT", "每次批量采集需为 1-20 位博主")
        directory = self.hub.base / "exports"
        directory.mkdir(parents=True, exist_ok=True)
        checkpoint = directory / "pgy-batch-checkpoint.json"
        state = {"items": [], "errors": {}}
        if resume and checkpoint.exists():
            try:
                state = json.loads(checkpoint.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                pass
        done = {item.get("profile", {}).get("basic", {}).get("nickname") for item in state["items"]}
        for nickname in dict.fromkeys(name.strip() for name in nicknames if name.strip()):
            if nickname in done:
                continue
            try:
                await self.open_creator(nickname)
                state["items"].append({
                    "profile": await self.collect("profile"),
                    "notes": await self.collect("notes"),
                    "fans": await self.collect("fans"),
                })
                state["errors"].pop(nickname, None)
            except Exception as exc:
                state["errors"][nickname] = str(exc) or exc.__class__.__name__
            checkpoint.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
            await asyncio.sleep(1)
        return {"items": state["items"], "errors": state["errors"],
                "checkpoint": str(checkpoint), "returned": len(state["items"])}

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
        result = None
        for attempt in range(2):
            if attempt == 0:
                result = await self.call("trusted_search", {
                    "placeholder": "按博主昵称", "text": nickname, "pressEnter": True,
                })
            else:
                result = await self.call("pgy_submit_search", {"placeholder": "按博主昵称"})
            await asyncio.sleep(2)
            page = await self.call("read", {})
            if nickname in page.get("text", ""):
                result["verified"] = True
                return result
        raise SocialError("SEARCH_NOT_APPLIED", "搜索尚未生效，请查看页面后重试", "pgy_read", True, result)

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
