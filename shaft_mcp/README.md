# NS-SHAFT MCP 實驗工作流程

以 AgentMesh 記錄任務，將相鄰的 ns-shaft-rl 模擬器包裝成 MCP 服務，使用 LangChain 工作流程銜接真實 Codex 模型、工具呼叫和結果核驗。

```text
LangChain RunnableSequence
  → MCP adapter 發現工具 → 官方 Codex CLI → 模型呼叫 MCP 服務
  → 驗證工具事件與資料 → AgentMesh 追蹤單及本機事件紀錄
```

Codex 使用自己原生的 MCP client 和工具呼叫機制；LangChain 編排整條流程，但 **Codex CLI 不是 LangChain ChatModel，LangChain 也沒有直接控制 Codex 的內部 agent loop**。另有 `demo.py` 展示 LangChain `create_agent` 和 MCP adapter，它使用預先寫好工具呼叫的測試替身，不是真實模型推理。

## 執行

需要 Python 3.11+（已在 Python 3.14 驗證）、已登入的官方 Codex CLI（可用 `codex login status` 確認）。此 repo 已包含執行所需的 ns-shaft-rl 模擬器程式碼。若要改用自己的 ns-shaft-rl checkout，可設定 `NS_SHAFT_REPO`。

```bash
python3 -m venv .venv-agent
.venv-agent/bin/pip install -r shaft_mcp/requirements.txt
python3 agentmesh.py shaft-compare --episodes 3 --seed 42
```

若看板使用自訂資料目錄，請在 `shaft-compare` 前傳入相同的 `--home`。可調整回合數（1–100）和 seed（0–1000000）。每個策略使用相同的 episode seeds。流程會建立 AgentMesh 追蹤單，結束後設為「待查證」；未完成或出錯則標為「待你處理」。預設使用與看板啟動腳本相同的資料目錄，也可用 `AGENTMESH_HOME` 指定獨立目錄。

追蹤單顯示參數、指標、模型回答與事件檔案位置。JSONL 事件保存在該資料目錄的 `shaft-runs/`，包含工具名稱、參數、回傳值及模型回答，可供人工核對。事件可能包含任務資料，分享前請審查。

流程僅支援 random 與 rule 策略，結果來自 Gymnasium 模擬器，**不是原版網頁遊戲**。隨機策略同時固定環境和動作空間種子；相同 seed 不保證兩種策略經歷完全相同的平台序列。少量回合不足以證明一般化表現，應核對逐局結果與樣本數。

CLI 使用隔離設定、唯讀 sandbox，停用 shell、apps 與 web search；服務提供有回合上限的本機模擬，不接受任意命令或檔案路徑。與 AgentMesh 共用單一 worker、Codex 啟用設定與每日本機呼叫上限；每次正式嘗試計數。不使用付費 API fallback。工具結果與模型回答皆需人工審查。

## 離線 LangChain agent 測試

```bash
.venv-agent/bin/python shaft_mcp/demo.py
.venv-agent/bin/python -m unittest discover -s shaft_mcp -p 'test_*.py'
```

離線示範使用腳本模型產生兩次工具呼叫；MCP 服務和模擬運算是真實的，但模型回覆是測試替身。測試涵蓋工具發現、相同 seed 的重現性、參數限制、追蹤單、事件驗證以及額度和 worker 限制；它們不代替真實模型測試。
