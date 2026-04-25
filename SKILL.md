---
name: birding-handbook
description: >
  从鸟种 Excel/CSV 列表生成自包含 HTML 观鸟手册，包含照片、识别特征、相似种对比、
  勾选已见功能。当用户提到"观鸟手册""鸟种手册""野外图鉴""birding guide""field guide"、
  "鸟类识别指南""鸟种图鉴"，或提供了鸟种列表（Excel/CSV）想要生成识别手册时，
  务必使用此 skill。
---

# 观鸟手册制作 Skill

从鸟种 Excel/CSV 列表生成自包含 HTML 观鸟手册。手册包含鸟种照片、识别特征、相似种对比、
搜索筛选、按科导航、已见勾选等功能，完全离线可用。

## 环境要求

- Python 3.x，已安装 `openpyxl`、`Pillow`、`playwright`
- Windows 环境下运行 Python 脚本需加 `PYTHONUTF8=1` 环境变量
- 所有脚本位于 `scripts/` 目录，模板位于 `references/template.html`

## 工作流程

### Step 1: 读取 Excel 文件

用 `openpyxl` 解析用户提供的 Excel 鸟种记录。

**Excel 列名兼容（自动检测）：**

| 必填列 | 可能的列名 |
|--------|-----------|
| 中文名 | 中文名、鸟种、名称、species |
| 英文名 | 英文名、English Name、en |
| 拉丁学名 | 拉丁学名、学名、Latin Name、latin |
| 目 | 目、Order |
| 科 | 科、Family |

| 可选列 | 说明 |
|--------|------|
| 记录次数 | 出现次数、count、频率，缺失则填 0 |

**输出 `species_list.json`（标准 schema）：**
```json
[
  {
    "zh": "中文名",
    "en": "English Name",
    "latin": "Latin name",
    "order": "目名",
    "family": "科名",
    "count": 138
  }
]
```

解析完成后向用户展示摘要：总种数、科数、地点名称（让用户确认）。

### Step 2: 生成物种描述 + 确定相似种分组

用你的鸟类学知识为每个鸟种生成识别特征，并判断易混淆鸟种。

**按科分批处理**（每批 6-15 种），防止 context 溢出。每批处理完后增量保存。

**物种描述规则：**
- 每个鸟种只生成两个字段：`外观`（体型、羽色、外形）和 `习性`（行为、生境、鸣声）
- 描述简洁实用，面向野外识别
- 不生成"辨析"字段（辨析只在相似种对比中展示）

**相似种分组规则：**
- 只把野外真正容易认错的鸟种归为一组
- 有明显差异的鸟种不应定性为混淆鸟种——外形独特的不需要相似种对比
- 每组 2-5 种
- **组内所有鸟种必须存在于 Excel 列表中**，不要凭空添加不存在的鸟种
- 为每组生成整体辨析要点 `analysis` 和每种鸟的个体差异 `diffs`

**输出 `species_data.json`（在 species_list 基础上追加 features）：**
```json
[
  {
    "zh": "中文名",
    "en": "English Name",
    "latin": "Latin name",
    "order": "目名",
    "family": "科名",
    "count": 138,
    "features": {
      "外观": "体型15cm，上体黑色具白色横斑...",
      "习性": "栖息于阔叶林和混交林..."
    }
  }
]
```

**输出 `similar_groups.json`：**
```json
[
  {
    "title": "小型啄木鸟辨识",
    "species": ["赤胸啄木鸟", "星头啄木鸟"],
    "analysis": "两种体型相近的小型啄木鸟，核心区别在于...",
    "diffs": {
      "赤胸啄木鸟": "下胸至腹部浓栗红色，雄鸟头顶红色",
      "星头啄木鸟": "腹部白色带褐色纵纹，头顶灰黑色"
    }
  }
]
```

没有相似种的鸟种不强制分组。如果整个列表中没有易混淆鸟种，`similar_groups.json` 可以为空数组 `[]`。

### Step 3: 获取鸟种照片

运行 `scripts/fetch_photos.py` 从懂鸟网（dongniao.net）获取照片。

```bash
cd <工作目录>
PYTHONIOENCODING=utf-8 python <skill_path>/scripts/fetch_photos.py \
  --species species_data.json \
  --output photos.json
```

脚本会：
1. 用 Playwright 无头浏览器加载懂鸟网分类索引页（`domcontentloaded`，不等全部资源）
2. 用 `page.evaluate()` 在浏览器端一次性提取全部链接，构建鸟名→URL映射字典
3. 对每个鸟种，从映射字典查找 URL，打开新标签页，用 JS 提取第一张 qualifying 图片
4. 下载 → Pillow 压缩（max width 400px, quality 70, JPEG）→ base64
5. 断点续传：如果 `photos.json` 已存在，跳过已获取的物种
6. 失败重试：指数退避，最多 3 次
7. 限速：每只鸟间隔 0.3 秒
8. 每 10 只鸟保存一次 JSON（减少 IO）

**重要：** 必须使用 `PYTHONIOENCODING=utf-8` 环境变量，不要用 `PYTHONUTF8=1`。

获取不到照片的鸟种会在 JSON 中对应 `null`，手册中显示"暂无照片"占位符。

### Step 4: 组装 HTML

运行 `scripts/build_html.py` 组装最终 HTML 文件。

#### 单地点构建

```bash
cd <工作目录>
PYTHONIOENCODING=utf-8 python <skill_path>/scripts/build_html.py \
  --data-dir . \
  --template <skill_path>/references/template.html \
  --output "瓦屋山观鸟手册.html" \
  --title "瓦屋山观鸟手册" \
  --footer "瓦屋山观鸟手册 · 数据来源：中国观鸟记录中心" \
  --storage-key "wawu_seen"
```

#### 多地点构建（可选）

如果用户要制作多地点合并手册（一个 HTML 文件，标签页切换多个地点），先创建 `locations.json`：

```json
[
  {
    "title": "瓦屋山观鸟手册",
    "footer": "瓦屋山观鸟手册 · 数据来源：中国观鸟记录中心",
    "storage_key": "wawu_seen",
    "data_dir": "./wawushan_data"
  },
  {
    "title": "北麂岛观鸟手册",
    "footer": "北麂岛观鸟手册 · 2025观鸟比赛",
    "storage_key": "beiji_seen",
    "data_dir": "./beiji_data"
  }
]
```

每个地点的 `data_dir` 下必须有 `species_data.json`、`photos.json`、`similar_groups.json`。照片获取（Step 3）对每个地点分别执行。

```bash
cd <工作目录>
PYTHONIOENCODING=utf-8 python <skill_path>/scripts/build_html.py \
  --template <skill_path>/references/template.html \
  --output "观鸟手册合集.html" \
  --title "观鸟手册" \
  --locations locations.json
```

照片自动去重（同名鸟种只存一份 base64），各地点的已见/目标状态独立持久化。

脚本会读取 JSON 文件 + 模板，替换占位符，输出自包含 HTML。

### Step 5: 报告结果

向用户报告：
- 输出文件路径和大小
- 鸟种总数、科数
- 照片获取成功率（成功/总数）
- 如果有获取失败的鸟种，列出名称

## 手册交互功能

- **搜索筛选**：实时搜索中/英/拉丁学名
- **按科导航**：横向滚动标签筛选，含"目标"标签可只显示目标鸟种
- **已见勾选**：卡片左侧勾选框，localStorage 持久化
- **目标鸟种**：卡片左上角星标按钮（☆/★），标记为目标的卡片有棕橙色左边框，统计栏显示目标数及已见数，独立 localStorage 持久化

## 质量检查清单

生成 HTML 后，确认以下内容：

- [ ] 所有鸟种都已包含（与 Excel 对比）
- [ ] 照片覆盖率 > 80%（至少大多数鸟种有照片）
- [ ] 文件大小合理（预期 < 15MB）
- [ ] 提示用户在手机浏览器中打开验证布局
- [ ] 提示用户测试勾选功能（刷新后保留）