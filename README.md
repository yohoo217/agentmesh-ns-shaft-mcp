# AgentMesh × NS-SHAFT MCP

AgentMesh 是本機任務看板。這個作品用小朋友下樓梯的 Gymnasium 模擬器展示一條可重現的 AI 實驗流程。從 AgentMesh 提交比較任務，真實 Codex 模型呼叫 MCP 工具，LangChain 驗證回傳資料，最後由看板呈現可人工核對的結果。

| 技能 | 實作 |
| --- | --- |
| MCP | [Python MCP 服務](shaft_mcp/server.py) 以 stdio 提供策略發現與模擬評估。 |
| Tool Calling | [Codex CLI](shaft_mcp/live.py) 讓真實模型選擇並呼叫 MCP 工具。工具參數與回傳值記入本機 JSONL。 |
| LangChain | [LangChain 流程](shaft_mcp/live.py) 編排工具發現、模型執行與結果驗證。Codex CLI 管理正式流程的工具呼叫迴圈。另附 [離線 LangChain agent](shaft_mcp/demo.py)，以腳本模型測試工具迴圈。 |

## 快速開始

需要 Python 3.11+（已在 Python 3.14 驗證）。正式執行需要已登入的官方 Codex CLI。模擬器程式碼已包含在 `simulator/`。

```bash
python3 -m venv .venv-agent
.venv-agent/bin/python -m pip install -r shaft_mcp/requirements.txt
python3 agentmesh.py shaft-compare --episodes 3 --seed 42
python3 agentmesh.py dashboard --port 8766
```

開啟 [本機看板](http://127.0.0.1:8766/) 查看結果。也可以先執行 `.venv-agent/bin/python shaft_mcp/demo.py` 體驗離線流程。完整的資料流、限制與測試指令見 [展示文件](shaft_mcp/README.md)。

## 記錄與追蹤

點「建立新單子」，填寫標題，依需要加上專案、來源和紀錄。點開卡片後可更新狀態或補充紀錄。你可以用「待開始」、「進行中」或「待你處理」分類，也可以標記「待查證」或「等待外部回覆」。

用看板上方的「AI 工具」依來源篩選。若單子有多個 AI 工具來源，選其中任一個都能看到該單。

按「標記完成」後，卡片會移到「已完成」，也能重新開啟。刪除會將單子移到回收筒，可以恢復。既有單子的工具回覆、修改檔和測試命令紀錄可在歷史結果查看。Dashboard 的功能以追蹤紀錄為限，先前的工具指派、網頁交接和額度頁面已退役。

## 既有命令列工作流

原有 CLI 指令保留供獨立使用。它們與看板共用同一個資料目錄時，可從看板查看歷史結果。預設資料目錄為 `.agentmesh`。如需操作同一批資料，請在 CLI 命令加上對應的 `--home`。

```bash
python3 agentmesh.py new-general '整理一份活動企劃與時程'
python3 agentmesh.py list
python3 agentmesh.py run TASK_ID
python3 agentmesh.py show TASK_ID
python3 agentmesh.py approve TASK_ID
```

前三個任務依序完成後，文件任務可用 `handoff` 和 `submit`，或改派 Codex 再執行。審查發現問題並批准該審查後，可執行 `python3 agentmesh.py revise REVIEW_ID`，產生修正實作與第二次獨立審查任務。修正任務會在隔離 clone 套用先前 patch，輸出相對原始 commit 的累積 patch。模擬結果不得當作正式成果，正式測試需另建 workflow。

每日 5 次是本機呼叫上限，不是供應商真實額度；模擬執行不扣額度，正式嘗試即計數。可在 `.agentmesh/config.json` 放入本機覆寫（頂層鍵覆寫）。在已 commit、沒有敏感資料的測試 Git repo 上建立新 workflow：

```bash
python3 agentmesh.py new /absolute/path/to/test-repo 'Add a small feature and tests'
python3 agentmesh.py list
python3 agentmesh.py run TASK_ID --live
python3 agentmesh.py show TASK_ID
python3 agentmesh.py approve TASK_ID
```
每步審查結果後才 approve；下一步會讀取先前批准的輸出。新工作流會記住建立時的 Git commit；正式執行時若 HEAD 改變或工作樹含未提交變更，任務會失敗，需確認後重新建立工作流或清理工作樹並 retry。Codex implementer 產生 `.agentmesh/TASK_ID.patch` 與 `.base`；Antigravity reviewer 在另一個 clone 套用該 patch。檢查 diff 並在自己的環境測試後，才手動套用；不能把 AI 的 review 當作測試證明。若 patch 為空，請人工確認原因。

```bash
# 在目標 repo，確認 HEAD 與 .base 一致，工作樹乾淨後操作：
git apply --check /absolute/path/to/AgentMesh/.agentmesh/TASK_ID.patch
git apply /absolute/path/to/AgentMesh/.agentmesh/TASK_ID.patch
```
不自動 commit、push 或部署。Git clone 僅包含已提交資料，並非安全沙箱；已提交的秘密仍會被讀取。Antigravity default mode 依本機權限政策，務必先檢查權限，禁止過寬的 allow、MCP 及外部寫入。Codex 的 workspace-write 也須確認設定。輸出及 log 有可能含專案敏感資訊；不要分享 `.agentmesh`。CLI 逾時不保證終止所有子程序；重置 running 前請確認程序已結束。

## Muse / Dot / Copilot / Joy / 其他工具的手動交接
```bash
python3 agentmesh.py reassign TASK_ID muse
python3 agentmesh.py handoff TASK_ID > handoff.txt
# 手動將 handoff.txt 提供給 AI；將回覆儲存為 result.txt
python3 agentmesh.py submit TASK_ID result.txt
python3 agentmesh.py show TASK_ID
python3 agentmesh.py approve TASK_ID
```
可將文件任務改派 `codex` 或 `agy`（再用 run --live）；不需要 Muse 帳號。手動交接不會自動提供檔案或專案權限；請僅分享必要資訊。實作任務固定 Codex，其他 provider 尚未開放寫入。

## 路由與失敗處理

首選 provider 安裝、啟用且未超出本機日上限才派發；規劃、文件等任務可改派相容 provider。若獨立 review 無可用 provider，暫停；可手動改派，但不再算跨廠商驗證。CLI 執行失敗後不盲目重試：檢查 `show` / private log，確認停止後 `retry TASK_ID`，必要時 `reassign`。若驗收不合格可 retry 未批准步驟。若原 repo HEAD 改變，重建 workflow。單一 worker 串行，沒有 daemon 或多機協調。

## 測試與限制
現有回歸測試以測試替身模擬供應商 CLI 回覆，並實際驗證 Git clone、patch 交接和原 repo 保護。MCP 整合測試會啟動真實的本機模擬服務。Dashboard 只綁定本機位址，使用每次啟動產生的表單權杖。尚未做官方 quota API、vendor runtime sandbox enforcement、跨廠商 token 計量、A2A 或排程。此版本不是完整 production 系統。

## 官方參考
| 主題 | 連結 |
| --- | --- |
| Antigravity 安裝 | https://antigravity.google/docs/cli/getting-started |
| Antigravity headless | https://antigravity.google/docs/cli/headless/ |
| Copilot CLI | https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/install-copilot-cli |
| Copilot 方案 | https://docs.github.com/en/copilot/get-started/plans |
| Muse | https://www.meta.com/help/superintelligence/1331373868832401/ |
| ChatGPT Dot | https://help.openai.com/en/articles/20001530-getting-started-with-your-dot |
| Muse Code 方案 | https://dev.meta.ai/docs/muse-code/subscriptions |
| Gemini CLI 個人帳號停止服務 | https://developers.google.com/gemini-code-assist/docs/deprecations/code-assist-individuals |
| Joyint | https://www.joyint.com/joy/docs/applications/ |
