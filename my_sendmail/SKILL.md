---
name: my_sendmail
description: 通过已配置的 163 邮箱（fml927@163.com，SMTP smtp.163.com:465 SSL）发送邮件。当用户要求"发邮件""把内容/表格/报告发到我邮箱""定时把汇总发邮件""发送附件"或需要自动邮件通知时使用。支持纯文本、HTML 正文、多附件、多收件人；配置与发送脚本已缓存在本技能目录，直接调用 scripts/mailer.py 即可，无需再次向用户索要账号或授权码。内置发信前登录校验与结果记录：认证失效、网络异常等失败会明确报错并给出退出码，必须如实告知用户。默认收件人为用户本人 fml927@163.com。
---

# my_sendmail —— 163 邮箱自动发信

本技能封装了一台机器上已配置好的 163 邮箱 SMTP 发信能力。**账号、授权码与服务器配置已缓存在 `config/config.json`，直接发信即可，不要向用户重新询问授权码。**

## 环境与资源

- 发送脚本：`scripts/mailer.py`（Python 3 标准库，无第三方依赖）
- 配置：`config/config.json`（目录 700、文件 600；授权码经过简单混淆存储，仅本机当前用户可读）
- 健康记录：`config/health.json`（最近成功时间、连续失败次数、最近失败原因，由脚本自动维护）
- SMTP：`smtp.163.com:465`，SSL，账号 `fml927@163.com`
- 默认收件人：`fml927@163.com`（不传 `--to` 即发给自己）

## 默认规范（未特别说明时一律采用，无需每次告诉用户）

1. **字体**：全部邮件正文与落款统一使用**微软雅黑**（`font-family: 'Microsoft YaHei', '微软雅黑', 'PingFang SC', sans-serif`）。脚本已内置：`--text` 会自动生成带微软雅黑的 HTML 版本；`--html`/`--body-file` 若未写 `font-family` 会自动包裹；自己写 HTML 正文时也应指定微软雅黑。
2. **落款**：每封邮件末尾自动附加，脚本已内置（`config.json` 的 `signature` 字段可改）：
   ```
   冯明亮  00923997          ← 第一行加粗、字号 14px
   手机：13121730316
   Mail：fengmingliang@huawei.com
   常驻地址：北京.顺义
   时间：YYYY-MM-DD HH:MM    ← 取发送邮件当时时间（北京时间，精确到分钟）
   ```
3. 默认自动加落款和字体；只有用户明确说"不要落款"时才加 `--no-signature`；用户当次另行指定落款/字体时，以用户当次要求为准。

## 强制校验规则（必须遵守）

1. **发信前先校验**：每次调用 `send` / `test` 之前，先执行
   ```bash
   python3 /runtime/user_skills/my_sendmail/scripts/mailer.py check
   ```
   只做 SMTP 连接与登录校验，不发邮件。返回 `CHECK OK：SMTP 登录校验通过` 才继续发信；返回非 0 退出码时**停止发信**，按「失败必报」处理。
2. **看结果再回报**：只有脚本输出 `邮件已发送至：…（服务器已接收）` 且退出码为 0，才能对用户说"已发送"。禁止在未确认结果的情况下声称成功。
3. **失败必报（不得静默）**：脚本一旦失败，会打印带 `【发信失败｜必须告知用户】` 或 `【发信校验失败｜必须告知用户】` 的提示并返回非 0 退出码（见下表）。此时必须**立即**向用户说明：失败类型、原因、建议动作，**不得悄悄重试后不吭声，也不得隐瞒失败**。
4. **定时任务同样适用**：定时发信任务先跑 `check`，失败就把失败原因作为提醒发给用户（可在任务输出里直接告知），不要什么都不说。
5. **到期/失效主动提示**：`status` 会提示距上次成功发信的天数；若连续失败次数 ≥ 1 或最近结果为 fail，要主动提醒用户检查授权码。

## 退出码

| 退出码 | 含义 | 建议动作 |
|---|---|---|
| 0 | 成功 | 正常回报 |
| 10 | 认证失败：授权码过期/被重置，或 163 未开启 SMTP | 请用户到 163 邮箱重新开启 SMTP 并生成授权码，然后更新配置（见「重新初始化」） |
| 11 | 网络不通/超时（连不上 smtp.163.com:465） | 检查云主机网络后重试；连续出现告知用户 |
| 12 | 收件人被拒（地址错误/对方拒收） | 核对收件人地址 |
| 13 | 配置文件缺失/损坏 | 检查 config.json，必要时 init 重建 |
| 14 | 其他发送失败（含频率受限、附件不存在） | 把详细错误告诉用户，稍后重试 |

## 快速使用

```bash
SKILL=/runtime/user_skills/my_sendmail

# 0) 发信前校验（先跑这个）
python3 $SKILL/scripts/mailer.py check

# 1) 发一封纯文本邮件（不传 --to 则发给自己）
python3 $SKILL/scripts/mailer.py send --subject "标题" --text "正文内容"

# 2) 发 HTML 正文（便于表格、排版）
python3 $SKILL/scripts/mailer.py send --subject "每周维护汇总" --body-file report.html

# 3) 带附件、多个收件人
python3 $SKILL/scripts/mailer.py send \
  --to "a@163.com,b@qq.com" --subject "汇总表" --text "见附件" \
  --attach /path/report.xlsx --attach /path/cover.png

# 4) 指定发件人显示名
python3 $SKILL/scripts/mailer.py send --subject "提醒" --text "..." --from-name "家庭助手"

# 5) 查看配置与健康状态 / 发测试邮件
python3 $SKILL/scripts/mailer.py status
python3 $SKILL/scripts/mailer.py test
```

## 使用流程（agent 执行要点）

1. **确定内容**：主题、正文（纯文本或 HTML 文件）、收件人（缺省发给用户本人）、附件（先用绝对路径确认文件存在）。
2. **先校验**：执行 `check`，确认输出 `CHECK OK`。
3. **发信**：执行 `send ...`。
4. **核验**：退出码 0 且输出 `（服务器已接收）` 才算成功；非 0 时按退出码表把原因与建议如实告诉用户。
5. **回报用户**：简要告知发送结果（收件人、主题、时间）；失败时说明原因与下一步。不要把授权码写进正文或日志。

## 定时/自动化场景

- 与定时任务配合时，任务动作里先 `check` 再 `send`；任一步失败都要在任务输出里明确写出失败原因告知用户。
- 邮件内容来自表格/报告时，先用对应技能生成文件，再用 `--body-file` 转 HTML 正文，或用 `--attach` 附带原文件。
- 建议正文用 HTML，包含清晰的标题、时间与条目；到期提醒类邮件主题以 `【提醒】` 开头。

## 重新初始化（仅当账号或授权码变更时）

```bash
export SMTP_AUTH_CODE='新的授权码'   # 不要把授权码放在命令行参数或聊天里
python3 /runtime/user_skills/my_sendmail/scripts/mailer.py init --sender fml927@163.com --to fml927@163.com
unset SMTP_AUTH_CODE
python3 /runtime/user_skills/my_sendmail/scripts/mailer.py check   # 确认新授权码可用
```

## 注意事项

- 授权码等同于邮箱密码，不要出现在对外邮件正文、日志、截图中。
- 163 邮箱对发送频率有限制，不要批量群发。
- 收件人地址需完整合法；多个收件人用英文逗号分隔。