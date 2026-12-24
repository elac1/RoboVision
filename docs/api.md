# API 说明

- 基础地址：`http://127.0.0.1:8000/api`
- 在线交互文档：`http://127.0.0.1:8000/docs`
- 认证方式：`Authorization: Bearer <access_token>`
- 响应格式：JSON；分页接口统一返回 `{ items, total, page, page_size }`。
- 错误格式：`{ "detail": "错误说明" }`。
- 平台定位：所有登录用户共享查看数据集与实验结果；修改/删除等写操作由所属者和管理员执行，具体权限见各接口。

媒体类接口（数据集视频、实验结果视频、缩略图）允许把令牌放在查询参数中，例如：

```text
GET /api/experiments/1/result-video?token=<access_token>
```

这是为了让浏览器中的 `<video>` / `<img>` 能直接加载受保护资源；普通业务接口仍应使用 `Authorization` 请求头。

## 认证

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `POST` | `/auth/register` | 注册普通用户并返回令牌 |
| `POST` | `/auth/login` | 登录并返回令牌 |
| `POST` | `/auth/refresh` | 使用现有令牌换取新令牌 |
| `GET` | `/auth/me` | 获取当前登录用户 |

注册请求：

```json
{
  "username": "alice",
  "password": "Alice@12345",
  "display_name": "Alice"
}
```

登录请求：

```json
{
  "username": "admin",
  "password": "Admin@12345"
}
```

令牌响应：

```json
{
  "access_token": "...",
  "token_type": "bearer",
  "expires_in": 43200,
  "user": {
    "id": 1,
    "username": "admin",
    "display_name": "管理员",
    "role": "admin",
    "is_active": true,
    "created_at": "2026-12-21T15:00:00"
  }
}
```

校验规则：

- 用户名 3–50 位，只允许字母、数字和下划线，并会自动转小写。
- 密码至少 8 位，UTF-8 编码不超过 72 字节。
- 被禁用的账号无法登录。
- 刷新令牌请求体为 `{ "token": "..." }`。

## 数据集

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| `GET` | `/datasets` | 登录用户 | 分页查询数据集 |
| `POST` | `/datasets` | 登录用户 | 上传视频并创建数据集 |
| `GET` | `/datasets/{id}` | 登录用户 | 数据集详情 |
| `PATCH` | `/datasets/{id}` | 上传者或管理员 | 修改名称/描述 |
| `DELETE` | `/datasets/{id}` | 上传者或管理员 | 删除数据集 |
| `GET` | `/datasets/{id}/video` | 登录用户 | 播放原始视频 |

列表查询参数：

- `page`：默认 1。
- `page_size`：默认 10，最大 100。
- `keyword`：按数据集名称或原始文件名模糊匹配。

上传使用 `multipart/form-data`：

- `file`：视频文件。
- `name`：数据集名称，必填。
- `description`：描述，可选。

数据集响应字段包括：`id`、`name`、`description`、`original_filename`、`mime_type`、`file_size`、`frame_count`、`duration_ms`、`width`、`height`、`uploaded_by`、`uploader_name`、`experiment_count`、`video_url`、`created_at`、`updated_at`。

限制与规则：

- 所有登录用户可查看和播放共享数据集；修改/删除仅限上传者或管理员。
- 扩展名：`.mp4`、`.avi`、`.mov`、`.mkv`、`.webm`。
- 默认文件大小上限 200 MB。
- 上传后解析视频分辨率、帧数、时长；浏览器 `MediaRecorder` 生成的无 duration/帧数 WebM 会逐帧计数并估算时长。
- 数据集仍被实验引用时，删除返回 409。
- 只能修改/删除自己上传的数据集，管理员例外；所有登录用户都可以查看和播放。

## 实验

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| `GET` | `/experiments` | 登录用户 | 分页查询实验 |
| `POST` | `/experiments` | 登录用户 | 创建实验 |
| `GET` | `/experiments/{id}` | 登录用户 | 实验详情 |
| `PATCH` | `/experiments/{id}` | 创建者或管理员 | 修改名称/备注 |
| `DELETE` | `/experiments/{id}` | 创建者或管理员 | 删除实验 |
| `POST` | `/experiments/{id}/run` | 创建者或管理员 | 执行/重新执行实验 |
| `GET` | `/experiments/{id}/result-video` | 登录用户 | 获取结果视频 |
| `GET` | `/experiments/{id}/thumbnail` | 登录用户 | 获取缩略图 |
| `GET` | `/experiments/{id}/detections` | 登录用户 | 分页查询检测记录 |
| `GET` | `/experiments/{id}/stats` | 登录用户 | 获取类别和帧聚合统计 |

列表查询参数：

- `page`、`page_size`。
- `keyword`：实验名称模糊匹配。
- `status`：`pending` / `running` / `completed` / `failed`。
- `algorithm`：`yolo` / `yolo_bytetrack`。
- `dataset_id`：按数据集筛选。
- `mine=true`：只查看当前用户创建的实验。

创建请求：

```json
{
  "name": "行人检测实验",
  "note": "使用 ByteTrack 跟踪",
  "dataset_id": 1,
  "algorithm": "yolo_bytetrack",
  "confidence": 0.25,
  "iou": 0.45,
  "max_frames": 150
}
```

字段范围：

- `algorithm`：`yolo` 或 `yolo_bytetrack`。
- `confidence`：0.01–0.99。
- `iou`：0.05–0.95。
- `max_frames`：1–`MAX_PROCESS_FRAMES`（默认 300），不传时使用配置值；结果视频只包含已处理的帧，超出该值的部分会被截断。

检测记录查询参数：

- `page`、`page_size`（最大 200）。
- `class_name`：按目标类别精确筛选。
- `tracked=true`：只看已分配 Track ID 的记录；`tracked=false` 只看未分配记录。

执行规则：

- 只有 `pending` 或 `failed` 状态的实验可以执行。
- 运行时会清空旧检测记录和旧结果文件。
- 执行接口立即返回，后台线程继续处理；页面通过轮询详情获取进度。
- 成功结束后状态为 `completed`，失败时状态为 `failed` 并写入 `error_message`。
- 正在运行或已完成的实验不能再次执行，返回 409。
- 正在运行的实验不能删除，返回 409。

## 实时视觉

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| `POST` | `/vision/detect-frame` | 登录用户 | 对单张实时帧执行 YOLO 检测，不保存图片或检测记录 |

请求使用 `multipart/form-data`：

- `image`：必填，JPEG/PNG 图片帧，最大 10 MB。
- `confidence`：可选，默认 0.25，范围 0.01–0.99。
- `iou`：可选，默认 0.45，范围 0.05–0.95。

响应示例：

```json
{
  "width": 1280,
  "height": 720,
  "detection_count": 2,
  "detections": [
    {
      "class_name": "person",
      "confidence": 0.9312,
      "bbox": [100.5, 80.2, 300.0, 480.4]
    }
  ],
  "model_name": "yolov8n.pt",
  "elapsed_ms": 23
}
```

`bbox` 为原始帧像素坐标 `[x1, y1, x2, y2]`。该接口只做推理，不写入数据库；前端约每秒发送 2 帧，且上一次请求未返回时不会继续发送。

错误：

- 400：图片为空、内容不是图片或无法解析。
- 413：单帧超过 10 MB。
- 503：模型文件不存在或加载失败。

## 用户管理

只有管理员可以访问以下接口，普通用户访问会返回 403：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/users` | 分页查询用户，可按用户名或显示名称搜索 |
| `PATCH` | `/users/{id}` | 修改显示名称、角色、启用状态 |

查询参数：`page`、`page_size`、`keyword`。

修改请求示例：

```json
{
  "display_name": "演示用户",
  "role": "user",
  "is_active": true
}
```

当前登录的管理员不能禁用或降级自己的账号，接口会返回 400。

## 数据看板

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/dashboard/overview` | 工作台汇总数据 |

响应字段：

- 总量：`total_users`、`total_datasets`、`total_experiments`、`total_detections`、`total_tracks`。
- 实验状态：`completed_experiments`、`running_experiments`、`experiments_by_status`。
- 类别分布：`detections_by_class`。
- 最近实验：`recent_experiments`（最近 5 条）。

## 系统

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/config` | 公共配置：应用版本、最大处理帧数、上传限制和允许的视频扩展名 |
| `GET` | `/health` | 健康检查，执行一次 `SELECT 1` |
| `GET` | `/` | 服务根信息，返回版本和文档地址 |

`/config` 无需登录，用于让前端跟随后端 `MAX_PROCESS_FRAMES`、`MAX_UPLOAD_MB` 和允许扩展名的配置：

```json
{
  "app_name": "RoboVision API",
  "app_version": "1.2.0",
  "max_process_frames": 300,
  "max_upload_mb": 200,
  "allowed_video_extensions": [".avi", ".mkv", ".mov", ".mp4", ".webm"]
}
```

## 状态码约定

| 状态码 | 含义 |
| --- | --- |
| 200 | 查询/更新成功 |
| 201 | 创建成功 |
| 204 | 删除成功 |
| 400 | 参数或业务规则不满足，例如文件类型错误 |
| 401 | 未登录、令牌无效或已过期 |
| 403 | 已登录但无权限，或账号被禁用 |
| 404 | 资源不存在 |
| 409 | 状态冲突，例如数据集仍被引用、实验正在运行 |
| 413 | 上传文件超过大小限制 |
| 422 | 请求字段校验失败 |
