# birding-handbook

## 项目概述
从鸟种 Excel/CSV 列表生成自包含 HTML 观鸟手册的 skill。

## 文件结构
```
birding-handbook/
├── SKILL.md              # 主指令文件
├── scripts/
│   ├── fetch_photos.py   # 懂鸟网照片获取（Playwright + Pillow + base64）
│   └── build_html.py     # HTML 组装（模板占位符替换）
├── references/
│   └── template.html     # HTML 模板（CSS+JS+占位符）
└── evals/
    └── evals.json        # 测试用例
```

## 关键设计决策
- 照片来源：懂鸟网（dongniao.net），Playwright 无头浏览器自动获取
- 卡片布局：左右两栏（图片左，文字右）
- 相似种策略：只把野外真正容易认错的归为一组，有明显差异的不定性为混淆鸟种
- 相似种交互：卡片内 `<details>` 展开/收起 + 底部独立对比章节
- 离线支持：图片 base64 嵌入，完全离线可用

## 数据格式
- `species_data.json`：鸟种列表，含 zh/en/latin/order/family/count/features（外观+习性）
- `similar_groups.json`：相似种分组，含 title/species/analysis/diffs
- `photos.json`：鸟种名 → base64 data URI 映射

## 测试版原型
- 位于 `D:/workbuddy/`，10 种啄木鸟，196KB
- 已验证完整流程：懂鸟网照片获取 → 数据生成 → HTML 组装

## 环境要求
- Python 3.x + openpyxl + Pillow + playwright
- Windows 下需 `PYTHONIOENCODING=utf-8`

## Playwright 爬虫性能优化经验

**问题：** 原脚本在 dongniao.net taxonomy.html（33815个链接）上用 `query_selector_all('a')` 遍历找鸟种链接，每次9秒；`page.goto` 默认 `wait_until='load'` 等所有资源加载，大页面容易超时。

**关键优化：**
1. 用 `page.evaluate()` 在浏览器端 JS 一次性提取所有链接返回字典（0.6秒 vs 9秒）
2. taxonomy 页面 `page.goto(url, wait_until='domcontentloaded')`，只等 HTML 解析完成
3. 鸟种详情页同理用 `domcontentloaded`，图片 URL 提取也用 JS `evaluate`
4. Windows 后台运行需 `PYTHONIOENCODING=utf-8`，不要用 `sys.stdout = TextIOWrapper(...)` 替换（会导致后台任务输出为空）

**Why：** `query_selector_all` 返回 Playwright ElementHandle 列表，后续每次 `.inner_text()` / `.get_attribute()` 都是跨进程调用，33815次累计极慢。`page.evaluate()` 在浏览器 JS 引擎内完成所有操作，只一次跨进程返回结果。

**How to apply：** 需要从大页面提取结构化数据时，优先用 `page.evaluate()` 执行 JS，避免 Playwright 逐元素 API 调用。

## 已知问题与修复记录

### [2026-04-25] 底部对比章节重复显示
**问题：** `build_similar_groups()` 生成了两个 `swipe-track`，导致每只鸟出现两次
**原因：** 旧版复制 slides 代码重复
**解决：** 删除重复的 `swipe-track`

### [2026-04-25] 底部对比内容溢出
**问题：** 桌面端 `overflow: visible` 导致 slide 溢出页面
**原因：** 桌面端 CSS 未设置 `flex-wrap`，slide 仍为 `min-width: 100%`
**解决：** 桌面端 media query 中添加 `flex-wrap: wrap` + slide 固定宽度 `calc(50% - 12px)`

### [2026-04-25] CSS 多余闭合花括号
**问题：** `.card-img-v` 后有多余 `}`，导致后续 CSS 解析异常
**原因：** 多次编辑遗留
**解决：** 删除多余 `}`，同时去重 `.swipe-track.dragging` 和桌面端媒体查询

## 脚本参数
### fetch_photos.py
- `--species` species_data.json（读取鸟种列表）
- `--output` photos.json（输出照片数据）

### build_html.py
- `--data-dir` ./（数据目录，含 species_data.json、photos.json、similar_groups.json）
- `--template` template.html
- `--output` 输出文件路径
- `--title` 手册标题（默认"观鸟手册"）
- `--footer` 页脚文字
- `--storage-key` localStorage 键名
- `--locations` locations.json（多地点配置文件，JSON 数组）
  - 每项含：title, footer, storage_key, data_dir
  - 使用 `--locations` 时，`--data-dir` 可省略
  - 照片自动去重（同名鸟种只存一份 base64）
  - 各地点已见/目标状态独立持久化