# biolmz.cn · 个人网站

个人主页、在线工具与学习资料集合，纯静态站点，通过 GitHub Pages 托管在 [biolmz.cn](https://biolmz.cn)。

无构建步骤、无后端：所有页面直接以 HTML/CSS/JS 发布，资料文件存放在腾讯云 COS，由 GitHub Actions 定时生成清单。

## 目录结构

```text
.
├── index.html              # 个人主页（站点入口）
├── download.html           # 资料下载中心（PWA，读取 files.json）
├── offline.html            # Service Worker 离线页
├── 404.html                # 404 + 旧地址自动跳转
├── manifest.json           # PWA 配置
├── sw.js                   # Service Worker（缓存策略）
├── files.json              # 资料清单，由 CI 自动生成，勿手改
├── favicon.ico
├── icons/                  # PWA / favicon 图标（由脚本生成）
│
├── nav/                    # 网址导航（全站工具入口）
├── apps/                   # 各类独立应用
│   ├── tools/              # 单文件小工具（换算器、二维码、哈希等）
│   ├── beer/               # 啤酒工艺计算器
│   ├── countdown/          # 倒计时
│   ├── pdf-tools/          # PDF 工具箱
│   ├── mdide/              # Markdown + Python 在线 IDE
│   ├── linux/              # 浏览器内 TinyCore Linux
│   └── mirror/             # 软件镜像下载页
│
├── study/                  # 学习笔记
│   ├── bio/                # 生物信息学
│   ├── en/                 # 英语
│   ├── math/               # 数学竞赛
│   ├── files/              # 资料 PDF / ZIP
│   └── info/               # 教程 HTML 版
│
├── blog/                   # 博客（posts.json 配置文章列表）
├── projects/               # 独立项目展示
│   ├── bgs/                # 麦粕新生（啤酒糟发酵饲料）
│   └── bsg-web/            # 麦糟奇旅（麦糟饼干科普）
│
├── private/                # 不进入主导航的页面
│   ├── login/              # 临时资料分享链接（noindex）
│   ├── lmz/                # 旧版个人导航
│   └── love/               # 个人页面
│
├── scripts/                # 维护脚本
│   ├── gen_list.py         # 扫描 COS 生成 files.json
│   ├── make_icons.py       # 由 1024 源图生成全套图标
│   └── requirements.txt
│
├── .github/workflows/      # CI：定时更新 files.json
├── CNAME                   # 自定义域名
└── .nojekyll               # 关闭 Jekyll，按原样发布
```

## 页面一览

| 地址 | 说明 |
| --- | --- |
| `/` | 个人主页 |
| `/download.html` | 资料下载中心，数据来自 `files.json` |
| `/nav/` | 网址导航，站内工具的统一入口 |
| `/apps/pdf-tools/` | PDF 合并、拆分、OCR、格式转换等 |
| `/apps/mdide/` | 浏览器内 Markdown 编辑 + Python 运行（Pyodide） |
| `/apps/linux/` | 浏览器内 Linux 虚拟机（v86） |
| `/apps/countdown/` | 倒计时 / 考试倒计时 |
| `/apps/mirror/` | 软件镜像下载 |
| `/study/` | 学习笔记与资料 |
| `/blog/` | 博客 |
| `/projects/bgs/`、`/projects/bsg-web/` | 项目展示页 |

## 开发与本地预览

站点没有依赖和构建流程，任选一个静态服务器即可：

```bash
python -m http.server 8080
```

然后访问 <http://localhost:8080>。直接双击 HTML 也能看大部分页面，但 Service Worker、`fetch('files.json')` 等需要 HTTP 环境。

## 维护约定

- **根目录只放全站入口和配置**。新增页面按用途归入现有目录，不要继续在根目录新建文件夹。
- **新应用**放在 `apps/<name>/`，自带 `css/`、`js/`、`vendor/`，保持目录自包含。
- **内部链接使用相对路径**，不要写 `/apps/xxx` 这类根绝对路径，便于以后整体迁移。
- **新增工具后**，在 `nav/index.html` 的 `DATA` 数组里登记（名称、地址、图标字、描述）。
- **图标**：修改 `icons/` 时从 1024×1024 白底圆形源图重新生成，不要手工放不同尺寸：
  ```bash
  python scripts/make_icons.py 源图.png
  ```
- **`files.json` 由 CI 生成**，本地不要直接编辑；需要立即刷新时手动运行 `gen_list.py`。
- **大文件**（安装包、镜像、视频）放 COS，不要提交进仓库；`apps/linux/` 与 `apps/mdide/` 的运行资源是例外。
- `private/` 下的页面已加 `noindex`，但页面本身仍是公开可访问的，**不要放敏感信息**。

## 自动化

### 资料清单 `files.json`

`.github/workflows/update-files.yml` 每 6 小时运行一次 `scripts/gen_list.py`，扫描两个腾讯云 COS 存储桶，有变化才提交。需要仓库 Secrets：

- `COS_SECRET_ID`
- `COS_SECRET_KEY`

### Service Worker

`sw.js` 的缓存策略：

- 页面导航：网络优先，离线回退缓存或 `offline.html`
- `files.json`：网络优先，保证资料列表最新
- 其他静态资源：缓存优先 + 后台更新

修改站点文件后若需要让用户立即拿到新版本，递增 `sw.js` 里的 `CACHE_VERSION`。

## 旧地址兼容

目录已按职能重组过一次。GitHub Pages 不支持服务端重定向，因此由 `404.html` 中的脚本将旧路径自动跳到新路径，例如：

| 旧地址 | 新地址 |
| --- | --- |
| `/content/` | `/nav/` |
| `/content/单位换算器.html` | `/apps/tools/单位换算器.html` |
| `/pdf_tools/*` | `/apps/pdf-tools/*` |
| `/login/*` | `/private/login/*` |
| `/BGS/*` | `/projects/bgs/*` |

新增迁移规则时改 `404.html` 里的 `DIRS` 表即可。

## 部署

推送到 `main` 分支即由 GitHub Pages 自动发布（Settings → Pages → Deploy from a branch → `main` / root）。`CNAME` 指向 `biolmz.cn`，`.nojekyll` 确保文件原样输出。
