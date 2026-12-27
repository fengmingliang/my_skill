# 数据 schema

```json
{
  "meta": {
    "brand": "NIO",
    "model": "全新 ET5T",
    "model_prefix": "全新",
    "tagline": ["中大型", "纯电", "旅行车"],
    "headline": "一图看懂",
    "subhead": "全版本 配置差异",
    "hero_image": "assets/et5t/hero.png",
    "hero_color": "苍穹金",
    "hero_color_overlay": false,
    "hero_is_new": true,
    "note": "102kWh 电池租用月费：1128 元",
    "footer": "信息源自蔚来官网及官方配置表，仅供参考",
    "as_of": "2026-12-19"
  },
  "dimensions": {"length": 5060, "width": 1996, "height": 1505, "wheelbase": 3050},
  "colors": [{"name": "云白色", "hex": "#EFEFEA", "thumb": "assets/et5t/cloud-white.png", "is_new": false}],
  "versions": [
    {
      "name": "后驱 长续航豪华版",
      "price": 27.88,
      "price_label": "整车购买版",
      "baas": 17.08,
      "baas_label": "电池租用版",
      "blocks": [
        {"kind": "core", "lines": ["CLTC 纯电续航 805 km", {"text": "前排双零重力座椅", "tag": "赠送"}]}
      ]
    }
  ],
  "sources": [{"name": "蔚来官网新闻稿", "url": "https://www.nio.cn/news/20261219001"}],
  "pending": ["待官方勘误的口径"]
}
```

## 字段说明

| 字段 | 必填 | 说明 |
|---|---|---|
| `meta.brand` | 是 | 品牌大写英文，如 NIO、AITO |
| `meta.model` | 是 | 完整车型名，含"全新"等前缀 |
| `meta.model_prefix` | 否 | 默认"全新"，会以小字夹在品牌与车型之间 |
| `meta.tagline` | 是 | 2–3 个定位词，如 `["中大型","纯电","旅行车"]` |
| `meta.headline` | 否 | 默认"一图看懂" |
| `meta.subhead` | 否 | 默认"全版本 配置差异" |
| `meta.hero_image` | 否 | 主车图，路径相对 JSON 文件或其上一级（技能根） |
| `meta.hero_color` | 否 | 主车图对应的车身颜色名 |
| `meta.hero_color_overlay` | 否 | 默认 `true`；主图本身已印车名时设 `false`，避免重复 |
| `meta.note` | 否 | 车色区下方一行备注，如电池月租 |
| `meta.footer` | 是 | 页脚口径说明，不写来源链接 |
| `dimensions` | 是 | 四个键：length / width / height / wheelbase，单位 mm |
| `colors` | 否 | 每项 `name`、`hex`、`thumb`（可省，省了用色点）、`is_new` |
| `versions` | 是 | 2–4 个版型，按价格从低到高排列（从左到右） |
| `versions[].price` / `baas` | 是 / 否 | 整车价、租电价，单位万元，只填数字，如 `27.88` |
| `versions[].blocks` | 是 | 见下 |

## blocks 四类

| kind | 用途 | 什么时候出现 |
|---|---|---|
| `exclusive` | 专属套装、特别版外观内饰件 | 只有顶配/特别版有 |
| `drive` | 驱动形式、功率、零百、地形模式、智驾硬件 | 比入门版强时才有；入门版不写空段 |
| `core` | 续航、平台、电池、悬架、轮圈、卡钳、前备舱 | 每个版型都有 |
| `comfort` | 灯光、门、天窗、音响、屏幕、芯片、座椅 | 每个版型都有 |

`lines` 每项可以是字符串，也可以是 `{"text": "...", "tag": "赠送"}`；`tag` 会渲染成橙色角标。

## 填写规则

1. 版型按价格升序，左低右高；价格相同的版型（如四驱双版本）按官方顺序。
2. 全系一致的项目在每个版型里都写一遍——这张图是"单卡可读"，不做跨卡引用。
3. 差异项写进 `drive`，同一项不要在 `core` 里重复。
4. `pending` 用于记录官方口径冲突或仅见于传播物料的配置，渲染不显示，交付时必须口头说明。
5. 图片来源：官方新闻稿配置图、官网车型页；禁止用他人二次加工的图。
