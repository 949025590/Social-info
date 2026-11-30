MCP_INSTRUCTIONS = (
    "首次使用或不确定调用顺序时，先调用 social_getting_started 读取完整中文指南。"
    "默认只读。信息分析优先使用 pgy_collect 获取结构化数据及原始分区，避免遗漏字段。"
    "蒲公英先检查扩展，再按用户指定品牌选择品牌、搜索博主并读取实际结果。"
    "pgy_add_selected 默认 confirm=false，只预览并取消；只有用户明确确认添加后才允许 confirm=true。"
    "任何情况下都禁止点击或间接触发“立即下单”。结果不确定、元素不唯一或页面结构变化时停止，不重复点击。"
)

GETTING_STARTED = """# Social Info Agent 调用指南

## 首次连接

1. 调用 `social_platforms` 和 `social_extension_status` 检查平台及扩展连接。
2. MCP 地址为 `http://127.0.0.1:8765/mcp`，本地服务由 Social Info 托盘程序提供，不要重复启动相同端口的服务。
3. 蒲公英必须使用真实 Edge/Chrome 扩展。扩展目录通常为 `%LOCALAPPDATA%\\Programs\\SocialInfo\\extension`，令牌文件为 `%LOCALAPPDATA%\\SocialInfo\\extension-token.txt`。令牌只能用于本机连接，不得上传到外部服务。
4. 扩展版本不一致时通常会自动重载，也可调用 `social_extension_reload`。不要在未检查状态时连续重启或重载。

## 小红书浏览

使用 `social_search` 搜索，`social_open` 打开，`social_view` 读取正文、文字或 HTML，`social_comments` 读取评论，`social_media` / `social_image` 查看媒体，`social_interact` 滚动、返回、切换图片或控制视频。遇到扫码、验证码或访问限制时交给用户处理，不得绕过。

## 蒲公英搜索

1. 确认用户已在同一浏览器登录蒲公英。
2. 只有用户指定品牌后才调用 `pgy_select_brand`。
3. 使用 `pgy_search_creator` 按昵称搜索，再用 `pgy_read` 读取真实结果；不得编造粉丝量、报价或近期数据。
4. 小红书与蒲公英标签页可同时存在，蒲公英命令必须使用 `pgy_` 工具，不要混用小红书工具操作蒲公英页面。

## 完整信息采集与分析

- `pgy_collect` 支持 `profile`、`notes`、`fans`、`dashboard`、`creators`、`live_list`、`selected_list`、`charts`、`pagination` 和 `navigation`，同时返回结构化字段与原始分区，缺失值不得编造。
- 使用 `pgy_open_creator` 打开笔记博主详情，`pgy_open_live_creator` 打开直播广场当前页的博主，`pgy_switch_tab` 切换只读页签，`pgy_filter` 选择筛选项。
- `pgy_scroll`、`pgy_page` 和 `pgy_collect_pages` 用于加载与连续采集，后者对 `creators/live_list` 去重并记录页码。
- `pgy_chart_hover` 只返回悬停后新增的提示；`partial=true` 表示网站未暴露数值，不得根据图片猜数。
- `pgy_export` 将当前数据保存为本机 JSON/CSV，`pgy_batch_collect` 每次采集 1-20 位博主并逐人保存断点，`resume=true` 可恢复。
- `pgy_read(include_html=true)` 使用 `next_cursor` 分块读取完整清理后 HTML。
- `pgy_open_note` 若无法直接打开原笔记，会返回 `open_mode=search` 并按完整标题搜索；不得把它说成已打开原笔记。
- 首页使用 `pgy_navigate(target=home)` 后采集 `dashboard`。工作台顶部入口或直播详情若返回 `OUTCOME_UNKNOWN`，应报告网站兼容限制，不能宣称已打开。

## 合作选项与添加至已选博主

`pgy_add_selected` 支持合作模式“定制合作/种收联动”、合作类型“图文笔记/视频笔记”和结算类型“一口价”。

默认必须干跑：`confirm=false`。干跑只搜索目标、打开合作弹窗、选择选项、读取价格并点击“取消”，不写入业务数据。

只有用户明确说出“确认添加”并指定博主及合作选项后，才允许 `confirm=true`。真实添加只能点击“添加至已选博主”，随后调用 `pgy_read` 核对已选数量和页面状态。

**任何情况下都禁止点击“立即下单”。** 不得通过专用工具、通用点击、JavaScript、鼠标坐标或其他间接方式触发下单。

`pgy_inspect_cooperation` 只能只读查看合作弹窗，不能用于绕过安全限制。

## 异常处理

- `EXTENSION_NOT_CONNECTED`：检查托盘服务、扩展和本机令牌，不要连续重启。
- `NOTICE_BLOCKING`：请用户手动点击通知右上角 `×`，不要穿透遮罩或自动点击“已读”。
- `SEARCH_NOT_APPLIED`：先调用 `pgy_read` 检查页面，再决定是否重试。
- 结果不确定、元素不唯一或页面结构变化：立即停止，不重复点击，不尝试其他按钮。
- 部分读取失败：保留已读数据并明确说明不完整，不伪造结果。

完整文档位于安装目录 `docs\\USER_GUIDE.md`、`docs\\PGY_GUIDE.md` 和 `docs\\AGENT_GUIDE.md`。
"""
