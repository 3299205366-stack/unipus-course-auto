# UMOOCs 刷课工具集

基于 Playwright + 上游 [unipus-course-assistant](https://github.com/Howltan-Neo/unipus-course-assistant) 的视频串播脚本，
实现 UMOOCs（moocs.unipus.cn）课程的视频自动完成、答题自动填写、登录态复用。

## 功能

| 能力 | 工具 |
|---|---|
| 视频串播（跨域 player iframe） | `bin/video_runner.py` |
| 登录态保存 / 复用 | `bin/save_state.py` |
| 作业 / 测验 / 期末考自动填写提交 | `bin/fill_assessment.py` |
| DOM 答题 helper | `scripts/assessment-dom.js` |

## 目录

```
bin/
  video_runner.py       # 主入口：注入 video user.js，串播全部视频
  save_state.py         # 首次登录时保存 cookie 到 storage_state
  fill_assessment.py    # 在 iframe 中填写答案并提交
scripts/
  assessment-dom.js     # 答题 helper（snapshot / fill / verify）
examples/
  course-8021-final-exam-answers.json  # 8021 期末考答案示例
  task-scope.example.json               # 任务分工配置示例
docs/
  workflow.md           # 完整工作流
  browser-agent.md      # Playwright 注入经验
  assessment.md         # 答题经验
```

## 快速开始

### 0. 依赖

```bash
python3 -m venv .browser-venv
.browser-venv/bin/pip install playwright
.browser-venv/bin/playwright install chromium
```

### 1. 保存登录态（首次）

```bash
python3 bin/save_state.py \
  --url https://moocs.unipus.cn/my/course/8021 \
  --output ./unipus_state.json
```

会弹出 Chromium，你手动登录 SSO，登录后回到终端按回车。

### 2. 视频串播

```bash
# 从上游仓库拿 video user.js（8021 专用，其他课程需改 VIDEO_IDS）
cp ~/.workbuddy/skills/unipus-course-assistant/assets/unipus-8021-video.user.js ./

python3 bin/video_runner.py \
  --user-js ./unipus-8021-video.user.js \
  --course-url https://moocs.unipus.cn/my/course/8021 \
  --state ./unipus_state.json \
  --monitor 7200
```

脚本会自动：
- 读取目录中未完成的视频
- 逐个导航到视频任务页
- 通过 `context.add_init_script()` 把 user.js 注入到跨域 player iframe
- 在 player 中执行「末尾三秒」跳转或 16× 完整播放
- 服务器确认后自动串播到下一个
- 监控面板直到「全部视频已完成」

### 3. 作业 / 测验 / 期末考

```bash
# 准备答案 JSON（见 examples/course-8021-final-exam-answers.json）
python3 bin/fill_assessment.py \
  --state ./unipus_state.json \
  --url https://moocs.unipus.cn/course/8021/task/601695/show \
  --answers ./exam_answers.json \
  --submit
```

## 答案 JSON 格式

```json
{
  "url": "https://moocs.unipus.cn/testpaper/21069004/show",
  "title": "《英语语法与写作》期末考",
  "answers": {
    "question1622693": { "kind": "choice", "values": ["1"] },
    "question1622713": { "kind": "text",   "values": ["which was"] },
    "question1623153": { "kind": "text",   "values": ["was mentioned"] }
  }
}
```

- `choice`：判断题/单选题，`values` 是 radio 的 value（通常 "1"/"0" 或选项字母）
- `text`：填空，`values` 长度必须等于该题 input/textarea 数量

## 注意事项

- 上游 video user.js 里的 `VIDEO_IDS` 是硬编码的 45 个视频 ID（8021 专用），其他课程需要改
- 播放器可能限制倍速为 1×，脚本会自动 fallback 到「末尾三秒」模式
- 期末考通常只允许一次提交，提交前请确认答案 JSON 无误
- `unipus_state.json` 含 cookie，不要提交到 git
