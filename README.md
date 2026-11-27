# 悦颜美学 · 美容馆小程序 V3

基于 V3 分层设计的微信小程序前端演示。实施范围、里程碑与验收记录见 [执行计划](docs/EXECUTION_PLAN.md)，图片来源见 [素材登记](docs/V3_ASSETS.md)。

前端使用 uni-app、Vue 3 和 TypeScript，以微信小程序为首发目标。FastAPI 负责业务接口。后续网页和 App 可以复用前端组件以及同一套账号和业务 API。

## 本地启动

需要 Node.js 22、npm、Python 3.12 或更新版本、uv 和微信开发者工具。以下命令分别在两个终端执行，起始目录均为仓库根目录。

**启动后端**

```sh
cd backend
uv sync --locked
uv run --locked uvicorn app.main:app --reload
```

访问 `http://127.0.0.1:8000/api/health`，应返回 `{"status":"ok"}`。接口文档位于 `http://127.0.0.1:8000/docs`。

**启动微信小程序构建**

```sh
cd frontend
npm ci
npm run dev:mp-weixin
```

在微信开发者工具中导入 `frontend/dist/dev/mp-weixin`。底部三个入口是「首页」「预约」「我的」。

- 从首页点项目图或「预约」都先打开项目详情，在详情页点「立即预约」预选该项目。预约 Tab 可查看美容顾问并从对应技师进入预约。
- 底栏「预约」直接打开到店表单。选择项目、日期和时段，演示登录返回时保留已选内容。
- 成功页的「查看我的订单」与「我的」入口打开同一列表。到店预约可改约或取消，交易订单可查看详情并再次预约。两类记录各自保存，按身份展示。
- 首页底部「开发检查」能设置空数据、下一次请求失败、时段约满与提交冲突。连接检查仍调用 FastAPI。

普通发布构建默认关闭演示。需要演示包时，在构建命令前设置 `VITE_ENABLE_DEMO=true`。门店试用包使用 `VITE_BOOKING_MODE=api`，读取真实项目、时段和本人预约。支付属于后续阶段。

本地开发默认访问 `http://127.0.0.1:8000`。若要修改地址，将 `frontend/.env.development.example` 复制为 `frontend/.env.development.local`，修改 `VITE_API_BASE_URL` 后重启前端构建。开发者工具中的 `127.0.0.1` 指向电脑，手机真机需要能访问后端的地址。发布构建时通过 `VITE_API_BASE_URL` 提供已配置为小程序合法请求域名的 HTTPS 后端地址。

V3 使用粉白、香槟金和深棕文字。首页可调整模块顺序、显隐和内容，结构见 `frontend/src/services/home-layout.ts`。普通用户的布局编辑器留到后续。

## 本地 PostgreSQL

首次连接检查只验证 FastAPI。后续开发预约等持久化功能时，用 Docker Compose 启动 PostgreSQL：

```sh
docker compose up -d db
docker compose ps
```

数据库只绑定到 `127.0.0.1:5432`。数据库名、用户名和本地开发密码见 `compose.yaml`。生产环境需要独立的数据库配置。

启动数据库后，在 `backend/` 下执行迁移：

```sh
export DATABASE_URL=postgresql+psycopg://beauty_studio:beauty_studio_dev@127.0.0.1:5432/beauty_studio
uv run --locked alembic upgrade head
uv run --locked alembic current
```

部署环境通过环境变量注入自己的 `DATABASE_URL`。应用启动与数据库迁移分开执行。

后台用服务端环境变量 `WECHAT_APP_ID` 和 `WECHAT_APP_SECRET` 验证小程序登录凭证。首位店主微信登录后，由项目管理员核验其 `GET /api/auth/me` 返回的内部账号 ID，并在 `backend/` 执行 `uv run --locked python -m app.bootstrap <user_id>` 建立默认门店和店主权限。

## 店主管理网站

先运行数据库迁移并启动 API。在 `manager/` 执行 `npm ci` 和 `npm run dev`，打开 Vite 提供的 `/manager/` 地址。网页生成登录码，店主或店员通过已登录的小程序确认。API 通过同源路径 `/api` 访问。

小程序通过 `VITE_BOOKING_MODE=api` 启用微信登录，并使用 `VITE_API_BASE_URL` 连接后端。默认门店标识是 `suyantang`，可通过 `VITE_STORE_SLUG` 配置。店主和店员在「我的」确认网页登录，已登录账号可在同处复制内部账号 ID。

部署时在 `manager/` 执行 `npm run build`，将服务端的 `MANAGER_DIST_DIR` 指向构建产物目录，FastAPI 会在 `/manager/` 提供网页。通过 HTTPS 访问。若本机 HTTP 环境拒绝 Secure Cookie，可仅在本地 API 进程设置 `MANAGER_COOKIE_INSECURE=true`。

独立 HTTPS 试用环境、微信体验包和真机验收步骤见 [试用环境手册](docs/TRIAL_RUNBOOK.md)。

## 提交前验证

```sh
# 在 backend/ 下运行
uv run --locked python -m unittest discover -s tests -v

# 在 frontend/ 下运行
npm run type-check
npm run build:mp-weixin
# 开发与普通发布产物都生成后执行
node scripts/verify-v3.cjs
```

GitHub Actions 在 PR 和 `main` 推送时运行后端测试、前端类型检查和微信构建，并把 API 模式的小程序构建产物连到 PostgreSQL 验证双端预约。测试仅模拟微信上游身份响应。V3 演示检查在本地运行。正式构建输出到 `frontend/dist/build/mp-weixin`。Git 仓库保存源代码和依赖锁文件，构建目录和本地配置由 `.gitignore` 排除。

本地复现双端预约检查时，先启动 PostgreSQL 并执行迁移，再从仓库根目录运行：

```sh
export SMOKE_BUILD_DIR="${TMPDIR:-/tmp}/suyantang-wechat-live-smoke"
(cd frontend && VITE_BOOKING_MODE=api VITE_API_BASE_URL=http://127.0.0.1:8765 VITE_STORE_SLUG=suyantang-live-smoke UNI_OUTPUT_DIR="$SMOKE_BUILD_DIR" npm run build:mp-weixin)
(cd backend && MINI_PROGRAM_SMOKE_BUILD="$SMOKE_BUILD_DIR" uv run --locked python -m unittest discover -s tests -v)
```

后端检查使用前文配置的 `DATABASE_URL`，在本机启动临时 HTTP 服务。测试结束后清理测试门店及对应记录。

管理网站浏览器验收使用同一份本地 PostgreSQL。在仓库根目录运行以下命令，使用 Playwright 的独立 Chromium。已有兼容 Chrome 时，也可通过 `PLAYWRIGHT_CHROMIUM_EXECUTABLE` 指定其可执行文件。

```sh
(cd manager && npm ci && npm run build)
(cd backend && uv run --locked --with playwright==1.65.2 -- playwright install chromium)
(cd backend && MANAGER_SMOKE_BUILD=../manager/dist uv run --locked --with playwright==1.65.2 -- python -m unittest discover -s tests -v)
```
