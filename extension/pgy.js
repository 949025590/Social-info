function pgyText(el) {
  return (el?.innerText || el?.textContent || "").trim();
}

function pgyLines(text) {
  return text.split(/\r?\n/).map(line => line.trim()).filter(Boolean);
}

function pgySection(text, start, end) {
  const from = text.indexOf(start);
  if (from < 0) return "";
  const to = end ? text.indexOf(end, from + start.length) : -1;
  return text.slice(from, to < 0 ? text.length : to).trim();
}

function pgyMetric(lines, label) {
  const index = lines.indexOf(label);
  return index >= 0 && index + 1 < lines.length ? lines[index + 1] : null;
}

function pgyMedia() {
  return {
    images: [...document.images].map((img, index) => ({
      index, src: img.currentSrc || img.src, width: img.naturalWidth, height: img.naturalHeight, alt: img.alt
    })).slice(0, 300),
    videos: [...document.querySelectorAll("video")].map((video, index) => ({
      index, src: video.currentSrc || video.src || null, poster: video.poster || null,
      duration: video.duration || null, current_time: video.currentTime, paused: video.paused
    })),
    links: [...document.querySelectorAll("a[href]")].map((a, index) => ({
      index, url: a.href, text: pgyText(a).slice(0, 300)
    })).slice(0, 300)
  };
}

function pgyTables() {
  return [...document.querySelectorAll("table")].map((table, tableIndex) => {
    const rows = [...table.querySelectorAll("tr")].map((row, rowIndex) => ({
      rowIndex, header: !!row.querySelector("th"),
      cells: [...row.children].map(cell => pgyText(cell)),
      text: pgyText(row),
      links: [...row.querySelectorAll("a[href]")].map(a => a.href)
    })).filter(row => row.text);
    return {tableIndex, rows};
  }).filter(table => table.rows.length);
}

function pgyNoteElements() {
  const candidates = [...document.querySelectorAll("div")].filter(el => {
    const text = pgyText(el);
    return el.querySelector("img") && text.includes("阅读") && text.includes("点赞") &&
      text.includes("收藏") && text.includes("发布时间");
  });
  return candidates.filter(el => !candidates.some(other => other !== el && el.contains(other)));
}

function pgyNoteCards() {
  return pgyNoteElements().map((el, index) => {
      const lines = pgyLines(pgyText(el));
      const read = lines.indexOf("阅读");
      const value = label => {
        const i = lines.indexOf(label);
        return i >= 0 ? lines[i + 1] || null : null;
      };
      return {
        index,
        title: read > 0 ? lines[read - 1] : null,
        brand: read > 1 ? lines[read - 2] : null,
        reads: value("阅读"), likes: value("点赞"), collects: value("收藏"),
        published_at: value("发布时间"), promoted: lines.includes("含推广流量"),
        image: el.querySelector("img")?.currentSrc || el.querySelector("img")?.src || null,
        links: [...el.querySelectorAll("a[href]")].map(a => a.href), raw: pgyText(el)
      };
    });
}

function pgyProfile() {
  const text = document.body?.innerText || "";
  const lines = pgyLines(text);
  const anchor = lines.indexOf("直播主页");
  const id = lines.indexOf("小红书号：");
  const basicEnd = text.indexOf("数据概览");
  const basic = text.slice(0, basicEnd > 0 ? basicEnd : undefined);
  const quotes = {};
  for (const match of basic.matchAll(/(图文|视频)笔记一口价\s*¥\s*([\d,]+)/g)) {
    quotes[match[1]] = match[2];
  }
  const overviewText = pgySection(text, "数据概览\n发布笔记", "\n笔记数据\n笔记案例");
  const performance = pgySection(text, "数据表现\n日常笔记", "\n粉丝分析\n核心指标");
  const performanceLines = pgyLines(performance);
  const metrics = {};
  for (const label of ["曝光中位数", "阅读中位数", "互动中位数", "中位点赞量", "中位收藏量",
    "中位评论量", "中位分享量", "中位关注量", "互动率", "图文3秒阅读率", "千赞笔记比例", "百赞笔记比例"]) {
    metrics[label] = pgyMetric(performanceLines, label);
  }
  const overviewLines = pgyLines(overviewText);
  return {
    kind: "profile", url: location.href, captured_at: new Date().toISOString(),
    basic: {
      nickname: anchor >= 0 ? lines[anchor + 1] || null : null,
      red_id: id >= 0 ? lines[id + 1] || null : null,
      followers: pgyMetric(lines, "粉丝数"), likes_and_collects: pgyMetric(lines, "获赞与收藏"),
      quotes, raw: basic
    },
    overview: {
      published_notes: pgyMetric(overviewLines, "发布笔记") || overviewText.match(/发布笔记\s*(\d+)\s*篇/)?.[1] || null,
      active_days_7d: pgyMetric(overviewLines, "近7天活跃天数"),
      reply_rate_48h: pgyMetric(overviewLines, "邀约48小时回复率"),
      follower_change: pgyMetric(overviewLines, "粉丝量变化幅度"), raw: overviewText
    },
    note_performance: {metrics, raw: performance},
    similar: pgySection(text, "相似的博主推荐", "\n数据概览"),
    note_cases: pgyNoteCards(), ...pgyMedia()
  };
}

function pgyNotes() {
  const text = document.body?.innerText || "";
  return {
    kind: "notes", url: location.href, captured_at: new Date().toISOString(),
    items: pgyNoteCards(),
    cases: pgySection(text, "笔记数据\n笔记案例", "\n数据表现\n日常笔记"),
    performance: pgySection(text, "数据表现\n日常笔记", "\n粉丝分析\n核心指标"),
    ...pgyMedia()
  };
}

function pgyFans() {
  const text = pgySection(document.body?.innerText || "", "粉丝分析\n核心指标", "\n支持按规模");
  const lines = pgyLines(text);
  const metrics = {};
  for (const label of ["粉丝增量", "粉丝量变化幅度", "活跃粉丝占比", "阅读粉丝占比", "互动粉丝占比", "下单粉丝占比"]) {
    metrics[label] = pgyMetric(lines, label);
  }
  return {
    kind: "fans", url: location.href, captured_at: new Date().toISOString(), metrics,
    gender: text.match(/性别分布\s*([^\n]+)/)?.[1] || null,
    age: text.match(/年龄分布\s*([^\n]+)/)?.[1] || null,
    regions: text.match(/地域分布\s*([^\n]+)/)?.[1] || null,
    devices: text.match(/用户设备分布\s*([^\n]+)/)?.[1] || null,
    interests: text.match(/用户最感兴趣的内容类型为([^\n]+)/)?.[1] || null,
    raw: text, charts: pgyCharts(), ...pgyMedia()
  };
}

function pgyCharts() {
  return [...document.querySelectorAll("svg,canvas")].filter(el => {
    const rect = el.getBoundingClientRect();
    return rect.width >= 150 && rect.height >= 80;
  }).map((el, index) => ({
    index, tag: el.tagName.toLowerCase(), width: el.getBoundingClientRect().width,
    height: el.getBoundingClientRect().height, text: pgyText(el),
    context: pgyText(el.parentElement).slice(0, 1000),
    paths: el.querySelectorAll?.("path").length || null
  }));
}

function pgyDashboard() {
  const text = document.body?.innerText || "";
  const lines = pgyLines(text);
  const metrics = {};
  for (const label of ["总消耗", "合作笔记数量", "笔记篇均曝光量", "合作笔记cpm", "关联内容量", "搜索指数"]) {
    metrics[label] = pgyMetric(lines, label);
  }
  return {
    kind: "dashboard", url: location.href, captured_at: new Date().toISOString(), metrics,
    cooperation: pgySection(text, "工作台", "\n推荐博主"),
    recommendations: pgySection(text, "推荐博主", "\n内容灵感"),
    inspiration: pgySection(text, "内容灵感", "\n上海红书"),
    raw: text, ...pgyMedia()
  };
}

async function pgyOpenCreator(nickname, preferImage) {
  const rows = [...document.querySelectorAll("tr,[role=row]")]
    .filter(el => el.getBoundingClientRect().width > 0 && pgyText(el).includes(nickname));
  if (rows.length !== 1) throw new Error("目标博主行不存在或不唯一");
  const link = rows[0].querySelector("a[href*='blogger-detail']");
  const names = [...rows[0].querySelectorAll("span,div,a")]
    .filter(el => el.children.length === 0 && pgyText(el) === nickname);
  if (!link && names.length !== 1) throw new Error("无法唯一确认博主详情入口");
  let target = link || (preferImage ? rows[0].querySelector("img") : names[0]);
  while (target !== rows[0] && target.tagName !== "A" && target.getAttribute("role") !== "link" &&
      getComputedStyle(target).cursor !== "pointer") target = target.parentElement;
  target.scrollIntoView({block: "center", behavior: "instant"});
  target.click();
  return {opened: true, nickname, target: `${target.tagName}.${target.className}`};
}

function pgyOpenNote(index) {
  const cards = pgyNoteElements();
  const card = cards[index];
  if (!card) throw new Error("笔记序号不存在，请重新读取笔记列表");
  let target = card.querySelector("a[href]") || card;
  let depth = 0;
  while (target.parentElement && target !== document.body && depth < 5 && target.tagName !== "A" &&
      target.getAttribute("role") !== "link" && getComputedStyle(target).cursor !== "pointer") {
    target = target.parentElement;
    depth++;
  }
  if (target === document.body) target = card;
  target.scrollIntoView({block: "center", behavior: "instant"});
  target.click();
  return {opened: true, index, title: pgyLines(pgyText(card))[1] || null,
    target: `${target.tagName}.${target.className}`};
}

function pgyPage(direction) {
  const next = direction === "next";
  const label = next ? "下一页" : "上一页";
  const pages = [...document.querySelectorAll(".d-pagination .d-pagination-page")]
    .filter(el => el.getBoundingClientRect().width > 0);
  const button = next ? pages[pages.length - 1] : pages[0];
  if (!button) throw new Error(`当前页面没有找到${label}控件`);
  if (button.disabled || button.getAttribute("aria-disabled") === "true" ||
      String(button.className).includes("disabled")) return {end: true, direction};
  button.click();
  return {end: false, direction};
}

async function pgyChartHover(index, steps) {
  const charts = [...document.querySelectorAll("svg,canvas")].filter(el => {
    const rect = el.getBoundingClientRect();
    return rect.width >= 150 && rect.height >= 80;
  });
  const chart = charts[index];
  if (!chart) throw new Error("图表序号不存在，请重新读取图表列表");
  chart.scrollIntoView({block: "center", behavior: "instant"});
  const rect = chart.getBoundingClientRect();
  const tooltipTexts = () => [...document.querySelectorAll("[class*='tooltip'],[role='tooltip']")]
    .filter(tip => tip.getBoundingClientRect().width > 0).map(tip => pgyText(tip)).filter(Boolean);
  const before = new Set(tooltipTexts());
  const points = [];
  for (let i = 1; i <= steps; i++) {
    const x = rect.left + rect.width * i / (steps + 1);
    const y = rect.top + rect.height / 2;
    for (const type of ["pointermove", "mousemove", "mouseover"]) {
      const EventType = type === "pointermove" ? PointerEvent : MouseEvent;
      chart.dispatchEvent(new EventType(type, {bubbles: true, clientX: x, clientY: y}));
      chart.parentElement.dispatchEvent(new EventType(type, {bubbles: false, clientX: x, clientY: y}));
    }
    await new Promise(resolve => setTimeout(resolve, 100));
    for (const tip of document.querySelectorAll("[class*='tooltip'],[role='tooltip']")) {
      const text = pgyText(tip);
      if (text && tip.getBoundingClientRect().width > 0 && !before.has(text) && !points.includes(text)) points.push(text);
    }
  }
  return {index, points, partial: points.length === 0,
    message: points.length ? null : "当前图表未暴露悬停数值，未伪造数据"};
}

async function pgyFilter(group, option) {
  const labels = [...document.querySelectorAll("span,div")]
    .filter(el => el.children.length === 0 && pgyText(el) === group && el.getBoundingClientRect().width > 0);
  if (labels.length !== 1) throw new Error(`无法确认筛选分组：${group}`);
  const container = labels[0].parentElement;
  let candidates = [...container.querySelectorAll("button,.d-radio,[role=button]")]
    .filter(el => pgyText(el) === option && el.getBoundingClientRect().width > 0);
  if (!candidates.length) {
    const select = container.querySelector(".d-select-wrapper,button");
    if (!select) throw new Error(`筛选分组没有可选控件：${group}`);
    select.click();
    await new Promise(resolve => setTimeout(resolve, 200));
    candidates = [...document.querySelectorAll(".d-select-option,[role=option],button")]
      .filter(el => pgyText(el) === option && el.getBoundingClientRect().width > 0);
  }
  if (candidates.length !== 1) throw new Error(`筛选项不存在或不唯一：${group}/${option}`);
  candidates[0].click();
  return {group, option, selected: true};
}

async function pgyHandle(command, args, tab, execute) {
  await chrome.scripting.executeScript({target: {tabId: tab.id}, files: ["pgy.js"]});
  if (command === "pgy_submit_search") {
    return execute(tab, placeholder => {
      const input = [...document.querySelectorAll("input,textarea")]
        .find(el => (el.placeholder || "").includes(placeholder) && el.getBoundingClientRect().width > 0);
      if (!input) throw new Error("没有找到搜索输入框");
      const button = document.evaluate("following::button[1]", input, null,
        XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
      if (!button) throw new Error("没有找到唯一搜索按钮");
      button.click();
      return {clicked: true, input_value: input.value};
    }, [args.placeholder]);
  }
  if (command === "pgy_filter") return execute(tab, pgyFilter, [args.group, args.option]);
  if (command === "pgy_open_creator") {
    const before = await chrome.tabs.query({url: "https://*.xiaohongshu.com/*"});
    const result = await execute(tab, pgyOpenCreator, [args.nickname, args.preferImage === true]);
    await new Promise(resolve => setTimeout(resolve, 1000));
    const after = await chrome.tabs.query({url: "https://*.xiaohongshu.com/*"});
    const ids = new Set(before.map(item => item.id));
    const created = after.find(item => !ids.has(item.id));
    if (created) await chrome.tabs.update(created.id, {active: true});
    return result;
  }
  if (command === "pgy_hover_nav") {
    return execute(tab, async text => {
      const button = [...document.querySelectorAll("button")]
        .find(el => pgyText(el) === text && el.getBoundingClientRect().width > 0);
      if (!button) throw new Error(`没有找到导航按钮：${text}`);
      for (const type of ["pointerenter", "pointerover", "mouseover", "mouseenter"]) {
        const EventType = type.startsWith("pointer") ? PointerEvent : MouseEvent;
        button.dispatchEvent(new EventType(type, {bubbles: type.endsWith("over")}));
        button.parentElement.dispatchEvent(new EventType(type, {bubbles: type.endsWith("over")}));
      }
      await new Promise(resolve => setTimeout(resolve, 500));
      return {hovered: true, text};
    }, [args.text]);
  }
  if (command === "pgy_nav") {
    const before = await chrome.tabs.query({});
    const result = await withDebugger(tab, async target => {
      const point = await execute(tab, text => {
        const buttons = [...document.querySelectorAll("button")]
          .filter(el => pgyText(el) === text && el.getBoundingClientRect().width > 0);
        if (!buttons.length) throw new Error(`没有找到导航按钮：${text}`);
        const rect = buttons[0].getBoundingClientRect();
        return {x: rect.left + rect.width / 2, y: rect.top + rect.height / 2};
      }, [args.text]);
      await mouseClick(target, point);
      return {clicked: true, text: args.text};
    });
    await new Promise(resolve => setTimeout(resolve, 1000));
    const after = await chrome.tabs.query({});
    const ids = new Set(before.map(item => item.id));
    const created = after.find(item => !ids.has(item.id));
    if (created) await chrome.tabs.update(created.id, {active: true});
    return {...result, created: created ? {url: created.url} : null};
  }
  if (command === "pgy_navigation") {
    return execute(tab, () => ({items: [...document.querySelectorAll("button")].slice(0, 10).map(el => ({
      text: pgyText(el), html: el.outerHTML, parent: el.parentElement.outerHTML.slice(0, 3000),
      events: Object.keys(el._vei || {}), parentEvents: Object.keys(el.parentElement._vei || {}),
      ancestors: [el.parentElement, el.parentElement.parentElement, el.parentElement.parentElement.parentElement]
        .filter(Boolean).map(parent => ({tag: parent.tagName, className: parent.className, events: Object.keys(parent._vei || {})}))
    }))}), []);
  }
  if (command === "pgy_pagination") {
    return execute(tab, () => ({items: [...document.querySelectorAll("[class*='pagination']")]
      .filter(el => el.getBoundingClientRect().width > 0)
      .map(el => ({tag: el.tagName, className: el.className, text: pgyText(el), html: el.outerHTML.slice(0, 12000)}))}), []);
  }
  if (command === "pgy_open_note") {
    const before = await chrome.tabs.query({url: "https://*.xiaohongshu.com/*"});
    const result = await execute(tab, pgyOpenNote, [args.index]);
    await new Promise(resolve => setTimeout(resolve, 1200));
    const after = await chrome.tabs.query({url: "https://*.xiaohongshu.com/*"});
    const ids = new Set(before.map(item => item.id));
    const created = after.find(item => !ids.has(item.id));
    if (created) {
      await chrome.tabs.update(created.id, {active: true});
      return {...result, open_mode: "note"};
    }
    const searchUrl = `https://www.xiaohongshu.com/search_result?keyword=${encodeURIComponent(result.title || "")}`;
    await chrome.tabs.create({url: searchUrl, active: true});
    return {...result, open_mode: "search", search_url: searchUrl};
  }
  if (command === "pgy_page") return execute(tab, pgyPage, [args.direction]);
  if (command === "pgy_chart_hover") return execute(tab, pgyChartHover, [args.index, args.steps || 8]);
  if (command === "pgy_open_selected") {
    return execute(tab, () => {
      const button = [...document.querySelectorAll("button,[role=button]")]
        .find(el => pgyText(el).startsWith("已选博主") && el.getBoundingClientRect().width > 0);
      if (!button) throw new Error("没有找到已选博主入口");
      if (/已选博主·0/.test(pgyText(button))) return {opened: false, empty: true, items: []};
      button.click();
      return {opened: true};
    }, []);
  }
  if (command === "pgy_profile") return execute(tab, pgyProfile, []);
  if (command === "pgy_notes") return execute(tab, pgyNotes, []);
  if (command === "pgy_fans") return execute(tab, pgyFans, []);
  if (command === "pgy_dashboard") return execute(tab, pgyDashboard, []);
  if (command === "pgy_charts") return execute(tab, () => ({items: pgyCharts()}), []);
  if (command === "pgy_selected_list" && /已选博主·0/.test(document.body?.innerText || "")) {
    return execute(tab, () => ({kind: "selected_list", empty: true, items: [], tables: [],
      url: location.href, captured_at: new Date().toISOString()}), []);
  }
  if (command === "pgy_creators" || command === "pgy_live_list" || command === "pgy_selected_list") {
    return execute(tab, kind => ({
      kind, url: location.href, captured_at: new Date().toISOString(),
      text: document.body?.innerText || "", tables: pgyTables(), ...pgyMedia()
    }), [command]);
  }
  throw new Error(`不支持的蒲公英命令：${command}`);
}
