#!/usr/bin/env python3
"""
Unipus 答题自动化

在 iframe 中注入 assessment-dom.js helper，填写答案并提交。
支持判断题（radio）、填空题（text）、完形填空（多 text）。

用法
----
1. 先导航到答题页（show/activity_show）并点击「开始做题/开始考试」
2. 运行：
   python3 fill_assessment.py \
       --state ./unipus_state.json \
       --url https://moocs.unipus.cn/course/8021/task/601695/show \
       --answers ./exam_answers.json \
       --submit
"""
import argparse
import asyncio
import json
import sys


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--state', required=True)
    ap.add_argument('--url', required=True, help='任务 show 页 URL（如 /course/8021/task/601695/show）')
    ap.add_argument('--answers', required=True, help='JSON：{url, title, answers: {qid: {kind, values}}}')
    ap.add_argument('--submit', action='store_true', help='填写后点击提交按钮')
    ap.add_argument('--start', action='store_true', help='先点击开始做题/开始考试按钮')
    args = ap.parse_args()

    with open(args.answers) as f:
        plan = json.load(f)

    # 读 helper
    import os
    helper_path = os.path.join(os.path.dirname(__file__), '..', 'scripts', 'assessment-dom.js')
    if not os.path.exists(helper_path):
        # fallback 到上游仓库
        helper_path = os.path.expanduser(
            '~/.workbuddy/skills/unipus-course-assistant/scripts/assessment-dom.js'
        )
    with open(helper_path) as f:
        helper_src = f.read()

    import base64
    b64 = base64.b64encode(helper_src.encode('utf-8')).decode()
    answers_json = json.dumps(plan['answers'])

    # 在顶层注入 JS：把 helper 和 answers 传到 iframe 中执行
    js = f"""
(() => {{
    const b64 = "{b64}";
    const src = atob(b64);
    const helperFn = new Function("request", src);
    const plan = {json.dumps(plan)};
    const outer = document.querySelector("#task-content-iframe");
    if (!outer || !outer.contentWindow || !outer.contentDocument)
        return JSON.stringify({{ok:false, error:"iframe not accessible"}});

    // 先检查是否需要点「开始做题」
    let startInfo = null;
    const startBtn = Array.from(outer.contentDocument.querySelectorAll("a.btn, button"))
        .find(b => b.textContent.includes("开始做题") || b.textContent.includes("开始考试"));
    if (startBtn) startBtn.click();

    await new Promise(r => setTimeout(r, 3000));

    // 重新获取 iframe（可能已重新渲染）
    const outer2 = document.querySelector("#task-content-iframe");
    if (!outer2 || !outer2.contentDocument)
        return JSON.stringify({{ok:false, error:"iframe re-access failed"}});

    const doc = outer2.contentDocument;
    const filled = {{}};
    const errors = [];

    for (const [qid, answer] of Object.entries(plan.answers)) {{
        const row = doc.getElementById(qid);
        if (!row) {{ errors.push(qid + " not found"); continue; }}

        if (answer.kind === "choice") {{
            const target = row.querySelector('input[type=radio][value="' + answer.values[0] + '"]');
            if (target) {{
                target.checked = true;
                target.dispatchEvent(new Event("change", {{bubbles: true}}));
                filled[qid] = answer.values[0];
            }} else errors.push(qid + " target radio not found");
        }} else if (answer.kind === "text") {{
            const inputs = row.querySelectorAll("input[type=text], textarea");
            if (inputs.length !== answer.values.length) {{
                errors.push(qid + " field count mismatch " + inputs.length + " vs " + answer.values.length);
                continue;
            }}
            inputs.forEach((inp, i) => {{
                inp.value = answer.values[i];
                inp.dispatchEvent(new Event("input", {{bubbles: true}}));
                inp.dispatchEvent(new Event("change", {{bubbles: true}}));
            }});
            filled[qid] = answer.values;
        }}
    }}

    let submitted = null;
    if ({args.submit}) {{
        const btns = Array.from(doc.querySelectorAll("button, a"));
        const submitBtn = btns.find(b => b.textContent.includes("确认交卷") || b.textContent.includes("提交"));
        if (submitBtn) {{
            submitBtn.click();
            await new Promise(r => setTimeout(r, 3000));
            submitted = submitBtn.textContent.trim();
        }}
    }}

    return JSON.stringify({{ok: true, filledCount: Object.keys(filled).length, errors, submitted}});
}})()
"""

    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, args=['--no-sandbox'])
        context = await browser.new_context(storage_state=args.state)
        page = await context.new_page()
        page.set_default_timeout(30000)

        print(f'[nav] goto {args.url}', flush=True)
        await page.goto(args.url, wait_until='domcontentloaded', timeout=30000)
        await page.wait_for_timeout(3000)

        if 'login' in page.url or 'passport' in page.url:
            print('[auth] 需要登录，请在浏览器中登录...')
            for _ in range(30):
                await page.wait_for_timeout(5000)
                if 'course/' in page.url:
                    print('[auth] 登录成功')
                    break
            else:
                print('[auth] 登录失败')
                sys.exit(1)

        print('[fill] 注入填写脚本...', flush=True)
        result = await page.evaluate(js)
        result = json.loads(result)
        print('[result]', json.dumps(result, ensure_ascii=False, indent=2))

        if args.submit:
            await page.wait_for_timeout(3000)
            final_text = await page.evaluate('''() => {
                const outer = document.querySelector("#task-content-iframe");
                return outer?.contentDocument?.body?.innerText?.slice(0, 400) || "";
            }''')
            print('[final]', final_text)

        await page.screenshot(path='./assessment_result.png')
        print('[done] screenshot saved to ./assessment_result.png')
        await context.close()
        await browser.close()


if __name__ == '__main__':
    asyncio.run(main())
