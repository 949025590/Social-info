# 蒲公英信息采集与分析指南

## 数据覆盖

| 数据类型 | 调用方式 | 主要内容 |
|---|---|---|
| 博主完整资料 | `pgy_collect("profile")` | 基础资料、报价、数据概览、笔记指标、相似博主、媒体 |
| 笔记案例与表现 | `pgy_collect("notes")` | 标题、品牌、封面、阅读、点赞、收藏、日期、推广标记及原始指标 |
| 粉丝分析 | `pgy_collect("fans")` | 核心指标、性别、年龄、地域、设备、兴趣、图表清单 |
| 首页工作台概览 | `pgy_navigate("home")` 后 `pgy_collect("dashboard")` | 合作进度、消耗、曝光、CPM、推荐、灵感词、搜索指数 |
| 笔记/直播列表 | `pgy_collect("creators"/"live_list")` | 表格单元格、原始行、图片和链接 |
| 已选博主 | `pgy_navigate("selected")` 后 `pgy_collect("selected_list")` | 已选列表；零人时明确返回空数据 |
| 图表 | `pgy_collect("charts")`、`pgy_chart_hover` | 图表区域及实际悬停提示 |

所有主要采集结果同时保留原始文本分区、URL 和采集时间，避免结构化解析遗漏字段。`--` 或网站未提供的数据返回 `null`，不得编造。

## 连续采集流程

```text
pgy_navigate(note_kol 或 live_kol)
→ pgy_filter（可选）
→ pgy_collect_pages(kind=live_list 或 creators, max_pages=2)
→ pgy_export
```

`pgy_collect_pages` 自动翻页、去重并记录页码，最多 20 页。页面没有下一页时返回结束状态，不重复点击。

## 博主详情与笔记

```text
pgy_open_creator(nickname)
→ pgy_switch_tab(数据概览 / 笔记数据 / 粉丝分析 / 直播主页)
→ pgy_collect(profile / notes / fans)
```

直播广场当前页博主可使用 `pgy_open_live_creator`。如果网站没有提供有效详情入口，工具返回 `OUTCOME_UNKNOWN`，不会点击“发起邀约”。

`pgy_open_note` 优先尝试原笔记。若页面没有直接链接，会创建按完整标题搜索的小红书页面，并返回 `open_mode=search`；Agent 必须说明这是搜索结果。

## 批量与导出

- `pgy_export(kind, output_format="json"/"csv")`：保存到 `%LOCALAPPDATA%\SocialInfo\exports`。
- `pgy_batch_collect(nicknames=[...], resume=true)`：每次 1-20 位，采集详情、笔记和粉丝数据，并逐人写入 `pgy-batch-checkpoint.json`。
- 重复调用会跳过已完成博主，失败项保留在 `errors`。
- `pgy_read(include_html=true, cursor=...)`：HTML 按 `next_cursor` 分块读取。

## 已验证的兼容限制

- 图表是 Canvas 时，可能不暴露悬停数值。`partial=true` 是正常业务状态，不得猜数。
- 部分直播列表没有可用的昵称/头像详情跳转，可能返回 `OUTCOME_UNKNOWN`。
- “我的工作台”和“学内容”顶部入口可能无法通过自动化导航；首页的 `dashboard` 数据仍可采集。
- 笔记卡片可能没有原笔记链接，此时只能明确退回标题搜索。
- 页面需要登录、品牌权限或人工关闭通知时，不绕过限制。

**禁止邀约、充值、下单、添加/移除已选博主（除单独显式确认添加流程）及任何账户操作。**
