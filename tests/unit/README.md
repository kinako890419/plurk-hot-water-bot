# 單元測試

- 測試機器人怎麼判斷一則噗文要不要用 LLM 回覆、用哪一個指令、把什麼問題送給 LLM。
- 不會碰到 Plurk 和 LLM APIs，或是`env`

## 執行測試

### Command



```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest
```



### CI workflow

- Triggers on push or PR.

## 檔案


| 檔案                              | 用途                                                           |
| ------------------------------- | ------------------------------------------------------------ |
| `service/test_respond_plurk.py` | `src/service/respond_plurk.py` 的測試                           |
| `api/test_plurk_api.py`         | `src/api/plurk_api.py` 的測試                                   |
| `service/post/test_bot_actions.py`、`service/post/test_scheduled.py` | `src/service/post/` 的測試（隨機按讚、排程工作） |
| `test_main.py`                  | `src/main.py` 的測試                                             |
| `cases/parse_command.yaml`      | `parse_command` 的測試案例                                        |
| `helpers.py`                    | 共用工具：`load_cases`（讀 YAML 案例）、`FakePlurk`、`new_plurk`（產生一則新噗）、`FakePlurkApi`（取代 plurk-oauth，可模擬噗浪拒絕回應） |
| `conftest.py`                   | pytest fixture：`llm_calls`（取代 LLM，記錄呼叫內容）                    |


測試檔的路徑對應 `src/` 底下的路徑，例如 `src/service/respond_plurk.py` 的測試放在 `service/test_respond_plurk.py`。

## 測試內容

### `TestParseCommand`：挑選指令

`parse_command(content, qualifier)` 讀噗文內容和修飾詞，回傳 `(回覆風格, 問題)`。不該用 LLM 回覆時回傳 `None`，改走關鍵字回覆。

`cases/parse_command.yaml` 裡的案例涵蓋這些規則：

- **一定要有驚嘆號指令**：`!抽`、`!抱怨`、`!為什麼`、`!要不要`，全形 `！` 也可以。只寫「為什麼」不會觸發，有 tag 也一樣。
- **依序挑選指令**：
  1. 修飾詞對得上指令（希望 → `!抽`，想要 → `!抱怨`，問 → `!為什麼`、`!要不要`）就用那個指令。
  2. 修飾詞對不上，但有 tag `@hotwaterbot`，就用噗文裡第一個出現的指令。
  3. 其他情況不用 LLM，走關鍵字回覆。
- **同時有好幾個指令**時，噗文裡先出現的那個勝出。
- **tag 一定要全小寫** `@hotwaterbot`，因為它是帳號 ID；`@HotWaterBot` 不算。
- **送給 LLM 的問題**：刪掉 tag 和被選中的指令（出現幾次刪幾次），其他指令留著。空白也會全部刪掉，這是現在的行為（見 `AGENTS.md` 的已知問題）。

### `TestRespondPost`：實際回覆

用 `FakePlurk` 和假的 LLM 跑 `respond_post`，確認機器人真正的回覆行為：


| 測試                                                           | 確認的事                      |
| ------------------------------------------------------------ | ------------------------- |
| `test_repeated_command_replies_once`                         | 同一個指令出現兩次也只回一次            |
| `test_command_without_question_gets_empty_reply_without_llm` | 只有指令沒有問題時回「沒有為什麼」，不呼叫 LLM |
| `test_tag_with_tarot_command_draws_cards`                    | tag 加 `!抽` 會走塔羅占卜         |
| `test_tag_without_command_gets_keyword_reply`                | 有 tag 但沒有指令時，維持原本的關鍵字回覆   |
| `test_anonymous_plurk_gets_no_reply`                         | 匿名噗（偷偷說，發文者是 99999）不回覆    |

### `TestReplyLogging`：回應失敗時的紀錄

用真的 `PlurkUtils` 加上 `FakePlurkApi` 跑 `respond_post`：噗浪接受回應時才記錄 "Replied to plurk"；噗浪拒絕時（例如回應太長）不記錄成已回覆，改記錄包含噗浪錯誤原因的錯誤。

### `api/test_plurk_api.py`：`PlurkUtils.respond_post`

- 噗浪接受時正常送出。
- 噗浪拒絕時（plurk-oauth 回傳 `None`，不會丟例外）丟出 `RuntimeError`，訊息包含 `plurk.error()` 的內容。
- 網路錯誤不會被吞掉。

### 排程和按讚

- `service/post/test_scheduled.py::TestScheduledJobs::test_no_job_reads_the_comet_channel`
- `test_main.py::TestHandleNewMessages::test_a_batch_is_both_replied_to_and_liked`
- `service/post/test_bot_actions.py::TestRandomLikePost::test_non_friend_plurk_does_not_cancel_the_batch`

## 新增 `parse_command` 案例

在 `cases/parse_command.yaml`增加測試案例：

```yaml
- id: tag-command-ignores-qualifier # test case 的名稱，測試失敗時會顯示
  content: '@hotwaterbot !為什麼 天氣那麼熱' # 噗文內容
  qualifier: says # 修飾詞（says、asks、hopes、wishes、wants…）
  expected: [rap, 天氣那麼熱] # [bot 的回覆風格, parsed 噗文內容]，不用 LLM 時寫 null
```

- `content` 要加引號，因為 YAML 的值不能用 `@` 或 `!` 開頭。
- 回覆風格：`tarot`、`bad_answer`、`rap`、`random_post` 四選一。
