#!/usr/bin/env python3
"""
Unipus 登录态保存工具

首次使用视频 runner 前，需要手动登录一次 UMOOCs，把 cookie 存为 storage_state JSON。
之后 video_runner.py 就能复用该登录态。

用法
----
python3 save_state.py \
    --browser chromium \
    --url https://moocs.unipus.cn/my/course/8021 \
    --output ./unipus_state.json

会弹出一个 Chromium 窗口，你在里面登录 UMOOCs（SSO）。
登录完成后，回到终端按回车保存状态。
"""
import argparse
import asyncio
import sys


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--browser', default='chromium', choices=['chromium', 'firefox', 'webkit'])
    ap.add_argument('--url', required=True, help='登录完成后要导航到的页面')
    ap.add_argument('--output', default='./unipus_state.json')
    args = ap.parse_args()

    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await getattr(p, args.browser).launch(headless=False, args=['--no-sandbox'])
        context = await browser.new_context()
        page = await context.new_page()
        await page.goto(args.url, wait_until='domcontentloaded')
        print(f'[login] 请在浏览器中登录，然后按回车保存状态到 {args.output}')
        input('Press Enter when logged in...')
        await context.storage_state(path=args.output)
        cookies = len(await context.cookies())
        print(f'[done] saved {cookies} cookies to {args.output}')
        await context.close()
        await browser.close()


if __name__ == '__main__':
    asyncio.run(main())
