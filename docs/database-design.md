# 数据库设计

RoboVision V1.0–V1.2 使用 MySQL 8.0，数据库字符集为 `utf8mb4`，排序规则为 `utf8mb4_unicode_ci`。V1.2 的实时相机检测不写入数据库，录制视频仍保存为数据集。正式建表脚本在 [backend/sql/schema.sql](../backend/sql/schema.sql)。

## 1. 实体关系

```mermaid
erDiagram
    USERS ||--o{ DATASETS : uploads
    USERS ||--o{ EXPERIMENTS : creates
    DATASETS ||--o{ EXPERIMENTS : used_by
    EXPERIMENTS ||--o{ DETECTION_RESULTS : contains

    USERS {
        int unsigned id PK
        varchar username UK
        varchar password_hash
        varchar display_name
        enum role
        tinyint is_active
    }

    DATASETS {
        int unsigned id PK
        varchar name
        varchar original_filename
        varchar file_path
        bigint file_size
        int unsigned frame_count
        int unsigned uploaded_by FK
    }

    EXPERIMENTS {
        int unsigned id PK
        varchar name
        int unsigned dataset_id FK
        int unsigned created_by FK
        enum status
        enum algorithm
        int unsigned detection_count
        int unsigned track_count
    }

    DETECTION_RESULTS {
        bigint unsigned id PK
        int unsigned experiment_id FK
        int unsigned frame_index
        varchar class_name
        float confidence
        float bbox_x1
        float bbox_y1
        float bbox_x2
        float bbox_y2
        int track_id
    }
```

## 2. 表结构说明

### 2.1 `users`

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `id` | `INT UNSIGNED` | PK, AUTO_INCREMENT | 用户主键 |
| `username` | `VARCHAR(50)` | NOT NULL, UNIQUE | 登录名 |
| `password_hash` | `VARCHAR(255)` | NOT NULL | bcrypt 密码哈希 |
| `display_name` | `VARCHAR(100)` | NOT NULL | 展示名称 |
| `role` | `ENUM('admin','user')` | NOT NULL, 默认 `user` | 角色 |
| `is_active` | `TINYINT(1)` | NOT NULL, 默认 1 | 是否启用 |
| `created_at` | `DATETIME` | NOT NULL | 创建时间 |
| `updated_at` | `DATETIME` | NOT NULL | 更新时间 |

- `username` 唯一约束保证不能重复注册。
- 密码只保存 bcrypt 哈希，不保存明文。
- 用户被数据集或实验引用时，使用 `RESTRICT` 防止误删历史记录。

### 2.2 `datasets`

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `id` | `INT UNSIGNED` | PK, AUTO_INCREMENT | 数据集主键 |
| `name` | `VARCHAR(120)` | NOT NULL | 数据集名称 |
| `description` | `VARCHAR(500)` | NULL | 描述 |
| `original_filename` | `VARCHAR(255)` | NOT NULL | 上传时的原始文件名 |
| `file_path` | `VARCHAR(500)` | NOT NULL | 相对 `runtime/` 的存储路径 |
| `mime_type` | `VARCHAR(100)` | NULL | 视频 MIME 类型 |
| `file_size` | `BIGINT UNSIGNED` | NOT NULL | 文件大小（字节） |
| `frame_count` | `INT UNSIGNED` | NOT NULL | 视频帧数 |
| `duration_ms` | `INT UNSIGNED` | NOT NULL | 视频时长（毫秒） |
| `width` | `INT UNSIGNED` | NOT NULL | 视频宽度 |
| `height` | `INT UNSIGNED` | NOT NULL | 视频高度 |
| `uploaded_by` | `INT UNSIGNED` | FK → `users.id`, NOT NULL | 上传者 |
| `created_at` | `DATETIME` | NOT NULL | 创建时间 |
| `updated_at` | `DATETIME` | NOT NULL | 更新时间 |

- `file_path` 只存相对路径，并通过 `resolve_stored_path()` 防止路径穿越。
- 视频元数据在上传时由 ffprobe（失败时回退 OpenCV）解析。

### 2.3 `experiments`

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `id` | `INT UNSIGNED` | PK, AUTO_INCREMENT | 实验主键 |
| `name` | `VARCHAR(150)` | NOT NULL | 实验名称 |
| `note` | `VARCHAR(500)` | NULL | 备注 |
| `dataset_id` | `INT UNSIGNED` | FK → `datasets.id`, NOT NULL | 使用的数据集 |
| `algorithm` | `ENUM('yolo','yolo_bytetrack')` | NOT NULL | 算法 |
| `status` | `ENUM('pending','running','completed','failed')` | NOT NULL, 默认 `pending` | 执行状态 |
| `confidence` | `FLOAT` | NOT NULL | 置信度阈值 |
| `iou` | `FLOAT` | NOT NULL | NMS IoU 阈值 |
| `max_frames` | `INT UNSIGNED` | NOT NULL | 最大处理帧数；应用层上限由 `MAX_PROCESS_FRAMES` 提供（默认 300） |
| `model_name` | `VARCHAR(80)` | NOT NULL | 模型文件名 |
| `total_frames` | `INT UNSIGNED` | NOT NULL | 数据集总帧数 |
| `processed_frames` | `INT UNSIGNED` | NOT NULL | 实际处理帧数 |
| `detection_count` | `INT UNSIGNED` | NOT NULL | 检测数量 |
| `track_count` | `INT UNSIGNED` | NOT NULL | 唯一轨迹数量 |
| `elapsed_ms` | `INT UNSIGNED` | NOT NULL | 处理耗时（毫秒） |
| `result_video_path` | `VARCHAR(500)` | NULL | 结果视频路径 |
| `thumbnail_path` | `VARCHAR(500)` | NULL | 缩略图路径 |
| `summary` | `JSON` | NULL | 算法摘要 |
| `error_message` | `VARCHAR(1000)` | NULL | 失败原因 |
| `created_by` | `INT UNSIGNED` | FK → `users.id`, NOT NULL | 创建者 |
| `started_at` | `DATETIME` | NULL | 开始时间 |
| `completed_at` | `DATETIME` | NULL | 完成时间 |
| `created_at` | `DATETIME` | NOT NULL | 创建时间 |
| `updated_at` | `DATETIME` | NOT NULL | 更新时间 |

- 实验通过 `status` 控制生命周期：创建后为 `pending`，执行时原子地更新为 `running`，结束后变为 `completed` 或 `failed`。
- 删除运行时状态为 `running` 的实验会被接口拒绝。
- 数据集被实验引用时，删除数据集会被接口拒绝。

### 2.4 `detection_results`

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | PK, AUTO_INCREMENT | 检测记录主键 |
| `experiment_id` | `INT UNSIGNED` | FK → `experiments.id`, NOT NULL | 所属实验 |
| `frame_index` | `INT UNSIGNED` | NOT NULL | 帧序号 |
| `class_name` | `VARCHAR(80)` | NOT NULL | 检测类别 |
| `confidence` | `FLOAT` | NOT NULL | 置信度 |
| `bbox_x1` | `FLOAT` | NOT NULL | 检测框左上角 X |
| `bbox_y1` | `FLOAT` | NOT NULL | 检测框左上角 Y |
| `bbox_x2` | `FLOAT` | NOT NULL | 检测框右下角 X |
| `bbox_y2` | `FLOAT` | NOT NULL | 检测框右下角 Y |
| `track_id` | `INT` | NULL | ByteTrack 轨迹 ID |
| `created_at` | `DATETIME` | NOT NULL | 创建时间 |

- `detection_results` 对 `experiments` 使用 `ON DELETE CASCADE`；实验详情接口在删除实验时也会显式清理检测结果。
- 未启用 ByteTrack 时，`track_id` 为 `NULL`。

## 3. 外键与约束

本设计包含 4 个外键关系：

1. `datasets.uploaded_by → users.id`（`RESTRICT`）
2. `experiments.dataset_id → datasets.id`（`RESTRICT`）
3. `experiments.created_by → users.id`（`RESTRICT`）
4. `detection_results.experiment_id → experiments.id`（`CASCADE`）

主键、非空、唯一（`users.username`）、默认值和枚举类型均在建表脚本中显式定义。

## 4. 代表性 SQL 查询

以下查询均在 V1.0–V1.2 的数据库中验证通过。

### 4.1 多表连接：实验列表

```sql
SELECT e.id, e.name, e.status, d.name AS dataset_name, u.username AS creator
FROM experiments e
JOIN datasets d ON d.id = e.dataset_id
JOIN users u ON u.id = e.created_by
ORDER BY e.created_at DESC, e.id DESC
LIMIT 10;
```

### 4.2 多表连接 + 聚合：各实验的目标类别分布

```sql
SELECT e.name AS experiment_name, r.class_name, COUNT(*) AS detections
FROM experiments e
JOIN detection_results r ON r.experiment_id = e.id
WHERE e.status = 'completed'
GROUP BY e.id, e.name, r.class_name
ORDER BY detections DESC, r.class_name;
```

### 4.3 条件筛选：帧数达到阈值且名称匹配的数据集

```sql
SELECT id, name, frame_count, file_size
FROM datasets
WHERE frame_count >= 100
  AND name LIKE '%示例%'
ORDER BY created_at DESC, id DESC;
```

### 4.4 多条件筛选：已完成的高检测量跟踪实验

```sql
SELECT id, name, status, algorithm, detection_count
FROM experiments
WHERE status = 'completed'
  AND algorithm = 'yolo_bytetrack'
  AND detection_count > 100
ORDER BY detection_count DESC, id DESC;
```

### 4.5 聚合统计：实验与检测总览

```sql
SELECT
  COUNT(*) AS total_experiments,
  SUM(status = 'completed') AS completed_experiments,
  SUM(status = 'running') AS running_experiments,
  COALESCE(SUM(detection_count), 0) AS total_detections,
  COALESCE(SUM(track_count), 0) AS total_tracks
FROM experiments;
```

## 5. 代码对应关系

| 功能 | 主要实现 |
| --- | --- |
| ORM 实体和关系 | [backend/app/models/entities.py](../backend/app/models/entities.py) |
| 建表脚本 | [backend/sql/schema.sql](../backend/sql/schema.sql) |
| 建表入口 | [backend/scripts/init_db.py](../backend/scripts/init_db.py) |
| 种子数据 | [backend/scripts/seed_data.py](../backend/scripts/seed_data.py) |
| 数据看板聚合 | [backend/app/api/dashboard.py](../backend/app/api/dashboard.py) |
| 实验筛选、检测与统计查询 | [backend/app/api/experiments.py](../backend/app/api/experiments.py) |
| 数据集条件查询 | [backend/app/api/datasets.py](../backend/app/api/datasets.py) |
