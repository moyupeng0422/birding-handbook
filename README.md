# Birding Handbook 观鸟手册生成器

从 [中国观鸟记录中心](https://www.birdreport.cn) 导出的目标地区观鸟记录表格，生成自包含 HTML 观鸟手册。支持多地点标签页切换、照片自动抓取、相似种对比、已见勾选等功能。生成的 HTML 文件完全离线可用，适合手机浏览器使用。

## 功能特点

- **多地点支持** — 一个 HTML 文件包含多个地点，通过标签页切换，照片自动去重
- **照片自动抓取** — 从懂鸟网（dongniao.net）自动获取鸟种照片
- **相似种对比** — 易混淆鸟种的辨析要点，横向滑动对比卡片
- **搜索筛选** — 实时搜索中文名、英文名、拉丁学名
- **按科导航** — 横向滚动科标签快速定位
- **已见勾选** — 勾选已见鸟种，数据持久化到 localStorage
- **目标标记** — 星标目标鸟种，独立统计已见/目标数
- **完全离线** — 所有照片以 base64 内嵌，无需网络

## 文件结构

```
birding-handbook/
├── scripts/
│   ├── build_html.py      # HTML 构建脚本
│   └── fetch_photos.py    # 照片抓取脚本
├── references/
│   └── template.html      # HTML 模板
└── evals/
    └── evals.json         # 评估配置
```

## 环境要求

- Python 3.x
- 依赖：`openpyxl`、`Pillow`、`playwright`
- Windows 环境需使用 `PYTHONIOENCODING=utf-8` 环境变量

```bash
pip install openpyxl Pillow playwright
playwright install chromium
```

## 使用方法

### 1. 准备数据

从 [中国观鸟记录中心](https://www.birdreport.cn) 导出目标地区的观鸟记录表格（Excel/CSV），列名自动检测兼容：

| 必填列 | 可识别的列名 |
|--------|-------------|
| 中文名 | 中文名、鸟种、名称、species |
| 英文名 | 英文名、English Name、en |
| 拉丁学名 | 拉丁学名、学名、Latin Name、latin |
| 目 | 目、Order |
| 科 | 科、Family |

### 2. 生成物种数据

准备 `species_data.json`（含识别特征）和 `similar_groups.json`（相似种分组）。

### 3. 获取照片

```bash
PYTHONIOENCODING=utf-8 python scripts/fetch_photos.py \
  --species species_data.json \
  --output photos.json
```

### 4. 构建 HTML

**单地点：**

```bash
PYTHONIOENCODING=utf-8 python scripts/build_html.py \
  --data-dir . \
  --template references/template.html \
  --output "观鸟手册.html" \
  --title "XX观鸟手册" \
  --footer "XX观鸟手册 · 数据来源" \
  --storage-key "xx_seen"
```

**多地点：**

创建 `locations.json` 配置文件：

```json
[
  {
    "title": "瓦屋山观鸟手册",
    "footer": "瓦屋山观鸟手册 · 数据来源",
    "storage_key": "wawu_seen",
    "data_dir": "./wawushan_data"
  },
  {
    "title": "龙苍沟观鸟手册",
    "footer": "龙苍沟观鸟手册 · 数据来源",
    "storage_key": "lcg_seen",
    "data_dir": "./longcanggou_data"
  }
]
```

```bash
PYTHONIOENCODING=utf-8 python scripts/build_html.py \
  --template references/template.html \
  --output "观鸟手册合集.html" \
  --title "观鸟手册" \
  --locations locations.json
```

## 许可证

[GPLv3](LICENSE) — 修改后的版本必须以相同许可证开源，且需保留原作者署名。
