# API 接口文档

本文档对应当前 `main.py` 中的接口实现。

[返回 README](./README.md)

## 基础信息

- **Base URL**：`http://localhost:5000`
- **请求方式**：GET / POST
- **请求格式**：`application/json` 或 `application/x-www-form-urlencoded`
- **响应格式**：JSON
- **登录态**：除登录相关接口外，均使用浏览器会话 Cookie，无需额外鉴权头

## 统一响应格式

```json
{
  "status": 200,
  "success": true,
  "message": "success",
  "data": {}
}
```

失败时 `success` 为 `false`，`message` 为错误原因；部分错误会返回 `error_code`。

## 接口总览

| 接口 | 方法 | 说明 |
| --- | --- | --- |
| `/health` | GET | 健康检查 |
| `/search`、`/Search` | GET / POST | 搜索歌曲 |
| `/song`、`/Song_V1` | GET / POST | 歌曲信息、播放地址、歌词 |
| `/playlist`、`/Playlist` | GET / POST | 歌单详情 |
| `/album`、`/Album` | GET / POST | 专辑详情 |
| `/download`、`/Download` | GET / POST | 下载音乐 |
| `/api/auth/status` | GET | 当前登录状态 |
| `/api/login/qr` | POST | 创建扫码登录二维码 |
| `/api/login/qr/poll` | GET | 轮询扫码状态 |
| `/api/auth/logout` | POST | 退出登录 |
| `/api/info` | GET | 服务信息 |

## 主要接口

### 健康检查

`GET /health`

返回服务状态、登录状态、下载目录和版本信息。

### 歌曲搜索

`GET|POST /search`（别名 `/Search`）

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `keyword` | 是 | 关键词，也支持 `keywords` / `q` |
| `limit` | 否 | 返回数量，默认 30，最大 100 |

`data` 为歌曲数组，主要字段：`id`、`name`、`artists`、`album`、`picUrl`、`alias`、`translated_name`、`play_quality`、`qualities`。

### 歌曲信息

`GET|POST /song`（别名 `/Song_V1`）

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `id` / `ids` / `url` | 是 | 歌曲 ID 或网易云链接 |
| `level` | 否 | `standard` / `exhigh` / `lossless`，默认 `lossless` |
| `type` | 否 | `url`（默认）、`name`、`lyric`、`json` |

- `type=url`：返回 `id`、`url`、`level`、`quality_name`、`size`、`size_formatted`、`type`、`bitrate`
- `type=json`：返回歌曲信息、歌词与音频地址
- `type=name` / `type=lyric`：返回网易云原始响应

`type=json` 的 `data` 示例：

```json
{
  "id": "185668",
  "name": "稻香",
  "ar_name": "周杰伦",
  "al_name": "魔杰座",
  "pic": "封面图片URL",
  "level": "lossless",
  "lyric": "歌词内容",
  "tlyric": "翻译歌词",
  "url": "音频地址",
  "size": "45.20MB"
}
```

### 歌单详情

`GET|POST /playlist`（别名 `/Playlist`）

参数：`id`（歌单 ID）。

`data` 结构：`{ status, playlist: { id, name, coverImgUrl, creator, trackCount, description, tracks } }`。

### 专辑详情

`GET|POST /album`（别名 `/Album`）

参数：`id`（专辑 ID）。

`data` 结构：`{ status, album: { id, name, coverImgUrl, artist, publishTime, description, songs } }`。

### 音乐下载

`GET|POST /download`（别名 `/Download`）

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `id` | 是 | 歌曲 ID 或网易云链接 |
| `quality` | 否 | `standard` / `exhigh` / `lossless`，默认 `lossless` |
| `strict` | 否 | 传 `1`/`true` 时，音质不一致返回 409 |
| `format` | 否 | `file`（默认）返回音频流，`json` 返回下载结果 |

下载使用当前扫码登录的会话 Cookie。`format=file` 时响应头 `X-Download-Filename` 为 URL 编码后的文件名。

### 登录相关接口

| 接口 | 方法 | 说明 |
| --- | --- | --- |
| `/api/auth/status` | GET | 返回 `{ logged_in, profile }` |
| `/api/login/qr` | POST | 返回 `{ qr_image, expires_in }`，二维码有效期 180 秒 |
| `/api/login/qr/poll` | GET | 返回 `status`：`waiting` / `scanned` / `success` / `expired`；二维码失效返回 410 |
| `/api/auth/logout` | POST | 清除当前会话登录态 |

### 服务信息

`GET /api/info`

返回服务版本、可用接口、支持音质和运行配置。
