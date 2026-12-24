# Econ, Finance & Management Top Journal Daily Digest

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-green.svg)
![Zero Dependencies](https://img.shields.io/badge/Dependencies-Stdlib%20Only-brightgreen.svg)

每天自动追踪英文经济学 **Top 5**、各方向 **Field Top**、金融学 **Top 3**、管理学顶刊（MS / OS / AMJ / SMJ / ASQ 等）以及 **NBER Working Papers** 最新论文，排版成美观的 HTML 邮件（含标题、作者、期刊、摘要、直达链接），定时推送到你的邮箱。

> **零第三方依赖 · 零 AI 额度消耗 · 无需自建服务器（支持 GitHub Actions 免费云端每日运行）**

---

## 收录期刊清单（62 本顶刊 + NBER，可在 `config/journals.json` 自由增删）

| 分类 | 数量 | 代表期刊 |
| --- | :---: | --- |
| **Econ Top 5** | 5 | AER, Econometrica, JPE, QJE, REStud |
| **Econ General & Review** | 8 | REStat, JEEA, AER: Insights, JEL, JEP, EJ, IER, EER |
| **Econ Field Top** | 27 | AEJ (Applied/Macro/Micro/Policy), JPE Micro/Macro, JoE, QE, JBES, JME, RED, JET, TE, GEB, RAND, JPubE, JOLE, JHR, JDE, JIE, JUE, JHE, JEEM, JLE, JEG, JEH, ExpEcon |
| **Finance Top 3** | 3 | JF, JFE, RFS |
| **Management Top** | 19 | MS, OS, AMJ, AMR, SMJ, ASQ, OR, ISR, MISQ, JAP, OBHDP, JOM, JIBS, MktSci, JM, JMR, JCR, MSOM, POM |
| **Working Papers** | RSS | NBER Working Papers (`https://back.nber.org/rss/new.xml`) |

> 说明：Elsevier、UChicago Press 与 AOM 的部分新论文在刚上线时未向 Crossref 公开摘要。程序内置 OpenAlex / Semantic Scholar 自动补全逻辑；若摘要尚未被公开库收录，邮件中仍会推送标题、作者与原文直达链接。

---

## 方式一：GitHub Actions 免费云端运行（推荐，不用开电脑）

### 1. 创建仓库并上传代码（二选一）
- **不会用 Git（最简单网页拖拽）**：
  1. 在 GitHub 点击右上角 **`+` → `New repository`**，创建一个仓库（如 `econ-mgmt-paper-digest`）。
  2. 点击 **`uploading an existing file`**，把本项目里的**所有文件和文件夹**拖进去并点 **`Commit changes`**。
     *(注意：不要上传 `.env` 文件！本开源包本身不含 `.env` 与任何个人隐私。)*
- **用一键脚本上传**：
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts\upload_to_github.ps1 -RepoUrl "https://github.com/你的用户名/econ-mgmt-paper-digest.git"
  ```

### 2. 配置 3 个 GitHub Secrets
打开仓库页面 → **`Settings`** → **`Secrets and variables`** → **`Actions`** → **`New repository secret`**：

| Name | Secret 内容 |
| --- | --- |
| `RECIPIENT_EMAIL` | 你的收件邮箱 |
| `SMTP_USER` | 你的发件邮箱（如 Gmail） |
| `SMTP_PASSWORD` | 16 位 Gmail 应用专用密码（[点击获取](https://myaccount.google.com/apppasswords)）或 QQ/163 SMTP 授权码 |

*(可选 Secrets)*：
- `SMTP_HOST` / `SMTP_PORT`：默认 `smtp.gmail.com` / `465`（如使用 QQ 邮箱填 `smtp.qq.com` / `465`）。
- `OPENALEX_API_KEY`：前往 [OpenAlex](https://openalex.org/settings/api) 申请免费 Key，提高摘要补全率。

### 3. 启用定时运行并立刻测试
打开仓库 **`Actions`** 标签页 → 选择 **`Daily Econ & Management Paper Digest`** → 点击 **`Run workflow`** 即可立即发送测试邮件！此后每天 **北京时间 08:00**（UTC 00:00）自动推送，并自动提交 `data/seen_papers.json` 去重。

---

## 方式二：本地 Windows 电脑运行

1. 确认已安装 Python 3.10+（未安装可运行 `winget install Python.Python.3.12`）。
2. 复制 `.env.example` 为 `.env` 并填写 `RECIPIENT_EMAIL`、`SMTP_USER`、`SMTP_PASSWORD`。
3. 试运行预览（不发邮件，生成 `output/latest_digest.html`）：
   ```powershell
   python src/main.py --days 3 --dry-run
   ```
4. 正式发送：
   ```powershell
   python src/main.py --days 3
   ```
5. 注册每日 08:00 定时任务：
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\install_windows_task.ps1 -Time "08:00"
   ```

---

## 项目结构

```text
├── .github/workflows/daily_digest.yml  # GitHub Actions 每日定时工作流
├── config/journals.json                # 62 本顶刊 ISSN + NBER RSS 配置
├── data/seen_papers.json               # 自动去重状态（90 天滚动清理）
├── scripts/
│   ├── install_windows_task.ps1        # Windows 定时任务安装脚本
│   ├── run_daily.ps1                   # Windows 定时任务入口
│   └── upload_to_github.ps1            # 一键上传到 GitHub 脚本
├── src/
│   ├── fetcher.py                      # Crossref 批量抓取 + NBER RSS + 摘要补全
│   ├── formatter.py                    # HTML / 纯文本邮件模板
│   ├── mailer.py                       # SMTP 发信（SSL 465 / STARTTLS 587）
│   ├── main.py                         # 主入口
│   ├── models.py                       # 数据结构
│   └── storage.py                      # 去重存储
├── .env.example                        # 配置模板（不含任何真实密码）
└── LICENSE                             # MIT 开源协议
```

## License

[MIT](LICENSE)
