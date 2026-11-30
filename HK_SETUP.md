# 港股个性化研究：macOS 环境配置与启动

本项目源码要求 Python 3.11+；前端要求 Node 22.22.0+。以下命令使用 Python 3.12 和 Node 22。请在终端执行；无需预先安装 Python。

## 1. 安装基础工具

如果没有 Homebrew，先从 https://brew.sh/ 按官方说明安装，然后重新打开终端。执行：

```bash
brew install python@3.12 node@22 git
export PATH="$(brew --prefix node@22)/bin:$PATH"
python3.12 --version
node --version
npm --version
```

`node@22` 是 Homebrew 的 keg-only 版本，因此需把它加入当前终端的 PATH。若希望每次打开终端都可用，可将 `export PATH="$(brew --prefix node@22)/bin:$PATH"` 加到 `~/.zshrc`。

## 2. 在已有源码中安装依赖

```bash
cd /Users/crystal/Documents/cuhk/5720project/Vibe-Trading
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e . pytest
npm --prefix frontend install
cp agent/.env.example agent/.env
```

编辑 `agent/.env`，填入所用模型服务商的 API key。密钥不应提交到 Git。若使用其他目录的源码，将 `cd` 路径替换为实际位置。

## 3. 验证与启动

```bash
source .venv/bin/activate
python -m pytest agent/tests/test_advisor_research.py agent/tests/test_advisor_profile_risk.py agent/tests/test_advisor_api.py -q
npm --prefix frontend run build
scripts/dev up
scripts/dev status
```

浏览器访问 `http://localhost:5899/advisor` 填写画像，再到 `http://localhost:5899` 的 Agent 页面请求“按我的画像推荐港股研究候选”。后端默认地址为 `http://127.0.0.1:8899`。停止服务：`scripts/dev stop`；查看日志：`scripts/dev logs`。

## 当前数据范围限制

个性化港股研究使用 `screen_market(market="hk", sort_by="amount", top_n=300)` 从东方财富的实时港股市场范围取得初筛候选，不使用本地静态股票清单。该工具目前只能按单一行情字段排序，且不支持行业条件；行业禁投在 `search_symbol` 确认身份、`get_stock_profile` 返回行业后作为硬过滤执行。首次运行还须核对外部行情及公司资料源的可用性。
