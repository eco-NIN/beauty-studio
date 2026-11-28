# 素颜堂试用环境

试用环境使用独立的 PostgreSQL 数据卷。FastAPI 同源提供管理网站和 API，Caddy 对外提供 HTTPS。

## 开通试用

1. 准备测试主机和独立域名，把 DNS 指向主机，开放 80 和 443 端口。在微信小程序后台配置该 HTTPS 请求域名，添加参加试用的体验成员。
2. 在测试主机把 `.env.trial.example` 复制为 `.env.trial`。填入域名、独立数据库密码、AppID 和对应的 AppSecret。数据库密码使用随机十六进制字符串，例如通过 `openssl rand -hex 24` 生成。AppSecret 仅通过主机的环境文件或秘密管理服务配置。
3. 从仓库根目录启动。应用启动时先执行数据库迁移。

```sh
docker compose -p beauty-studio-trial -f compose.trial.yaml --env-file .env.trial up -d --build
docker compose -p beauty-studio-trial -f compose.trial.yaml --env-file .env.trial ps
curl -fsS https://trial.example.com/api/health
```

## 构建小程序并初始化门店

在 `frontend/` 运行以下命令，替换示例 AppID 和域名。导入 `frontend/dist/trial/mp-weixin` 后，在微信开发者工具里预览或上传给试用成员。

```sh
npm ci
WECHAT_APP_ID=wx0000000000000000 VITE_API_BASE_URL=https://trial.example.com npm run build:trial
```

1. 店主先用小程序登录，在「我的」复制账号 ID。项目管理员核验该账号归属后，执行初始化。

```sh
docker compose -p beauty-studio-trial -f compose.trial.yaml --env-file .env.trial exec api \
  .venv/bin/python -m app.bootstrap <已核验的账号ID>
```

2. 店主访问 `https://trial.example.com/manager/`，生成登录码，在小程序的「我的 → 确认网页登录」输入。然后创建门店确认过的项目，开放未来时段。
3. 由另一位体验成员在微信真机预约，记录小程序及网页上的同一预约编号。随后改约、取消，确认旧时段恢复余位，网页显示已取消。

## 本机使用 ngrok 联调

已有 ngrok HTTPS 地址时，试用容器可以继续在本机运行。在 `.env.trial` 配好 AppID、AppSecret 和数据库密码，再从仓库根目录启动：

```sh
docker compose -p beauty-studio-trial -f compose.trial.yaml -f compose.ngrok.yaml --env-file .env.trial up -d --build
ngrok http 8000
```

ngrok 提供公网 HTTPS，Caddy 在本机回环地址的 8000 端口接收 HTTP 转发。使用 ngrok 界面显示的 HTTPS 地址替换构建命令中的示例域名。先访问该地址的 `/api/health`，确认返回 `{"status":"ok"}`。微信开发者工具的真机调试与正式体验包的域名校验分开验收。

若已经用默认 Compose 启动试用环境，可以仅替换代理：将上面的 Compose 命令末尾改为 `up -d --no-deps proxy`。如果 ngrok 已经指向 `localhost:8000`，继续使用当前会话。

## 验收记录

| 场景 | 检查项 |
|---|---|
| 微信真机 | 可登录，退出后需重新登录。顾客不能批准管理网页登录。 |
| 店主管理网站 | 网页登录码只能确认并使用一次。可维护项目、时段，能看到顾客预约。 |
| 双端预约 | 记录编号、项目、到店时段一致。改约保留原价，取消释放余位。 |
| 权限 | 顾客只看到本人的预约。店员权限撤销后，后续管理请求被拒绝。 |
| 发布与恢复 | 检查 HTTPS 证书、微信域名校验和健康接口。用独立数据库验证备份恢复。 |

保存验证日期、试用版本提交号和操作结果。记录预约编号时隐藏顾客姓名和备注。

## 数据库备份

在试用主机执行以下命令生成备份文件。按实际门店的数据保留要求保存备份并限制文件访问。

```sh
docker compose -p beauty-studio-trial -f compose.trial.yaml --env-file .env.trial exec -T db \
  pg_dump -U beauty_studio -Fc beauty_studio > beauty-studio-trial.dump
```

先用独立、空的验证库运行 `pg_restore`，核对迁移版本和预约数据后再制定正式恢复步骤。
