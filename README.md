# 噗浪多喝熱水機器人

![screenshot-1](screenshots/screenshot-1.png)

## 目錄

1. [使用說明書](#使用說明書)
2. [架構簡介](#架構簡介)

---

## 使用說明書

1. 註冊或登入 [噗浪 (Plurk)](https://www.plurk.com/) 帳號
2. 將[多喝熱水2.0](https://www.plurk.com/hotwaterbot)加為好友
3. 發噗文

兩種方式觸發回應：

1. [指令](#方法1使用指令關鍵字和噗文心情觸發)：選擇噗文心情和利用關鍵字指令
2. [標注機器人](#方法2標注機器人並附上指令關鍵字)：標注 [`@hotwaterbot`](https://www.plurk.com/hotwaterbot) 再打指令，可以省略噗文心情



### 方法1：使用指令關鍵字和噗文心情觸發

指令要同時符合**噗文心情（qualifier）和指令**，驚嘆號支援全形 `！` 或半形 `!` ，例如用「問」發 `!為什麼 天氣那麼熱`。


| 噗文心情 | 指令關鍵字  | 功能                 |
| ---- | ------ | ------------------ |
| 希望   | `!抽`   | 抽 3 張偉特塔羅牌，幫你的問題占卜 |
| 想要   | `!抱怨`  | 毫不在乎的回應你的抱怨        |
| 問    | `!為什麼` | 用過氣的梗回你            |
| 問    | `!要不要` | 隨機決定要或不要，再附上隨機理由解釋 |


同時寫了好幾個指令時，用噗文心情有符合而且最先出現的指令來回應。

### 方法2：標注機器人並附上指令關鍵字

在噗文裡標注 [`@hotwaterbot`](https://www.plurk.com/hotwaterbot) 帳號，再寫出上表的指令，不用特別設定噗文心情。

- 一定要加上驚嘆號指令：`@hotwaterbot 天氣為什麼那麼熱` 不會用 AI 回覆，會照一般噗文處理。
- 如果一則噗文當中同時符合多個指令條件，會優先採用噗文心情對得上的指令。

### 其他功能：關鍵字回覆

- 平常發文會機率觸發機器人隨機回應

### 注意事項

- AI 回覆太長時會拆成好幾則回應，有時候可能會漏掉一些請自行無視
- AI 免費額度用完之後機器人只會回「機器人喝到冰水沒辦法回答你」，直到用量更新

## 架構簡介

```mermaid
flowchart LR
  gha[GitHub Actions]
  subgraph gcp[Google Cloud 專案 us-central1]
    wif[Workload Identity]
    iap[IAP 通道]
    ar[(Artifact Registry)]
    sm[Secret Manager]
    subgraph net[私有網路：IPv6 對外、只允許 IAP SSH 連入]
      vm[e2-micro VM<br/>Docker 執行機器人]
    end
    log[(Cloud Logging)]
  end
  gha -- 登入 --> wif -- 權杖 --> iap -- SSH --> vm
  gha -- 推送映像檔 --> ar -- 拉取 --> vm
  sm -- .env --> vm
  vm <-- 新噗／回覆 --> plurk[噗浪 API<br/>好友的噗]
  vm <-- 提示詞／AI 回答 --> cf[Cloudflare Workers AI<br/>Gemma 4]
  vm -. 日誌 .-> log
```

- **AI 模型**： Cloudflare Workers AI 的 Google Gemma 4 26B A4B（`@cf/google/gemma-4-26b-a4b-it`）
- **預設 prompt**：放在 `prompts.json` 裡

## 成本預估

> 以下是 2026.11 查到的資訊，實際收費以官方文件為主


| 資源                          | 免費額度                                          |
| --------------------------- | --------------------------------------------- |
| e2-micro VM + 30 GB 標準磁碟    | 1 台（us-west1、us-central1、us-east1）            |
| 對外流量                        | 每月 1 GiB                                      |
| IPv6 位址、IAP 通道              | 不收費                                           |
| Artifact Registry           | 0.5 GB                                        |
| Secret Manager              | 6 個有效版本                                       |
| Cloud Logging、Log Analytics | 每月 50 GiB，保存 30 天、SQL 查詢不收費 （只記錄回覆、按讚、加好友和錯誤） |
| Terraform 狀態 bucket         | 5 GB                                          |
| GitHub Actions              | 公開 repo 不收費                                   |
| Cloudflare Workers AI       | 每天 10,000 Neurons，台灣時間 08:00 重置               |


## 本機執行

1. 參照 `.env.example` 新增一個 `.env` 檔：
   
   | 變數                                               | 說明                                                                                                                                             |
   | ------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------- |
   | `PLURK_CONSUMER_KEY`、`PLURK_CONSUMER_SECRET`     | 噗浪 App 金鑰                                                                                                                                      |
   | `PLURK_ACCESS_TOKEN`、`PLURK_ACCESS_TOKEN_SECRET` | 機器人帳號的 OAuth token                                                                                                                             |
   | `LLM_BASE_URL`                                   | OpenAI 相容 API 網址。Cloudflare：`https://api.cloudflare.com/client/v4/accounts/<ACCOUNT_ID>/ai/v1`                                                 |
   | `LLM_API_KEY`                                    | Cloudflare Workers AI API token（後台 → Workers AI → **Use REST API** → **Create a Workers AI API Token**，自訂 token 需要 Workers AI **Read + Edit**） |
   | `LLM_MODEL`                                      | 模型 ID，預設 `@cf/google/gemma-4-26b-a4b-it`                                                                                                       |
   | `GEMINI_API_KEY`、`GEMINI_MODEL`                  | 停用                                                                                                                                             |
   
2. Docker 執行：
   ```bash
    docker compose up -d --build
   ```

### AI API 回應預覽/評估

`tests/eval/eval_llm.py` 直接把每個指令的提示詞送到設定的模型，不用啟動機器人，回覆存成 JSON 以便人工檢查。

```bash
docker compose build
docker compose run --rm --user "$(id -u):$(id -g)" -v "$PWD/tests:/app/tests" \
  hot-water-bot python tests/eval/eval_llm.py
```

- 只跑部分指令：在最後加上名稱，例如 `... eval_llm.py tarot rap`。
- 換模型測試：在 `run` 後面加 `-e LLM_MODEL=@cf/xxx`。
- 查看結果： `tests/eval/results/<時間>_<模型>.json`。

## 參考資料

- [Cloudflare Workers AI 價格](https://developers.cloudflare.com/workers-ai/platform/pricing/)
- [Gemma 4 26B A4B（Cloudflare Workers AI）](https://developers.cloudflare.com/workers-ai/models/gemma-4-26b-a4b-it/)
- [Gemma 4 結構化輸出：Pydantic models（vLLM Recipes）](https://docs.vllm.ai/projects/recipes/en/stable/Google/Gemma4.html#pydantic-models-openai-sdk)
- [Google Cloud 免費方案](https://docs.cloud.google.com/free/docs/free-cloud-features)
- [Google Cloud VPC 價格（IP 位址）](https://cloud.google.com/vpc/pricing)
- [Google Cloud Observability 價格（Logging）](https://cloud.google.com/stackdriver/pricing)