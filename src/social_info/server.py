import argparse
import asyncio
import base64
import functools
import logging
import os
import sys
import uuid
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP, Image

from .core import SocialError, redact_html, sanitize_html, validate_url
from .extension_hub import ExtensionHub
from .guide import GETTING_STARTED, MCP_INSTRUCTIONS
from .service import SocialService

log_dir = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SocialInfo" / "logs"
log_dir.mkdir(parents=True, exist_ok=True)
logging.basicConfig(filename=log_dir / "mcp.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("social-info")
mcp = FastMCP("social-info", instructions=MCP_INSTRUCTIONS)
extension_hub = ExtensionHub()
service = SocialService(extension_hub)


def safe_tool(func):
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        operation_id = uuid.uuid4().hex[:12]
        try:
            result = await func(*args, **kwargs)
            if isinstance(result, dict):
                result.update(ok=True, operation_id=operation_id)
            return result
        except SocialError as exc:
            result = exc.as_dict()
            result["operation_id"] = operation_id
            return result
        except Exception as exc:
            log.exception("operation=%s", operation_id)
            return {"ok": False, "operation_id": operation_id,
                    "error": {"code": "INTERNAL_ERROR", "message": str(exc),
                              "recovery": "social_view", "retryable": False}}
    return wrapper


@mcp.tool()
@safe_tool
async def social_getting_started() -> dict[str, Any]:
    """首次使用或不确定流程时，读取完整中文调用指南和安全边界。"""
    return {"guide": GETTING_STARTED}


@mcp.tool()
@safe_tool
async def social_platforms() -> dict[str, Any]:
    """列出支持的平台和各自能力。"""
    return {"platforms": service.platforms()}


@mcp.tool()
@safe_tool
async def social_session_status(platform: str = "xiaohongshu") -> dict[str, Any]:
    """检查浏览器与登录状态，不启动浏览器。"""
    async with service.use(platform) as adapter:
        return await adapter.status()


@mcp.tool()
@safe_tool
async def social_login_start(platform: str = "xiaohongshu") -> dict[str, Any]:
    """打开有界面浏览器，由用户扫码、登录或完成安全验证。"""
    async with service.use(platform) as adapter:
        return await adapter.login_start()


@mcp.tool()
@safe_tool
async def social_login_finish(platform: str = "xiaohongshu") -> dict[str, Any]:
    """确认显式登录完成，保存会话并切回无头模式。"""
    async with service.use(platform) as adapter:
        return await adapter.login_finish()


@mcp.tool()
@safe_tool
async def social_search(keyword: str, limit: int = 10, platform: str = "xiaohongshu") -> dict[str, Any]:
    """通过平台搜索框搜索内容，最多返回 30 条。"""
    async with service.use(platform) as adapter:
        return await adapter.search(keyword, limit)


@mcp.tool()
@safe_tool
async def social_open(target: str, platform: str = "xiaohongshu") -> dict[str, Any]:
    """打开搜索结果 item_id 或同平台 HTTPS 内容链接。"""
    async with service.use(platform) as adapter:
        return await adapter.open_content(target)


@mcp.tool()
@safe_tool
async def social_view(mode: str = "structured", html_mode: str = "sanitized",
                      cursor: int = 0, max_chars: int = 20000,
                      platform: str = "xiaohongshu") -> dict[str, Any]:
    """查看 structured/text/html；HTML 使用 next_cursor 分块读取。"""
    async with service.use(platform) as adapter:
        return await adapter.view(mode, html_mode, cursor, max_chars)


@mcp.tool()
@safe_tool
async def social_find(text: str, platform: str = "xiaohongshu") -> dict[str, Any]:
    """在当前页面文字中查找关键词及相邻行，避免读取完整 HTML。"""
    async with service.use(platform) as adapter:
        return await adapter.find(text)


@mcp.tool()
@safe_tool
async def social_interact(action: str, target_id: str | None = None,
                          snapshot_id: str | None = None, delta: int = 650,
                          seconds: float | None = None,
                          platform: str = "xiaohongshu") -> dict[str, Any]:
    """执行只读浏览：click、滚动、上下篇、图片切换、视频控制或 back。"""
    async with service.use(platform) as adapter:
        return await adapter.interact(action, target_id, snapshot_id, delta, seconds)


@mcp.tool()
@safe_tool
async def social_comments(limit: int = 20, cursor: int = 0,
                          platform: str = "xiaohongshu") -> dict[str, Any]:
    """读取当前内容已加载的评论；next_cursor 用于继续读取。"""
    async with service.use(platform) as adapter:
        return await adapter.comments(limit, cursor)


@mcp.tool()
@safe_tool
async def social_media(platform: str = "xiaohongshu") -> dict[str, Any]:
    """列出当前页面图片、视频地址和播放状态。"""
    async with service.use(platform) as adapter:
        return await adapter.media()


@mcp.tool()
@safe_tool
async def social_image(index: int, platform: str = "xiaohongshu") -> Image:
    """按 social_media 返回的图片序号读取图片内容。"""
    async with service.use(platform) as adapter:
        data, image_format = await adapter.image(index)
        return Image(data=data, format=image_format)


@mcp.tool()
@safe_tool
async def social_screenshot(platform: str = "xiaohongshu") -> Image:
    """截取当前页面视口，用于查看图片或视频当前帧。"""
    async with service.use(platform) as adapter:
        return Image(data=await adapter.screenshot(), format="png")


@mcp.tool()
@safe_tool
async def social_extension_reload() -> dict[str, Any]:
    """重载当前扩展文件并自动重新连接，无需手动进入扩展管理页。"""
    return await extension_hub.call("reload")


@mcp.tool()
@safe_tool
async def social_extension_status() -> dict[str, Any]:
    """查看本地 Chrome/Edge 扩展连接状态和令牌文件位置。"""
    return {"connected": extension_hub.connection is not None,
            "token_file": str(extension_hub.token_path), "port": extension_hub.port}


@mcp.tool()
@safe_tool
async def social_extension_open(url: str) -> dict[str, Any]:
    """通过真实浏览器扩展打开小红书链接。"""
    adapter = service.adapters["xiaohongshu"]
    validate_url(url, adapter.hosts)
    return await extension_hub.call("open", {"url": url})


@mcp.tool()
@safe_tool
async def social_extension_read(include_html: bool = False) -> dict[str, Any]:
    """读取真实浏览器当前小红书标签页的正文、媒体和可选清理后 HTML。"""
    data = await extension_hub.call("read", {"includeHtml": include_html})
    if include_html and data.get("html"):
        html = redact_html(sanitize_html(data["html"]))
        data["html"] = html[:30000]
        data["html_truncated"] = len(html) > 30000
    return data


@mcp.tool()
@safe_tool
async def social_extension_click(url: str) -> dict[str, Any]:
    """在真实浏览器当前页面点击与指定小红书链接相同的笔记链接。"""
    adapter = service.adapters["xiaohongshu"]
    validate_url(url, adapter.hosts)
    return await extension_hub.call("click", {"url": url})


@mcp.tool()
@safe_tool
async def social_extension_interact(action: str, delta: int = 650,
                                    seconds: float = 0) -> dict[str, Any]:
    """在真实浏览器中滚动、返回、切换图片或控制视频。"""
    if action in {"scroll_down", "scroll_up"}:
        return await extension_hub.call("scroll", {"delta": abs(delta) if action == "scroll_down" else -abs(delta)})
    if action == "back":
        return await extension_hub.call("back")
    if action in {"video_play", "video_pause", "video_seek"}:
        return await extension_hub.call("video", {"action": action, "seconds": seconds})
    if action in {"image_next", "image_previous"}:
        return await extension_hub.call("image", {"action": action})
    raise SocialError("ACTION_NOT_SUPPORTED", f"扩展模式不支持动作：{action}")


@mcp.tool()
@safe_tool
async def social_extension_comments() -> dict[str, Any]:
    """读取真实浏览器当前笔记已加载的评论。"""
    items = await extension_hub.call("comments")
    return {"items": items, "returned": len(items), "partial": True}


@mcp.tool()
@safe_tool
async def social_extension_screenshot() -> Image:
    """截取真实浏览器当前可见的小红书页面。"""
    try:
        data = await extension_hub.call("screenshot")
        return Image(data=base64.b64decode(data["base64"]), format="png")
    except SocialError as exc:
        if "activeTab" in str(exc):
            raise SocialError("SCREENSHOT_PERMISSION_REQUIRED", "请在当前小红书页面点击一次扩展图标后重试") from exc
        raise


@mcp.tool()
@safe_tool
async def pgy_open(url: str = "https://pgy.xiaohongshu.com/solar/pre-trade/note/kol") -> dict[str, Any]:
    """打开蒲公英页面；已登录时可能跳转到工作台首页。"""
    async with service.use("pgy") as adapter:
        return await adapter.open(url)


@mcp.tool()
@safe_tool
async def pgy_read(include_html: bool = False, cursor: int = 0, max_chars: int = 30000) -> dict[str, Any]:
    """读取当前页文字、媒体和控件；HTML 使用 next_cursor 分块读取。"""
    async with service.use("pgy") as adapter:
        return await adapter.read(include_html, cursor, max_chars)


@mcp.tool()
@safe_tool
async def pgy_collect(kind: str) -> dict[str, Any]:
    """采集 profile/notes/fans/dashboard/creators/live_list/selected_list/charts 结构化数据。"""
    async with service.use("pgy") as adapter:
        return await adapter.collect(kind)


@mcp.tool()
@safe_tool
async def pgy_open_creator(nickname: str) -> dict[str, Any]:
    """搜索并打开唯一博主详情，不点击邀约、合作或下单。"""
    async with service.use("pgy") as adapter:
        return await adapter.open_creator(nickname)


@mcp.tool()
@safe_tool
async def pgy_open_live_creator(nickname: str) -> dict[str, Any]:
    """打开直播广场当前页中的指定博主详情，不发起邀约。"""
    async with service.use("pgy") as adapter:
        return await adapter.open_live_creator(nickname)


@mcp.tool()
@safe_tool
async def pgy_collect_pages(kind: str, max_pages: int = 2) -> dict[str, Any]:
    """连续采集 creators/live_list 的 1-20 页并去重，记录页码。"""
    async with service.use("pgy") as adapter:
        return await adapter.collect_pages(kind, max_pages)


@mcp.tool()
@safe_tool
async def pgy_switch_tab(tab: str) -> dict[str, Any]:
    """切换数据概览、笔记数据、粉丝分析等只读页签。"""
    async with service.use("pgy") as adapter:
        return await adapter.switch_tab(tab)


@mcp.tool()
@safe_tool
async def pgy_scroll(delta: int = 1000) -> dict[str, Any]:
    """滚动蒲公英当前页面以加载更多数据。"""
    async with service.use("pgy") as adapter:
        return await adapter.scroll(delta)


@mcp.tool()
@safe_tool
async def pgy_page(direction: str = "next") -> dict[str, Any]:
    """只读翻页，direction 为 next/previous。"""
    async with service.use("pgy") as adapter:
        return await adapter.page(direction)


@mcp.tool()
@safe_tool
async def pgy_open_note(index: int) -> dict[str, Any]:
    """按 pgy_collect(notes) 的序号打开笔记，不执行互动。"""
    async with service.use("pgy") as adapter:
        return await adapter.open_note(index)


@mcp.tool()
@safe_tool
async def pgy_navigate(target: str) -> dict[str, Any]:
    """导航 home/note_kol/live_kol/workbench/learning/selected。"""
    async with service.use("pgy") as adapter:
        return await adapter.navigate(target)


@mcp.tool()
@safe_tool
async def pgy_filter(group: str, option: str) -> dict[str, Any]:
    """选择只读筛选项，禁止合作、邀约、下单、充值和账户操作。"""
    async with service.use("pgy") as adapter:
        return await adapter.filter(group, option)


@mcp.tool()
@safe_tool
async def pgy_chart_hover(index: int, steps: int = 8) -> dict[str, Any]:
    """只读采样图表悬停提示；无数据时明确返回 partial。"""
    async with service.use("pgy") as adapter:
        return await adapter.chart_hover(index, steps)


@mcp.tool()
@safe_tool
async def pgy_export(kind: str, output_format: str = "json") -> dict[str, Any]:
    """将当前页结构化数据导出为本机 JSON/CSV 文件。"""
    async with service.use("pgy") as adapter:
        return await adapter.export(kind, output_format)


@mcp.tool()
@safe_tool
async def pgy_batch_collect(nicknames: list[str], resume: bool = True) -> dict[str, Any]:
    """批量采集 1-20 位博主详情、笔记和粉丝数据，逐人保存断点。"""
    async with service.use("pgy") as adapter:
        return await adapter.batch_profiles(nicknames, resume)


@mcp.tool()
@safe_tool
async def pgy_click_text(text: str) -> dict[str, Any]:
    """点击蒲公英导航、筛选或分页文本，不执行合作或账户操作。"""
    async with service.use("pgy") as adapter:
        return await adapter.click_text(text)


@mcp.tool()
@safe_tool
async def pgy_search(keyword: str) -> dict[str, Any]:
    """在蒲公英笔记关键词输入框中搜索。"""
    async with service.use("pgy") as adapter:
        return await adapter.search(keyword)


@mcp.tool()
@safe_tool
async def pgy_search_creator(nickname: str) -> dict[str, Any]:
    """在蒲公英按博主昵称搜索。"""
    async with service.use("pgy") as adapter:
        return await adapter.search_creator(nickname)


@mcp.tool()
@safe_tool
async def pgy_add_selected(nickname: str, mode: str = "定制合作", content_type: str = "图文笔记",
                           settlement: str = "一口价", confirm: bool = False) -> dict[str, Any]:
    """预览合作选项；仅 confirm=true 时添加至已选博主，绝不下单。"""
    async with service.use("pgy") as adapter:
        return await adapter.add_selected(nickname, mode, content_type, settlement, confirm)


@mcp.tool()
@safe_tool
async def pgy_select_brand(brand: str) -> dict[str, Any]:
    """在用户明确指定品牌后，填写品牌名并点击匹配项和确定。"""
    async with service.use("pgy") as adapter:
        return await adapter.select_brand(brand)


@mcp.tool()
@safe_tool
async def pgy_inspect_cooperation() -> dict[str, Any]:
    """只读查看当前合作弹窗文字与清理后 HTML，不点击任何按钮。"""
    async with service.use("pgy") as adapter:
        return await adapter.inspect_cooperation()


@mcp.tool()
@safe_tool
async def pgy_inspect_input(placeholder: str = "按博主昵称") -> dict[str, Any]:
    """读取指定输入框附近 HTML，用于兼容页面结构变化。"""
    async with service.use("pgy") as adapter:
        return await adapter.inspect_input(placeholder)


@mcp.tool()
@safe_tool
async def pgy_screenshot() -> Image:
    """截取真实浏览器中的蒲公英页面。"""
    async with service.use("pgy") as adapter:
        data = await adapter.screenshot()
        return Image(data=base64.b64decode(data["base64"]), format="png")


@mcp.tool()
@safe_tool
async def social_server_stop() -> dict[str, Any]:
    """关闭受管浏览器并停止本地 MCP 服务，供托盘程序使用。"""
    await service.close()
    asyncio.get_running_loop().call_later(0.5, os._exit, 0)
    return {"state": "stopped"}


@mcp.tool()
@safe_tool
async def social_close(platform: str = "xiaohongshu") -> dict[str, Any]:
    """关闭该平台浏览器；保留磁盘上的登录状态。"""
    async with service.use(platform) as adapter:
        await adapter._close_context()
        return {"state": "stopped"}


def main():
    parser = argparse.ArgumentParser(description="Social Info MCP")
    parser.add_argument("command", nargs="?", default="serve", choices=["serve"])
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        extension_hub.start()
    except Exception:
        log.exception("extension hub failed to start")
    asyncio.run(extension_hub.ensure_fresh())
    try:
        if args.transport == "http":
            mcp.settings.host = "127.0.0.1"
            mcp.settings.port = args.port
            mcp.run(transport="streamable-http")
        else:
            mcp.run()
    finally:
        asyncio.run(service.close())
        extension_hub.stop()


if __name__ == "__main__":
    main()
