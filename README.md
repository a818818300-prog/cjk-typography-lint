# cjk-typography-lint

中文技术文档的排版检查器。找出「看着别扭但说不出哪不对」的地方，并自动修掉其中唯一能机械修的那类：中英文之间的空格。

```
我们用了Python和vLLM做推理,速度提升3倍.但显存不够...
```

改成：

```
我们用了 Python 和 vLLM 做推理，速度提升 3 倍。但显存不够…
```

## 安装

```bash
git clone https://github.com/<your-name>/cjk-typography-lint.git ~/.workbuddy-ai/skills/cjk-typography-lint
```

零依赖，Python 3.8+ 标准库即可。

## 用法

```bash
# 只报不改
python scripts/typography_lint.py docs/

# 自动修中英间距（只修 T001）
python scripts/typography_lint.py docs/ --fix

# 指定扩展名
python scripts/typography_lint.py docs/ --ext .md,.txt

# 机器可读
python scripts/typography_lint.py docs/ --json
```

退出码：`0` 无问题，`1` 存在问题，`2` 参数问题。

## 规则

| 规则 | 问题 | 可自动修 |
|---|---|---|
| T001 | 汉字与字母/数字之间缺空格 | 是 |
| T002 | 中文语境里用半角标点 | 否 |
| T003 | 英文/数字后接全角标点 | 否 |
| T004 | 标点重复（`！！` `？？`） | 否 |
| T005 | 省略号写成 `...` | 否 |
| T006 | 破折号写成 `--` | 否 |

为什么只自动修 T001：它是纯机械替换，不改变语义。其余五条都要看上下文——`1,000` 里的逗号是对的，`--force` 里的连字符不能动，全角标点在引号内外的处理也不同。误改比漏报代价大得多。

## 不碰的地方

- 行内代码：`` `模型名GPT-4` `` 保持原样
- fenced code block：整段跳过
- 代码里的 URL 与路径

实现方式是按反引号切段，只对非代码片段做检查与替换。

## 输出

```
docs/guide.md:12:9  [T001] 汉字与字母/数字之间缺空格
    我们用了Python和vLLM做推理
docs/guide.md:12:19  [T002] 中文语境里用了半角标点
    和vLLM做推理,速度提升
————————————————————————————————————
文件 3 个，问题 27 处
分布: T001×21  T002×4  T004×2
```

## 设计取舍

- **宁可漏报，不可误改。** 排版工具一旦改错字，用户就不会再信任它第二次。
- **T001 对数字也加空格**（`3 倍`）。这是中英混排规范的通行做法；不接受就忽略 T001，只看其余五条。
- **只按行处理**，不跨行判断，避免把代码块边界搞错。

## License

MIT
