let socket = null;

function isXhs(url) {
  const host = new URL(url).hostname;
  return host === "xiaohongshu.com" || host.endsWith(".xiaohongshu.com");
}

async function targetTab(host) {
  const pattern = host ? `https://${host}/*` : "https://*.xiaohongshu.com/*";
  const [active] = await chrome.tabs.query({active: true, currentWindow: true, url: pattern});
  if (active) return active;
  const tabs = await chrome.tabs.query({url: pattern});
  if (!tabs.length) throw new Error(`请先打开目标页面：${host || "小红书"}`);
  return tabs[0];
}

async function execute(tab, func, args=[]) {
  const [result] = await chrome.scripting.executeScript({target: {tabId: tab.id}, func, args});
  if (result?.error) throw new Error(result.error.description || String(result.error));
  if (!result || result.result === null || result.result === undefined) {
    throw new Error("页面操作失败或未返回结果");
  }
  return result.result;
}

async function withDebugger(tab, callback) {
  const target = {tabId: tab.id};
  try {
    await chrome.debugger.attach(target, "1.3");
  } catch (error) {
    if (!String(error).includes("Another debugger")) throw error;
    await chrome.debugger.detach(target);
    await chrome.debugger.attach(target, "1.3");
  }
  try {
    return await callback(target);
  } finally {
    await chrome.debugger.detach(target).catch(() => {});
  }
}

async function mouseClick(target, {x, y}) {
  await chrome.debugger.sendCommand(target, "Input.dispatchMouseEvent", {
    type: "mouseMoved", x, y, button: "none", buttons: 0
  });
  await chrome.debugger.sendCommand(target, "Input.dispatchMouseEvent", {
    type: "mousePressed", x, y, button: "left", buttons: 1, clickCount: 1
  });
  await new Promise(resolve => setTimeout(resolve, 80));
  await chrome.debugger.sendCommand(target, "Input.dispatchMouseEvent", {
    type: "mouseReleased", x, y, button: "left", buttons: 0, clickCount: 1
  });
}

async function handle(command, args) {
  if (command === "get_version") {
    return {version: chrome.runtime.getManifest().version};
  }
  if (command === "reload") {
    setTimeout(() => chrome.runtime.reload(), 100);
    return {reloading: true};
  }
  if (command === "open") {
    if (!isXhs(args.url)) throw new Error("只允许打开小红书页面");
    const tabs = await chrome.tabs.query({url: args.host ? `https://${args.host}/*` : "https://*.xiaohongshu.com/*"});
    if (tabs.length) await chrome.tabs.update(tabs[0].id, {url: args.url, active: true});
    else await chrome.tabs.create({url: args.url, active: true});
    return {url: args.url};
  }
  const tab = await targetTab(args.host);
  if (command === "scroll") {
    return execute(tab, (delta) => {
      window.scrollBy({top: delta, behavior: "instant"});
      return {scroll_y: window.scrollY};
    }, [args.delta]);
  }
  if (command === "back") {
    return execute(tab, () => {
      history.back();
      return {back: true};
    }, []);
  }
  if (command === "video") {
    return execute(tab, async (action, seconds) => {
      const video = document.querySelector("video");
      if (!video) throw new Error("当前页面没有视频");
      if (action === "video_play") await video.play();
      if (action === "video_pause") video.pause();
      if (action === "video_seek") video.currentTime = Math.min(seconds, video.duration || seconds);
      return {paused: video.paused, current_time: video.currentTime, duration: video.duration || null};
    }, [args.action, args.seconds || 0]);
  }
  if (command === "image") {
    return execute(tab, (action) => {
      const selector = action === "image_next" ? ".arrow-controller.right,[aria-label*='下一张']" : ".arrow-controller.left,[aria-label*='上一张']";
      const button = document.querySelector(selector);
      if (!button) throw new Error("当前页面没有对应的图片切换按钮");
      button.click();
      return {action};
    }, [args.action]);
  }
  if (command === "comments") {
    return execute(tab, () => [...document.querySelectorAll(".comment-item")].map((el, index) => ({
      id: el.getAttribute("data-comment-id"), position: index,
      author: (el.querySelector(".author .name,.name")?.innerText || "").trim(),
      text: (el.querySelector(".note-text,.content")?.innerText || el.innerText || "").trim(),
      likes: (el.querySelector(".like .count")?.innerText || "").trim() || null
    })), []);
  }
  if (command === "screenshot") {
    return withDebugger(tab, async target => {
      const result = await chrome.debugger.sendCommand(target, "Page.captureScreenshot", {format: "png"});
      return {base64: result.data};
    });
  }
  if (command === "trusted_search") {
    return withDebugger(tab, async target => {
      const point = await execute(tab, placeholder => {
        const input = [...document.querySelectorAll("input,textarea")]
          .find(el => (el.placeholder || "").includes(placeholder));
        if (!input) throw new Error(`页面没有找到输入框：${placeholder}`);
        input.scrollIntoView({block: "center", behavior: "instant"});
        input.focus();
        input.select();
        const rect = input.getBoundingClientRect();
        return {x: rect.left + rect.width / 2, y: rect.top + rect.height / 2};
      }, [args.placeholder]);
      await mouseClick(target, point);
      await execute(tab, placeholder => {
        const input = [...document.querySelectorAll("input,textarea")]
          .find(el => (el.placeholder || "").includes(placeholder));
        input.focus();
        input.select();
        return true;
      }, [args.placeholder]);
      await chrome.debugger.sendCommand(target, "Input.insertText", {text: args.text});
      await new Promise(resolve => setTimeout(resolve, 200));
      const inputValue = await execute(tab, placeholder => {
        const input = [...document.querySelectorAll("input,textarea")]
          .find(el => (el.placeholder || "").includes(placeholder) && el.getBoundingClientRect().width > 0);
        return input?.value || "";
      }, [args.placeholder]);
      if (args.pressEnter) {
        for (const type of ["rawKeyDown", "keyUp"]) {
          await chrome.debugger.sendCommand(target, "Input.dispatchKeyEvent", {
            type, key: "Enter", code: "Enter", windowsVirtualKeyCode: 13, nativeVirtualKeyCode: 13
          });
        }
      }
      return {filled: true, text: args.text, input_value: inputValue,
        pressed_enter: args.pressEnter === true};
    });
  }
  if (command === "click_text") {
    return execute(tab, (text) => {
      const candidates = [...document.querySelectorAll("a,button,[role=button],span,div")]
        .filter(el => (el.innerText || el.textContent || "").trim() === text && el.offsetParent !== null);
      if (!candidates.length) throw new Error(`页面没有找到可点击文本：${text}`);
      const element = candidates[candidates.length - 1];
      const target = element.closest("a,button,[role=button]") || element;
      target.scrollIntoView({block: "center"});
      target.click();
      return {clicked: true, text};
    }, [args.text]);
  }
  if (command === "fill") {
    return execute(tab, (placeholder, text, pressEnter) => {
      const input = [...document.querySelectorAll("input,textarea")]
        .find(el => (el.placeholder || "").includes(placeholder));
      if (!input) throw new Error(`页面没有找到输入框：${placeholder}`);
      input.focus();
      document.execCommand("selectAll");
      const inserted = document.execCommand("insertText", false, text);
      if (!inserted) {
        const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(input), "value").set;
        setter.call(input, text);
        input.dispatchEvent(new InputEvent("input", {bubbles: true, data: text, inputType: "insertText"}));
        input.dispatchEvent(new Event("change", {bubbles: true}));
      }
      if (pressEnter) {
        for (const type of ["keydown", "keypress", "keyup"]) {
          input.dispatchEvent(new KeyboardEvent(type, {key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true}));
        }
      }
      return {filled: true, text, pressed_enter: pressEnter};
    }, [args.placeholder, args.text, args.pressEnter === true]);
  }
  if (command === "inspect_placeholder") {
    return execute(tab, (placeholder) => {
      const input = [...document.querySelectorAll("input,textarea")]
        .find(el => (el.placeholder || "").includes(placeholder));
      if (!input) throw new Error(`页面没有找到输入框：${placeholder}`);
      return {
        input: {tag: input.tagName, id: input.id, className: input.className},
        parent: {
          tag: input.parentElement.tagName,
          className: input.parentElement.className,
          children: [...input.parentElement.children].map(el => ({
            tag: el.tagName, className: el.className,
            text: (el.innerText || el.getAttribute("aria-label") || "").slice(0, 100)
          }))
        }
      };
    }, [args.placeholder]);
  }
  if (command === "click") {
    return execute(tab, (url) => {
      const path = new URL(url).pathname;
      const link = [...document.querySelectorAll("a[href]")].find(a => a.pathname === path);
      if (!link) throw new Error("当前页面没有对应笔记链接");
      link.scrollIntoView({block: "center"});
      link.click();
      return {clicked: true, path};
    }, [args.url]);
  }
  if (command === "read") {
    return execute(tab, (includeHtml) => ({
      url: location.href, title: document.title,
      text: document.body?.innerText || "",
      html: includeHtml ? document.documentElement.outerHTML : null,
      images: [...document.images].map((img, index) => ({index,
        src: img.currentSrc || img.src, width: img.naturalWidth, height: img.naturalHeight, alt: img.alt})),
      videos: [...document.querySelectorAll("video")].map((video, index) => ({index,
        src: video.currentSrc || video.src || null, poster: video.poster || null,
        duration: video.duration || null, current_time: video.currentTime, paused: video.paused})),
      links: [...document.querySelectorAll("a[href]")].slice(0,100).map((a, index) => ({index,
        url: a.href, text: (a.innerText || "").trim().slice(0,200)})),
      controls: [...document.querySelectorAll("button,input,textarea,[role=button]")].slice(0,100).map((el, index) => ({index,
        tag: el.tagName.toLowerCase(), text: (el.innerText || el.value || el.getAttribute("aria-label") || "").trim().slice(0,200),
        placeholder: el.placeholder || null}))
    }), [args.includeHtml === true]);
  }
  throw new Error("不支持的扩展命令");
}

function connect(token) {
  if (socket) {
    socket.onclose = null;
    socket.close();
  }
  socket = new WebSocket(`ws://127.0.0.1:8766/?token=${encodeURIComponent(token)}`);
  socket.onopen = () => chrome.storage.local.set({token, lastError: ""});
  socket.onerror = () => chrome.storage.local.set({lastError: "无法连接本机服务"});
  socket.onclose = (event) => {
    chrome.storage.local.set({lastError: `连接已断开：${event.reason || event.code}`});
    setTimeout(() => chrome.storage.local.get("token", ({token: saved}) => {
      if (saved) connect(saved);
    }), 2000);
  };
  socket.onmessage = async (event) => {
    const request = JSON.parse(event.data);
    try {
      const data = await handle(request.command, request.args);
      socket.send(JSON.stringify({id: request.id, ok: true, data}));
    } catch (error) {
      socket.send(JSON.stringify({id: request.id, ok: false, error: String(error)}));
    }
  };
}

chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.type === "status") {
    sendResponse(socket?.readyState === WebSocket.OPEN);
    return;
  }
  if (request.type === "connect") {
    connect(request.token);
    const timer = setInterval(() => {
      if (socket?.readyState === WebSocket.OPEN) {
        clearInterval(timer);
        sendResponse(true);
      }
    }, 100);
    setTimeout(() => { clearInterval(timer); sendResponse(false); }, 3000);
    return true;
  }
});

chrome.storage.local.get("token", ({token}) => {
  if (token) connect(token);
});

chrome.alarms.create("social-info-keepalive", {periodInMinutes: 0.25});
chrome.alarms.onAlarm.addListener(() => {
  if (socket?.readyState !== WebSocket.OPEN) {
    chrome.storage.local.get("token", ({token}) => { if (token) connect(token); });
  }
});
