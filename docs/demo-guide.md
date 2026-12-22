# 演示指南

本文是一份可以直接照着操作的 V1.1 现场演示脚本，按 5–8 分钟设计；业务闭环与 V1.0 相同。

## 演示前准备

1. 确认 MySQL 8 正在 `127.0.0.1:3307` 运行：

   ```bash
   mysql --protocol=TCP -h127.0.0.1 -P3307 -uroot -e "SELECT VERSION();"
   ```

2. 启动后端（在第一个终端）：

   ```bash
   cd /home/elac/RoboVision
   source .venv/bin/activate
   cd backend
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```

   健康检查应返回 `status: ok`、`database: ok`：

   ```bash
   curl http://127.0.0.1:8000/api/health
   ```

3. 启动前端（在第二个终端）：

   ```bash
   cd /home/elac/RoboVision/frontend
   npm run dev
   ```

   浏览器打开 `http://127.0.0.1:5173`。

4. 可选：准备一条新的待演示数据。种子数据已经包含：

   - 数据集 `示例视频：行人检测`（`samples/demo.mp4`，768×576，300 帧）。
   - 已完成实验 `示例实验：行人检测与跟踪`（曾以 60 帧运行，411 个检测、12 条轨迹）。
   - 账号 `admin / Admin@12345`（管理员）和 `demo / Demo@12345`（普通用户）。

## 演示流程

### 第 1 步：登录（约 30 秒）

1. 打开登录页。
2. 点击“管理员演示账号”自动填入 `admin / Admin@12345`，点击登录。
3. 说明：后端使用 bcrypt 校验密码，登录成功后签发 JWT；前端把令牌保存在 localStorage，后续请求自动携带 `Authorization: Bearer`。

### 第 2 步：工作台总览（约 45 秒）

进入 `/dashboard`，展示 KPI 卡片、类别分布环形图和最近实验列表。说明这些数字来自 MySQL 聚合查询，并通过 `/api/dashboard/overview` 返回。

### 第 3 步：上传数据集（约 1 分钟）

1. 进入“数据集”，点击“上传数据集”。
2. 填写名称，例如 `现场演示：行人视频`，选择一个 `.mp4` 文件。
3. 上传时展示进度条；完成后刷新列表，可以看到文件大小、分辨率、时长和帧数。
4. 说明：上传接口使用 `python-multipart` 接收文件，ffprobe 解析视频元数据，文件保存在 `runtime/uploads/`，数据库只保存相对路径。

### 第 4 步：创建并执行实验（约 1.5 分钟）

1. 进入“实验”，点击“新建实验”。
2. 填写实验名称，选择上一步的数据集。
3. 算法选择“YOLO + ByteTrack”；置信度 `0.25`、IoU `0.45`、最大帧数可设为 `60`。
4. 保存后点击“执行”。列表状态会先变为“运行中”，页面自动轮询刷新。
5. 说明：
   - `yolo` 只做目标检测，`yolo_bytetrack` 在检测基础上运行 ByteTrack，并生成 Track ID。
   - 实验在后台线程执行，运行时逐帧更新进度，检测结果批量写入 `detection_results`。
   - 结果视频通过 OpenCV 绘制检测框和轨迹，再由 ffmpeg 转码为浏览器可直接播放的 H.264 MP4。

### 第 5 步：查看结果（约 1.5 分钟）

进入实验详情页，依次展示：

1. 状态、处理帧数、检测数量、轨迹数量、耗时。
2. 结果视频和缩略图。
3. 类别分布和帧检测数量图表。
4. “逐帧检测记录”表格：类别、置信度、Track ID、检测框坐标；可按类别筛选、翻页。
5. 点击“下载结果视频”。

### 第 6 步：查询历史实验（约 30 秒）

回到实验列表，演示：

- 按名称关键字搜索。
- 按状态（已完成/失败等）筛选。
- 按算法和数据集筛选。
- “只看我的实验”。

### 第 7 步：用户管理（可选，约 45 秒）

以管理员身份进入“用户管理”，展示查询、修改显示名称、角色和启用状态。说明普通用户访问该接口会得到 403，管理员不能禁用或降级自己。

### 第 8 步：数据库证据（可选，约 30 秒）

在终端执行：

```bash
mysql --protocol=TCP -h127.0.0.1 -P3307 -uroot robovision -e "SHOW TABLES;"
mysql --protocol=TCP -h127.0.0.1 -P3307 -uroot robovision -e "SELECT COUNT(*) FROM detection_results;"
```

可以说明 4 张表、4 个外键、多表连接、条件查询和聚合查询均已落地；具体 SQL 见 [database-design.md](database-design.md)。

## 现场演示备选数据

如果不想现场上传，可以直接使用预置数据：

1. 以 `admin` 登录。
2. 打开“实验”，选择 `示例实验：行人检测与跟踪`。
3. 直接查看结果，或在数据集 `示例视频：行人检测` 上新建一个 60 帧实验并执行。

重新生成预置实验：

```bash
cd /home/elac/RoboVision
source .venv/bin/activate
cd backend
python scripts/download_model.py
python scripts/seed_data.py
python scripts/run_demo_experiment.py
```

## 常见问题

- **登录 401**：确认使用了正确密码，账号没有被禁用；确认后端连接的是 `robovision` 库（`backend/.env` 的端口应为 3307）。
- **上传 413**：默认单文件上限为 200 MB，可通过 `MAX_UPLOAD_MB` 调整。
- **实验一直处于运行中**：刷新页面；若后端重启，启动逻辑会把遗留的 `running` 实验标记为 `failed`，避免永久卡住。
- **视频无法播放**：检查 `runtime/results/` 文件是否存在，以及浏览器是否在请求中携带了媒体令牌；后端会用 ffmpeg 输出 H.264。
- **中文字体警告**：OpenCV 绘制视频帧中文标签时会回退到英文类别名，不影响网页界面和结果数据。
