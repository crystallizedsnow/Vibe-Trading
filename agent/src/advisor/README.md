# Advisor 画像与风险模块

本模块提供八步港股问卷、草稿恢复、画像版本、乐观锁、删除脱敏，以及风险意愿、能力和需求评分。风险冲突以提示呈现，不自动阻断研究。产品类型固定为港股个股，问卷不再要求用户勾选产品偏好；候选研究由独立工具和 skill 调度，不连接下单路径。

## 启动

要求 Python 3.11+、Node 22.22+，并已安装仓库后端与前端依赖。

PowerShell 窗口一：

```powershell
$env:VIBE_TRADING_HOME="$PWD\.local-runtime"
.\.venv\Scripts\python.exe -m uvicorn api_server:app --app-dir agent --host 127.0.0.1 --port 8899
```

PowerShell 窗口二：

```powershell
npm --prefix frontend run dev
```

打开 `http://localhost:5899/advisor`。Vite 开发服务器固定使用 5899，并默认把 API 请求代理到 `http://127.0.0.1:8899`。画像数据库写入 `$env:VIBE_TRADING_HOME\advisor.db`；不要提交该文件。若 API 配置了认证 key，前端沿用现有认证流程。

## 测试

```powershell
.\.venv\Scripts\python.exe -m pytest agent\tests\test_advisor_profile_risk.py -q
npm --prefix frontend run test:run -- src/pages/__tests__/Advisor.test.tsx
npm --prefix frontend run build
```

核心测试映射：P01 最低画像缺失；P02 草稿恢复；P03 并发版本冲突；R01 风险能力作为上限；R02 零亏损与个股冲突；R03 偏好/禁投冲突；另覆盖重复提交去重和删除脱敏。

## API

- `GET /api/advisor/questionnaire`
- `POST /api/advisor/drafts`、`GET /api/advisor/drafts/{id}`
- `POST /api/advisor/profiles`
- `GET/PUT/DELETE /api/advisor/profiles/{id}`
- `POST /api/advisor/profiles/{id}/assess`

接口统一返回 `data/error/meta`。写接口使用现有设置写权限。画像功能默认启用；如需关闭，在启动后端前设置 `$env:VT_ADVISOR_ENABLED='false'`，在启动前端前设置 `$env:VITE_ADVISOR_ENABLED='false'`。前端环境变量在构建时生效，修改后需重新启动或构建前端。
