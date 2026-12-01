# 答题经验

## DOM 结构

UMOOCs 作业/测验/期末考都在 iframe 中渲染：

```
顶层 /course/8021/task/<ID>/show
  └─ #task-content-iframe → /course/8021/task/<ID>/activity_show
       └─ 题目 DOM（同源，可访问）
```

题目选择器：`[id^="question"]` 或 `.testpaper-question`
每题包含：
- `input[type=radio]`：判断题/单选题，`value` 为 "1"/"0" 或选项标识
- `input[type=text]` / `textarea`：填空题
- 标记按钮（不影响提交）

## 判断 vs 填空

通过 `input` 的 `data-type` 属性区分：

| data-type | 类型 |
|---|---|
| `determine` | 判断题（radio，正确/错误） |
| `fill` | 填空题（text） |

## 答案 JSON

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

- `choice.values` 长度 = 1（radio）或 N（checkbox，本场景未用到）
- `text.values` 长度必须等于该题 input/textarea 数量
- 完形填空每空是独立 question，各自填一个 value

## 填写方式

直接 DOM 操作：

```js
const row = doc.getElementById(qid);
if (kind === 'choice') {
    const target = row.querySelector(`input[type=radio][value="${value}"]`);
    target.checked = true;
    target.dispatchEvent(new Event('change', {bubbles: true}));
} else {
    row.querySelectorAll('input[type=text], textarea')
       .forEach((inp, i) => {
           inp.value = values[i];
           inp.dispatchEvent(new Event('input', {bubbles: true}));
           inp.dispatchEvent(new Event('change', {bubbles: true}));
       });
}
```

必须 dispatch `change` 事件，否则 Vue/React 组件可能不感知。

## 提交

```js
const btn = doc.querySelector('button, a');
// 文本包含「确认交卷」或「提交」
btn.click();
```

提交后页面跳转到 `/result/...`，可读取批阅结果。

## 期末考注意

- 通常**仅一次机会**，提交后无法重做
- 提交前在浏览器里人工核对答案
- 答案 JSON 中的 `url` 和 `title` 用于校验，必须与当前页面一致（防串题）

## 常见坑

1. **`url` 不匹配** → 提交后 URL 从 `/show` 变 `/result/...`，plan 校验失败
2. **DOM 结构变化** → 不同题型 `data-type` 不同，helper 要适配
3. **部分答案** → `assessment-dom.js` 要求覆盖所有行，需要改 `coveredRows` 逻辑
4. **iframe 重渲染** → 点击「开始做题」后 iframe 重新加载，要重新获取 `contentDocument`
