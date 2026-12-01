#!/usr/bin/env python3
"""
UMOOCs 视频自动串播工具

用 Playwright 的 context.add_init_script() 把视频脚本注入到所有 frame
（包括跨域播放器 iframe），实现课程视频自动串播完成。

依赖
----
- Python 3.10+
- playwright + chromium
- 上游 unipus-course-assistant 仓库里的视频脚本
  （assets/unipus-<课程ID>-video.user.js，其他课程要改 VIDEO_IDS）
- 已保存的登录态 JSON（用 保存登录态.py 生成）

用法
----
1. 首次使用：先保存登录态
   python3 保存登录态.py \\
       --url https://moocs.unipus.cn/my/course/8021 \\
       --output ./登录态.json

2. 串播视频
   python3 视频串播.py \\
       --视频脚本 ./unipus-8021-video.user.js \\
       --课程地址 https://moocs.unipus.cn/my/course/8021 \\
       --登录态 ./登录态.json \\
       --监控 7200
"""
import argparse
import asyncio
import sys
import time


def 安全执行(page, js, 重试=5, 等待=2):
    """执行 JS，对导航导致的 'Execution context was destroyed' 错误做容错。"""
    async def _run():
        for _ in range(重试):
            try:
                return await page.evaluate(js)
            except Exception as e:
                msg = str(e)
                if 'Execution context was destroyed' in msg or 'navigation' in msg:
                    await asyncio.sleep(等待)
                    continue
                return None
        return None
    return _run


async def 主流程():
    ap = argparse.ArgumentParser()
    ap.add_argument('--视频脚本', required=True, help='视频 user.js 文件路径')
    ap.add_argument('--课程地址', required=True, help='课程目录页 URL')
    ap.add_argument('--登录态', required=True, help='Playwright storage_state JSON 路径')
    ap.add_argument('--监控', type=int, default=7200, help='监控时长（秒），默认 7200 = 2 小时')
    ap.add_argument('--截图', default='./视频完成截图.png', help='完成时截图保存路径')
    args = ap.parse_args()

    from playwright.async_api import async_playwright

    with open(args.视频脚本) as f:
        脚本内容 = f.read()
    print(f'[开始] 加载视频脚本（{len(脚本内容)} 字符）', flush=True)

    async with async_playwright() as p:
        浏览器 = await p.chromium.launch(headless=False, args=['--no-sandbox'])
        上下文 = await 浏览器.new_context(storage_state=args.登录态)
        # 关键：在所有 frame 的所有新文档加载时都执行该脚本（含跨域 iframe）
        await 上下文.add_init_script(脚本内容)
        print(f'[开始] 已设置 add_init_script 注入所有 frame', flush=True)

        页面 = await 上下文.new_page()
        页面.set_default_timeout(30000)

        print(f'[导航] 打开 {args.课程地址}', flush=True)
        await 页面.goto(args.课程地址, wait_until='domcontentloaded', timeout=30000)
        await 页面.wait_for_timeout(5000)

        当前地址 = 页面.url
        if 'login' in 当前地址 or 'passport' in 当前地址 or 'sso' in 当前地址:
            print(f'[登录] 未登录，位于：{当前地址}', flush=True)
            print('[登录] 请在弹出的浏览器窗口中手动登录，最多等 120 秒...', flush=True)
            for _ in range(12):
                await 页面.wait_for_timeout(10000)
                当前地址 = 页面.url
                if 'course/' in 当前地址 and 'login' not in 当前地址:
                    print('[登录] 登录成功', flush=True)
                    break
            else:
                print('[登录] 登录失败', flush=True)
                await 上下文.close()
                await 浏览器.close()
                sys.exit(1)

        print(f'[导航] 当前位于 {页面.url} / {await 页面.title()}', flush=True)

        状态 = await 安全执行(页面, '''() => {
            const panel = document.querySelector("#codex-unipus-video-status");
            return {
                panel: panel ? panel.innerText.slice(0,200) : "无面板",
                url: location.href,
            };
        }''')()
        print(f'[检查] {状态}', flush=True)

        print(f'[监控] 最多监控 {args.监控} 秒...', flush=True)
        起始 = time.time()
        上次地址 = ''
        上次面板 = ''
        while time.time() - 起始 < args.监控:
            await asyncio.sleep(15)
            已耗时 = int(time.time() - 起始)
            当前地址 = 页面.url
            if 当前地址 != 上次地址:
                print(f'[{已耗时}s] 地址变化：{当前地址}', flush=True)
                上次地址 = 当前地址

            面板 = await 安全执行(页面, '''() => {
                const el = document.querySelector("#codex-unipus-video-status");
                return el ? el.innerText.slice(0, 200) : "无面板";
            }''')()
            if 面板 != 上次面板:
                print(f'[{已耗时}s] 面板：{面板}', flush=True)
                上次面板 = 面板

            全部完成 = await 安全执行(页面, '''() => {
                const el = document.querySelector("#codex-unipus-video-status");
                if (!el) return false;
                const t = el.innerText;
                return t.includes('全部完成') || t.includes('全部视频完成') || t.includes('没有未完成');
            }''')()
            if 全部完成:
                print(f'[完成] 所有视频已完成，耗时 {已耗时} 秒！', flush=True)
                break

        最终面板 = await 安全执行(页面, '''() => {
            const el = document.querySelector("#codex-unipus-video-status");
            return el ? el.innerText : "无面板";
        }''')()
        print(f'[最终] 地址：{页面.url}', flush=True)
        print(f'[最终] 面板：{最终面板}', flush=True)

        await 页面.screenshot(path=args.截图)
        print(f'[完成] 截图已保存到 {args.截图}', flush=True)
        await 上下文.close()
        await 浏览器.close()


if __name__ == '__main__':
    asyncio.run(主流程())
