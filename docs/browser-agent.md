# Playwright 注入经验

## 跨域 iframe 注入

UMOOCs 视频播放器在跨域 iframe（`service-cdn.qiqiuyun.net`）中。
顶层 `page.evaluate()` 无法访问跨域 frame 的 DOM。

**解决方案**：`context.add_init_script(script)` 会在所有 frame 的所有新文档加载时执行，
包括跨域 iframe。这是关键。

### 对比 CDP

```python
# CDP 方案：每个 target 要单独注册
cdp = await context.new_cdp_session(page)
await cdp.send('Page.addScriptToEvaluateOnNewDocument', {'source': script})
# 但 CDP 只作用于该 target，跨域 iframe 需要另外的 session

# add_init_script 方案：一次注册，所有 frame 都生效
await context.add_init_script(script)
```

**推荐 `add_init_script`**，更简单，覆盖跨域 frame。

## 登录态复用

Playwright 的 `storage_state` 包含 cookie + localStorage。

```python
# 保存
await context.storage_state(path='./unipus_state.json')

# 复用
context = await browser.new_context(storage_state='./unipus_state.json')
```

UMOOCs 的 SSO 登录在 `sso.unipus.cn`，cookie 跨 `.unipus.cn` 域共享。
保存 state 时确保包含 `sso.unipus.cn` 和 `.unipus.cn` 的 cookie。

## 导航容错

页面自动串播时，`location.assign()` 会销毁当前 execution context。
后续 `page.evaluate()` 会抛 `Execution context was destroyed`。

**容错写法**：

```python
async def safe_eval(page, js, retries=5):
    for i in range(retries):
        try:
            return await page.evaluate(js)
        except Exception as e:
            if 'Execution context was destroyed' in str(e):
                await asyncio.sleep(2)
                continue
            raise
```

## 倍速限制

视频脚本默认 16× 速播，但 UMOOCs 的 player 通常限制 `playbackRate` 为 1。
脚本会检测 `playbackRate` 实际值，fallback 到「末尾三秒」模式：

```js
video.currentTime = video.duration - 3;
```

然后让视频自然结束，服务器确认完成后串播。

## 截图时机

`page.screenshot()` 必须在导航完成后调用，否则可能拍到白屏。
建议 `await page.wait_for_load_state('networkidle')` 或 sleep 3s。
