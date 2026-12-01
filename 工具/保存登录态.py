#!/usr/bin/env python3
"""
UMOOCs 登录态保存工具

首次使用视频串播/答题工具前，需要手动登录一次 UMOOCs，
把 cookie 保存为 storage_state JSON，后续工具直接复用。

用法
----
python3 保存登录态.py \\
    --url https://moocs.unipus.cn/my/course/8021 \\
    --输出 ./登录态.json

会弹出一个 Chromium 窗口，你在里面完成 UMOOCs 的 SSO 登录。
登录完成后回到终端按回车保存。
"""
import argparse
import asyncio


async def 主流程():
    ap = argparse.ArgumentParser()
    ap.add_argument('--浏览器', default='chromium', choices=['chromium', 'firefox', 'webkit'])
    ap.add_argument('--url', required=True, help='登录后要导航到的课程页 URL')
    ap.add_argument('--输出', default='./登录态.json')
    args = ap.parse_args()

    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        浏览器 = await getattr(p, args.浏览器).launch(headless=False, args=['--no-sandbox'])
        上下文 = await 浏览器.new_context()
        页面 = await 上下文.new_page()
        await 页面.goto(args.url, wait_until='domcontentloaded')
        print(f'[登录] 请在浏览器中完成登录，登录成功后回到终端按回车，保存到 {args.输出}')
        input('已登录请回车...')
        await 上下文.storage_state(path=args.输出)
        cookie数量 = len(await 上下文.cookies())
        print(f'[完成] 已保存 {cookie数量} 个 cookie 到 {args.输出}')
        await 上下文.close()
        await 浏览器.close()


if __name__ == '__main__':
    asyncio.run(主流程())
