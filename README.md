# UMOOCs 课程自动完成工具

面向中国高校学生，针对 UMOOCs（moocs.unipus.cn，中国高校外语慕课平台）的刷课工具集。
基于 [上游 unipus-course-assistant](https://github.com/Howltan-Neo/unipus-course-assistant) 的视频脚本，
用 Playwright 实现视频自动串播、作业/测验/期末考自动填写提交、登录态复用。

## 功能

| 能力 | 工具 |
|---|---|
| 视频串播（跨域播放器） | `工具/视频串播.py` |
| 登录态保存 / 复用 | `工具/保存登录态.py` |
| 作业 / 测验 / 期末考自动填写提交 | `工具/填写答题.py` |
| 答题 DOM 助手 | `脚本/答题助手.js` |

## 目录

```
工具/
  视频串播.py          # 主入口：注入视频脚本，串播全部视频
  保存登录态.py        # 首次登录时保存 cookie 到 storage_state
  填写答题.py          # 在 iframe 中填写答案并提交
脚本/
  答题助手.js          # 答题 helper（snapshot / fill / verify）
示例/
  8021期末考答案.json   # 8021《英语语法与写作》期末考答案示例
  任务分工示例.json      # 任务分工配置示例
文档/
  工作流.md            # 完整工作流
  浏览器注入经验.md     # Playwright 注入跨域 iframe 经验
  答题经验.md          # 答题 DOM 结构与填写细节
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
python3 工具/保存登录态.py \
  --url https://moocs.unipus.cn/my/course/8021 \
  --输出 ./登录态.json
```

会弹出 Chromium，你手动登录 SSO，登录后回到终端按回车。

### 2. 视频串播

```bash
# 从上游仓库拿视频脚本（8021 专用，其他课程需改 VIDEO_IDS）
cp ~/.workbuddy/skills/unipus-course-assistant/assets/unipus-8021-video.user.js ./

python3 工具/视频串播.py \
  --视频脚本 ./unipus-8021-video.user.js \
  --课程地址 https://moocs.unipus.cn/my/course/8021 \
  --登录态 ./登录态.json \
  --监控 7200
```

脚本会自动：
- 读取目录中未完成的视频
- 逐个导航到视频任务页
- 通过 `context.add_init_script()` 把视频脚本注入到跨域播放器 iframe
- 在播放器中执行「末尾三秒」跳转或 16× 完整播放
- 服务器确认后自动串播到下一个
- 监控面板直到「全部视频已完成」

### 3. 作业 / 测验 / 期末考

```bash
# 准备答案 JSON（参考 示例/8021期末考答案.json）
python3 工具/填写答题.py \
  --登录态 ./登录态.json \
  --地址 https://moocs.unipus.cn/course/8021/task/601695/show \
  --答案 ./答案.json \
  --提交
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

- 上游视频脚本里的 `VIDEO_IDS` 是硬编码的 45 个视频 ID（8021 专用），其他课程需要改
- 播放器可能限制倍速为 1×，脚本会自动 fallback 到「末尾三秒」模式
- 期末考通常只允许一次提交，提交前请人工核对答案
- `登录态.json` 含 cookie，**不要提交到 git**
