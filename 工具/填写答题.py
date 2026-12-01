#!/usr/bin/env python3
"""
UMOOCs 作业 / 测验 / 期末考自动填写提交

在答题 iframe 中填写答案并提交。支持判断题（单选 radio）、填空题（text）、完形填空（多个 text）。

用法
----
1. 准备答案 JSON（参考 示例/8021期末考答案.json）
2. 运行：
   python3 填写答题.py \\
       --登录态 ./登录态.json \\
       --地址 https://moocs.unipus.cn/course/8021/task/601695/show \\
       --答案 ./答案.json \\
       --提交

注意：期末考通常只允许一次提交，提交前请人工核对答案。
"""
import argparse
import asyncio
import base64
import json
import os
import sys


async def 主流程():
    ap = argparse.ArgumentParser()
    ap.add_argument('--登录态', required=True, help='Playwright storage_state JSON 路径')
    ap.add_argument('--地址', required=True, help='任务 show 页 URL（如 /course/8021/task/601695/show）')
    ap.add_argument('--答案', required=True, help='答案 JSON 文件路径')
    ap.add_argument('--提交', action='store_true', help='填写后点击提交按钮')
    args = ap.parse_args()

    with open(args.答案) as f:
        计划 = json.load(f)

    # 找答题助手.js（同仓库内 或 上游仓库）
    助手路径 = os.path.join(os.path.dirname(__file__), '..', '脚本', '答题助手.js')
    if not os.path.exists(助手路径):
        助手路径 = os.path.expanduser(
            '~/.workbuddy/skills/unipus-course-assistant/scripts/assessment-dom.js'
        )
    with open(助手路径) as f:
        助手源码 = f.read()

    # 把助手 base64 编码后通过 atob 注入顶层页面，再操作 iframe 内的 DOM
    b64 = base64.b64encode(助手源码.encode('utf-8')).decode()
    计划json = json.dumps(计划, ensure_ascii=False)
    提交参数 = 'true' if args.提交 else 'false'

    js = f"""
(async () => {{
    const b64 = "{b64}";
    const src = atob(b64);
    const 计划 = {计划json};
    const 外层 = document.querySelector("#task-content-iframe");
    if (!外层 || !外层.contentDocument)
        return JSON.stringify({{ok:false, 错误:"iframe 不可访问"}});

    // 先点「开始做题 / 开始考试」
    const 开始按钮 = Array.from(外层.contentDocument.querySelectorAll("a.btn, button"))
        .find(b => b.textContent.includes("开始做题") || b.textContent.includes("开始考试"));
    if (开始按钮) 开始按钮.click();
    await new Promise(r => setTimeout(r, 3000));

    // 重新获取 iframe（可能已重新渲染）
    const 外层2 = document.querySelector("#task-content-iframe");
    if (!外层2 || !外层2.contentDocument)
        return JSON.stringify({{ok:false, 错误:"iframe 重新访问失败"}});

    const doc = 外层2.contentDocument;
    const 已填 = {{}};
    const 错误 = [];

    for (const [题id, 答案] of Object.entries(计划.answers)) {{
        const 行 = doc.getElementById(题id);
        if (!行) {{ 错误.push(题id + " 未找到"); continue; }}

        if (答案.kind === "choice") {{
            const 目标 = 行.querySelector('input[type=radio][value="' + 答案.values[0] + '"]');
            if (目标) {{
                目标.checked = true;
                目标.dispatchEvent(new Event("change", {{bubbles: true}}));
                已填[题id] = 答案.values[0];
            }} else 错误.push(题id + " 目标单选未找到");
        }} else if (答案.kind === "text") {{
            const 输入框 = 行.querySelectorAll("input[type=text], textarea");
            if (输入框.length !== 答案.values.length) {{
                错误.push(题id + " 输入框数量不匹配 " + 输入框.length + " vs " + 答案.values.length);
                continue;
            }}
            输入框.forEach((inp, i) => {{
                inp.value = 答案.values[i];
                inp.dispatchEvent(new Event("input", {{bubbles: true}}));
                inp.dispatchEvent(new Event("change", {{bubbles: true}}));
            }});
            已填[题id] = 答案.values;
        }}
    }}

    let 已提交 = null;
    if ({提交参数}) {{
        const 提交按钮 = Array.from(doc.querySelectorAll("button, a"))
            .find(b => b.textContent.includes("确认交卷") || b.textContent.includes("提交"));
        if (提交按钮) {{
            提交按钮.click();
            await new Promise(r => setTimeout(r, 3000));
            已提交 = 提交按钮.textContent.trim();
        }}
    }}

    return JSON.stringify({{ok: true, 已填数量: Object.keys(已填).length, 错误, 已提交}});
}})()
"""

    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        浏览器 = await p.chromium.launch(headless=False, args=['--no-sandbox'])
        上下文 = await 浏览器.new_context(storage_state=args.登录态)
        页面 = await 上下文.new_page()
        页面.set_default_timeout(30000)

        print(f'[导航] 打开 {args.地址}', flush=True)
        await 页面.goto(args.地址, wait_until='domcontentloaded', timeout=30000)
        await 页面.wait_for_timeout(3000)

        if 'login' in 页面.url or 'passport' in 页面.url:
            print('[登录] 未登录，请在浏览器中完成登录...')
            for _ in range(30):
                await 页面.wait_for_timeout(5000)
                if 'course/' in 页面.url:
                    print('[登录] 登录成功')
                    break
            else:
                print('[登录] 登录失败')
                sys.exit(1)

        print('[填写] 注入填写脚本...', flush=True)
        结果 = await 页面.evaluate(js)
        结果 = json.loads(结果)
        print('[结果]', json.dumps(结果, ensure_ascii=False, indent=2))

        if args.提交:
            await 页面.wait_for_timeout(3000)
            最终文本 = await 页面.evaluate('''() => {
                const 外层 = document.querySelector("#task-content-iframe");
                return 外层?.contentDocument?.body?.innerText?.slice(0, 400) || "";
            }''')
            print('[最终]', 最终文本)

        截图路径 = './答题结果截图.png'
        await 页面.screenshot(path=截图路径)
        print(f'[完成] 截图已保存到 {截图路径}')
        await 上下文.close()
        await 浏览器.close()


if __name__ == '__main__':
    asyncio.run(主流程())
