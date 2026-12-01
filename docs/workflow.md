# 完整工作流

UMOOCs 课程自动完成的标准流程。

## 前置

- Python 3.10+
- playwright + chromium
- 上游仓库 [unipus-course-assistant](https://github.com/Howltan-Neo/unipus-course-assistant) 的 video user.js（或其他课程的 user.js）

## 步骤

### 1. 首次登录 + 保存 cookie

```bash
python3 bin/save_state.py \
  --url https://moocs.unipus.cn/my/course/<COURSE_ID> \
  --output ./unipus_state.json
```

- 弹出 Chromium，手动走 SSO 登录
- 登录后回到终端按回车
- 保存的 JSON 包含 cookie + localStorage，后续可复用

### 2. 视频串播

```bash
python3 bin/video_runner.py \
  --user-js ./unipus-<ID>-video.user.js \
  --course-url https://moocs.unipus.cn/my/course/<COURSE_ID> \
  --state ./unipus_state.json \
  --monitor 7200
```

**关键原理**：

- 视频播放器在跨域 iframe（`service-cdn.qiqiuyun.net/js-sdk/video-player/*/player.html`）中
- 顶层页面 JS 无法直接访问跨域 iframe DOM
- `context.add_init_script(script)` 会在**所有 frame 的所有新文档**加载时执行
- user.js 内部通过 `postMessage` 握手协议在 course-origin 和 player-origin 之间通信
- 顶层脚本读取目录、自动导航到未完成视频
- player 脚本在 iframe 内执行「末尾三秒」跳转或 16× 完整播放
- 服务器确认后自动串播下一个

**常见报错**：

- `Execution context was destroyed` → 导航导致，脚本已内置重试
- 面板一直「等待播放器正常播放」→ 通常是 iframe 内 user.js 没注入成功，确认用了 `add_init_script` 而不是顶层 `eval`

### 3. 答题 / 测验 / 期末考

先读取题目结构（可选，用于生成答案）：

```python
# 在浏览器中执行
outer = document.querySelector('#task-content-iframe')
doc = outer.contentDocument
questions = doc.querySelectorAll('[id^="question"]')
# 每题：id, fields[type, value, data-type]
```

准备答案 JSON（见 `examples/`）：

```json
{
  "url": "https://moocs.unipus.cn/testpaper/<ID>/show",
  "title": "考试标题",
  "answers": {
    "question<qid>": { "kind": "choice", "values": ["1"] },
    "question<qid>": { "kind": "text",   "values": ["答案"] }
  }
}
```

填写 + 提交：

```bash
python3 bin/fill_assessment.py \
  --state ./unipus_state.json \
  --url https://moocs.unipus.cn/course/<COURSE_ID>/task/<TASK_ID>/show \
  --answers ./exam_answers.json \
  --submit
```

### 4. 验证成绩

提交后页面会跳转到 `/homework/result/...` 或 `/testpaper/result/...`。
在浏览器中读取批阅结果：

```python
text = outer.contentDocument.body.innerText
# 找 "得分"、"答对"、"答错" 等关键词
```

## 分工配置

`task-scope.json` 控制哪些任务交给 AI：

```json
{
  "version": 1,
  "courseId": "8021",
  "homework": { "aiUnits": [1,2,...,15] },
  "unitQuiz":  { "aiUnits": [1,2,...,15] },
  "finalExam": "ai",
  "repairNativeNotifications": true
}
```

## 8021 课程参考

8021《英语语法与写作》共 45 个视频、15 份单元作业、15 份单元测验、1 份期末考。
期末考 36 题（20 判断 + 15 填空 + 10 完形），**仅一次机会**，提交前务必核对答案。
