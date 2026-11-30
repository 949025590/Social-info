import asyncio
from pathlib import Path

import pytest

from social_info.core import SocialError
from social_info.platforms.pgy import PgyAdapter


class Hub:
    def __init__(self):
        self.calls = []

    async def call(self, command, args=None):
        self.calls.append((command, args))
        return {"html": "<style>x</style><main>数据</main>", "text": "无脑朱莉fay"} if command == "read" else {"ok": True}


def test_pgy_open_and_search():
    hub = Hub()
    adapter = PgyAdapter(hub)

    async def check():
        await adapter.open("https://pgy.xiaohongshu.com/solar/pre-trade/note/kol")
        await adapter.search("小猫")
        await adapter.search_creator("无脑朱莉fay")
        result = await adapter.read(include_html=True)
        assert result["html"] == "<main>数据</main>"
        assert hub.calls[0][0] == "open"
        assert hub.calls[0][1]["host"] == "pgy.xiaohongshu.com"
        assert hub.calls[1][1]["text"] == "搜笔记"
        assert hub.calls[2][1]["text"] == "小猫"
        assert hub.calls[2][1]["pressEnter"] is True
        creator_call = next(call for call in hub.calls if call[0] == "trusted_search"
                            and call[1]["placeholder"] == "按博主昵称")
        assert creator_call[1]["text"] == "无脑朱莉fay"
        assert creator_call[1]["pressEnter"] is True

    asyncio.run(check())


def test_pgy_add_selected_requires_explicit_confirm():
    hub = Hub()
    adapter = PgyAdapter(hub)
    asyncio.run(adapter.add_selected("无脑朱莉fay", "定制合作", "图文笔记", "一口价"))
    call = next(call for call in hub.calls if call[0] == "cooperation")
    assert call[1]["confirm"] is False
    assert call[1]["contentType"] == "图文笔记"

    asyncio.run(adapter.add_selected("无脑朱莉fay", "种收联动", "视频笔记", "一口价", confirm=True))
    assert hub.calls[-1][1]["confirm"] is True
    with pytest.raises(SocialError):
        asyncio.run(adapter.add_selected("无脑朱莉fay", "立即下单", "图文笔记", "一口价", confirm=True))


def test_order_button_is_never_clicked():
    source = Path("extension/background.js").read_text(encoding="utf-8")
    assert 'text(el) === "添加至已选博主"' in source
    assert 'text(el) === "立即下单"' in source
    assert "danger[0].click" not in source
    assert "order_clicked: false" in source


def test_pgy_collect_and_export(tmp_path):
    hub = Hub()
    hub.base = tmp_path
    adapter = PgyAdapter(hub)
    assert asyncio.run(adapter.collect("fans"))["ok"] is True
    result = asyncio.run(adapter.export("fans", "json"))
    assert (tmp_path / "exports" / Path(result["path"]).name).exists()
    result = asyncio.run(adapter.export("notes", "csv"))
    assert (tmp_path / "exports" / Path(result["path"]).name).exists()
    with pytest.raises(SocialError):
        asyncio.run(adapter.collect("unknown"))


def test_pgy_select_brand():
    hub = Hub()
    asyncio.run(PgyAdapter(hub).select_brand("SANA莎娜"))
    assert hub.calls[0][1]["text"] == "SANA莎娜"
    assert hub.calls[1][1]["text"] == "SANA莎娜"
    assert hub.calls[2][1]["text"] == "确定"


def test_pgy_close():
    assert asyncio.run(PgyAdapter(Hub()).close()) is None


def test_pgy_rejects_external_url_and_unsafe_click():
    adapter = PgyAdapter(Hub())
    with pytest.raises(SocialError):
        asyncio.run(adapter.open("https://example.com"))
    with pytest.raises(SocialError):
        asyncio.run(adapter.click_text("发起合作"))
    with pytest.raises(SocialError):
        asyncio.run(adapter.click_text("立即下单"))
