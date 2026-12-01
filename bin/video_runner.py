#!/usr/bin/env python3
"""
Unipus UMOOCs 视频自动串播 runner

使用 Playwright + context.add_init_script() 将 video user.js 注入到所有 frame
（包括跨域 player iframe），实现课程视频自动串播。

依赖
----
- playwright + chromium
- unipus-course-assistant 仓库中的 video user.js（assets/unipus-<id>-video.user.js）
- 已保存的登录态 storage_state JSON（cookie）

用法
----
1. 首次使用：先运行 setup.py 保存登录态
   python3 setup.py save-state --browser chromium --course-url https://moocs.unipus.cn/my/course/8021
2. 串播视频：
   python3 video_runner.py \
       --user-js /path/to/unipus-8021-video.user.js \
       --course-url https://moocs.unipus.cn/my/course/8021 \
       --state ./unipus_state.json \
       --monitor 7200
"""
import argparse
import asyncio
import json
import os
import sys
import time


def safe_page_eval(page, js, retries=5, wait=2):
    """执行 JS，对导航导致的 'Execution context was destroyed' 错误做容错。"""
    async def _run():
        for i in range(retries):
            try:
                return await page.evaluate(js)
            except Exception as e:
                msg = str(e)
                if 'Execution context was destroyed' in msg or 'navigation' in msg:
                    await asyncio.sleep(wait)
                    continue
                return None
        return None
    return _run


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--user-js', required=True, help='video user.js 文件路径')
    ap.add_argument('--course-url', required=True, help='课程目录页 URL')
    ap.add_argument('--state', required=True, help='Playwright storage_state JSON 路径')
    ap.add_argument('--monitor', type=int, default=7200, help='监控时长（秒），默认 7200 = 2 小时')
    ap.add_argument('--screenshot', default='./video_final.png', help='完成截图保存路径')
    args = ap.parse_args()

    from playwright.async_api import async_playwright

    with open(args.user_js) as f:
        script_src = f.read()
    print(f'[init] loaded user.js ({len(script_src)} chars)', flush=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, args=['--no-sandbox'])
        context = await browser.new_context(storage_state=args.state)
        await context.add_init_script(script_src)
        print(f'[init] add_init_script set up for ALL frames', flush=True)

        page = await context.new_page()
        page.set_default_timeout(30000)

        print(f'[nav] goto {args.course_url}', flush=True)
        await page.goto(args.course_url, wait_until='domcontentloaded', timeout=30000)
        await page.wait_for_timeout(5000)

        cur_url = page.url
        if 'login' in cur_url or 'passport' in cur_url or 'sso' in cur_url:
            print(f'[auth] not logged in, at: {cur_url}', flush=True)
            print('[auth] 请在弹出的浏览器中登录，等待 120s...', flush=True)
            for i in range(12):
                await page.wait_for_timeout(10000)
                cur_url = page.url
                if 'course/' in cur_url and 'login' not in cur_url:
                    print(f'[auth] 登录成功', flush=True)
                    break
            else:
                print(f'[auth] 登录失败', flush=True)
                await context.close()
                await browser.close()
                sys.exit(1)

        print(f'[nav] at {page.url} / {await page.title()}', flush=True)

        status = await safe_page_eval(page, '''() => {
            const panel = document.querySelector("#codex-unipus-video-status");
            return {
                panel: panel ? panel.innerText.slice(0, 200) : "no panel",
                url: location.href,
            };
        }''')()
        print(f'[check] {status}', flush=True)

        print(f'[watch] monitoring for {args.monitor}s...', flush=True)
        start = time.time()
        last_url = ''
        last_panel = ''
        while time.time() - start < args.monitor:
            await asyncio.sleep(15)
            elapsed = int(time.time() - start)
            cur_url = page.url
            if cur_url != last_url:
                print(f'[{elapsed}s] URL: {cur_url}', flush=True)
                last_url = cur_url

            panel = await safe_page_eval(page, '''() => {
                const el = document.querySelector("#codex-unipus-video-status");
                return el ? el.innerText.slice(0, 200) : "no panel";
            }''')()
            if panel != last_panel:
                print(f'[{elapsed}s] panel: {panel}', flush=True)
                last_panel = panel

            all_done = await safe_page_eval(page, '''() => {
                const el = document.querySelector("#codex-unipus-video-status");
                if (!el) return false;
                const t = el.innerText;
                return t.includes('全部完成') || t.includes('全部视频完成') || t.includes('没有未完成');
            }''')()
            if all_done:
                print(f'[done] all videos completed at {elapsed}s!', flush=True)
                break

        final_panel = await safe_page_eval(page, '''() => {
            const el = document.querySelector("#codex-unipus-video-status");
            return el ? el.innerText : "no panel";
        }''')()
        print(f'[final] url: {page.url}', flush=True)
        print(f'[final] panel: {final_panel}', flush=True)

        await page.screenshot(path=args.screenshot)
        print(f'[done] screenshot saved to {args.screenshot}', flush=True)
        await context.close()
        await browser.close()


if __name__ == '__main__':
    asyncio.run(main())
