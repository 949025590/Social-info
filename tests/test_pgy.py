import asyncio
import pytest

from social_info.core import SocialError
from social_info.platforms.pgy import PgyAdapter


class Hub:
    def __init__(self):
        self.calls = []

    async def call(self, command, args=None):
        self.calls.append((command, args))
        return {"html": "<style>x</style><main>数据</main>"} if command == "read" else {"ok": True}


def test_pgy_open_and_search():
    hub = Hub()
    adapter = PgyAdapter(hub)

    async def check():
        await adapter.open("https://pgy.xiaohongshu.com/solar/pre-trade/note/kol")
        await adapter.search("小猫")
        result = await adapter.read(include_html=True)
        assert result["html"] == "<main>数据</main>"
        assert hub.calls[0][0] == "open"
        assert hub.calls[1][1]["text"] == "小猫"
        assert hub.calls[1][1]["pressEnter"] is True

    asyncio.run(check())


def test_pgy_close():
    assert asyncio.run(PgyAdapter(Hub()).close()) is None


def test_pgy_rejects_external_url_and_unsafe_click():
    adapter = PgyAdapter(Hub())
    with pytest.raises(SocialError):
        asyncio.run(adapter.open("https://example.com"))
    with pytest.raises(SocialError):
        asyncio.run(adapter.click_text("发起合作")
        )
