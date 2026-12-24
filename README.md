# RoboVision

**面向机器人应用的共享视觉实验平台。**

RoboVision 以计算机视觉为核心，从 OpenCV 图像处理、YOLO 目标检测和 ByteTrack 多目标跟踪起步，通过共享 Web 平台统一管理数据集、视觉实验、实时相机检测和结果分析。当前仓库完成 **V1.2：增加浏览器实时相机输入与共享数据集录制**，后续将按规划逐步扩展到三维视觉、ROS2 与真实机器人集成。

> 平台定位：所有登录用户共享查看数据集与实验记录；普通用户可以创建并管理自己上传的数据集和实验，管理员可以管理用户并操作全部记录。
>
> 完整的长期路线图见 [docs/project-plan.md](docs/project-plan.md)，V1.0 验收记录见 [docs/v1.0-acceptance.md](docs/v1.0-acceptance.md)，V1.1 验收记录见 [docs/v1.1-acceptance.md](docs/v1.1-acceptance.md)，V1.2 验收记录见 [docs/v1.2-acceptance.md](docs/v1.2-acceptance.md)。

![RoboVision 工作台](docs/images/dashboard.png)

![RoboVision 实验详情](docs/images/experiment-detail.png)

## V1.0 已实现能力

| 模块 | 能力 |
| --- | --- |
| 账号与角色 | 注册、登录、JWT 鉴权、令牌刷新；`admin` / `user` 两类角色；所有登录用户共享查看数据集与实验，管理员可管理用户、启用或禁用账号 |
| 视频数据集 | 上传视频、解析分辨率/帧数/时长、在线预览、关键词查询、修改信息、删除 |
| 实验管理 | 创建实验、选择数据集与算法、设置置信度/IoU/最大帧数、执行、停止条件校验、重跑失败实验、编辑、删除 |
| 视觉处理 | YOLOv8n 目标检测、ByteTrack 多目标跟踪、OpenCV 视频读写与结果绘制、ffmpeg 转码、后台线程执行与进度更新 |
| 结果分析 | 结果视频、缩略图、逐帧检测记录、类别分布、轨迹数量、处理帧数、处理耗时、下载结果 |
| 数据看板 | 用户/数据集/实验/检测/轨迹汇总、实验状态分布、目标类别分布、最近实验 |
| 工程化 | 分层后端、MySQL 四表设计、建表脚本、种子数据、Pytest 测试、Vue 3 前端、接口文档 |

完整业务闭环：

**登录 → 上传视频 → 创建实验并选择算法 → 执行检测与跟踪 → 查看结果与统计 → 保存实验记录 → 查询历史实验。**

## V1.1 稳定性与性能改进

V1.1 不扩大业务范围，重点补齐 V1.0 遗留的可靠性与首屏性能问题：

- 结果视频不可用时显示明确错误提示，并可重新运行或重新加载；
- 实验列表与实验详情轮询增加防重叠保护，避免慢请求堆积；
- 最大处理帧数统一由后端 `MAX_PROCESS_FRAMES` 配置，并通过 `/api/config` 透传给前端；
- 服务启动时清理未被任何实验引用的结果视频和缩略图；
- 主布局与页面采用路由懒加载，ECharts 改为按需注册，降低图表 chunk 体积。

## V1.2 实时相机输入

- 新增 `/camera` 页面：浏览器摄像头设备选择、实时预览、YOLO 单帧检测和检测框叠加。
- 可调置信度与 IoU 阈值，显示检测结果、推理耗时和实时状态；实时检测只用于预览，不写入实验或检测记录。
- 实时预览支持水平镜像切换，镜像时检测框会同步翻转并保持与画面对齐；镜像仅影响预览，录制仍保存摄像头原始画面。
- 支持将摄像头画面录制为 WebM/MP4 并保存为共享数据集，其他登录用户可以像使用上传视频一样基于它创建实验。
- 摄像头权限不足、无设备、设备被占用、模型缺失和网络异常均有页面级提示。
- 视频探测支持没有容器时长和帧数的浏览器录制 WebM：逐帧计数并估算时长，保证录制视频可以正常上传和评测。

## 页面

| 页面 | 路由 | 说明 |
| --- | --- | --- |
| 登录 | `/login` | 账号登录，提供管理员和演示账号快捷填充 |
| 注册 | `/register` | 注册普通用户 |
| 工作台 | `/dashboard` | 实验概览、状态分布、类别分布、最近实验 |
| 数据集 | `/datasets` | 视频上传、预览、查询、修改、删除 |
| 实验中心 | `/experiments` | 创建实验、运行、查询、编辑、删除 |
| 实验详情 | `/experiments/:id` | 结果视频、指标、图表、逐帧检测记录、下载 |
| 实时相机 | `/camera` | 浏览器摄像头预览、实时 YOLO 检测、录制并保存为共享数据集 |
| 用户管理 | `/users` | 仅管理员可见，支持搜索、角色调整、启用/禁用 |

前端路由守卫会在未登录时跳转到 `/login`，管理员页面还会额外校验角色；后端接口同时做权限校验，不依赖前端隐藏。

## 系统架构

```mermaid
flowchart LR
    Web[Vue 3 + Element Plus + ECharts] -->|REST /api| API[FastAPI]
    Camera[浏览器摄像头] -->|单帧 /api/vision/detect-frame| API
    Camera -->|录制视频 /api/datasets| API
    API --> DB[(MySQL 8)]
    API --> Storage[Runtime 文件存储]
    API --> Runner[实验执行器]
    Runner --> Vision[视觉服务]
    Vision --> YOLO[YOLOv8n 检测]
    Vision --> BT[ByteTrack 关联]
    Vision --> CV[OpenCV + ffmpeg]
```

- 前端通过 Vite 代理访问 `/api`。
- 后端按 `core / models / schemas / api / services` 分层。
- 视频上传后落到 `runtime/uploads`，实验结果落到 `runtime/results`。
- 实验由后台线程执行，状态从 `pending → running → completed / failed` 更新。
- 服务重启时，遗留的 `running` 实验会被标记为失败，避免状态悬挂。

## 技术栈

| 层 | 技术 |
| --- | --- |
| 前端 | Vue 3、Vue Router、Element Plus、ECharts、Axios、Vite |
| 采集 | 浏览器 getUserMedia、MediaRecorder |
| 后端 | FastAPI、SQLAlchemy 2、Pydantic Settings、PyMySQL、JWT、bcrypt |
| 数据库 | MySQL 8.0 |
| 视觉 | OpenCV、Ultralytics YOLOv8、ByteTrack、ffmpeg |
| 测试 | Pytest、FastAPI TestClient / httpx |

## 项目结构

```text
RoboVision/
├── backend/
│   ├── app/
│   │   ├── api/                 # 认证、数据集、实验、实时视觉、用户、看板、系统路由
│   │   ├── core/                # 配置、数据库连接、密码与 JWT
│   │   ├── models/              # SQLAlchemy 实体模型
│   │   ├── schemas/             # Pydantic 请求/响应模型
│   │   └── services/            # 文件存储、视频解析、视觉处理、执行器
│   ├── scripts/                 # 建库、种子数据、下载模型、示例实验
│   ├── sql/schema.sql           # MySQL 建表脚本
│   ├── tests/                   # 接口与视觉服务测试
│   ├── weights/                 # 本地模型权重（不提交 Git）
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/
│   ├── src/
│   │   ├── api/                 # Axios 客户端
│   │   ├── components/          # 通用组件
│   │   ├── layouts/             # 后台布局
│   │   ├── router/              # 路由与守卫
│   │   ├── stores/              # 登录状态
│   │   ├── styles/              # 全局样式
│   │   ├── utils/               # 格式化工具
│   │   └── views/               # 页面与实时相机页面
│   ├── public/
│   └── package.json
├── docs/
│   ├── project-plan.md          # 长期项目规划
│   ├── database-design.md       # 数据库设计与 SQL 查询
│   ├── api.md                   # 接口说明
│   ├── demo-guide.md            # 5–8 分钟演示脚本
│   ├── v1.0-acceptance.md       # V1.0 验收记录
│   ├── v1.1-acceptance.md       # V1.1 验收记录
│   ├── v1.2-acceptance.md       # V1.2 验收记录
│   └── images/                  # 页面截图
├── scripts/                     # 一键启动与停止脚本
├── samples/demo.mp4             # 自带示例视频
├── runtime/                     # 上传、结果、测试临时文件（不提交 Git）
├── .env.example
└── README.md
```

## 快速开始

已在 Linux 下使用 Python 3.11、Node.js 24、MySQL 8.0.46 和 ffmpeg 验证。

> 已完成下面的首次安装和数据库初始化？在项目根目录运行 `./scripts/start.sh` 即可启动全部服务，见“一键启动与停止”。

### 1. 准备数据库

```sql
CREATE DATABASE IF NOT EXISTS robovision
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'robovision'@'localhost' IDENTIFIED BY 'robovision123';
CREATE USER IF NOT EXISTS 'robovision'@'127.0.0.1' IDENTIFIED BY 'robovision123';

GRANT ALL PRIVILEGES ON robovision.* TO 'robovision'@'localhost';
GRANT ALL PRIVILEGES ON robovision.* TO 'robovision'@'127.0.0.1';
FLUSH PRIVILEGES;
```

生产或公开演示环境请替换默认密码，并使用至少 32 字节的随机 `JWT_SECRET_KEY`。

### 2. 准备环境配置

```bash
cp .env.example backend/.env
# 编辑 backend/.env 中的 DATABASE_URL、JWT_SECRET_KEY
```

`.env.example` 默认连接 `127.0.0.1:3306`。如果 MySQL 使用其他端口，请同步修改 `DATABASE_URL`。

可生成随机密钥：

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 3. 安装后端依赖

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip

# 可选：先装 CPU 版 PyTorch，避免下载 CUDA 大包
pip install torch==2.16.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu

pip install -r backend/requirements.txt
# 开发/测试环境额外安装
pip install -r backend/requirements-dev.txt
```

### 4. 初始化数据库与演示数据

```bash
cd backend
python scripts/init_db.py        # 建表
python scripts/seed_data.py      # admin/demo 账号 + 示例视频数据集
python scripts/download_model.py # 下载 YOLOv8n 权重到 backend/weights/
python scripts/run_demo_experiment.py  # 可选：生成一条配套示例实验
```

`run_demo_experiment.py` 会用自带示例视频处理前 60 帧，生成一条可直接在页面查看的检测与跟踪记录。若只需要从零体验，可以跳过。

### 5. 启动后端

```bash
# 仍在项目的 backend 目录，且虚拟环境已激活
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API 地址：`http://127.0.0.1:8000/api`
- Swagger 文档：`http://127.0.0.1:8000/docs`
- 健康检查：`http://127.0.0.1:8000/api/health`

### 6. 启动前端

另开一个终端：

```bash
cd frontend
npm install
npm run dev
```

访问：`http://127.0.0.1:5173`

### 7. 演示账号

| 角色 | 用户名 | 密码 |
| --- | --- | --- |
| 管理员 | `admin` | `Admin@12345` |
| 普通用户 | `demo` | `Demo@12345` |

首次使用建议修改演示账号密码。所有登录用户共享查看数据集与实验结果；普通用户可以创建数据集和实验，并修改或删除自己创建的内容；管理员还可以管理用户并操作所有人的记录。

### 8. 一键启动与停止（完成首次配置后）

完成第 1–4 步的数据库初始化与后端依赖安装，并在 `frontend` 目录执行第 6 步中的 `npm install`（无需执行 `npm run dev`）后，可以在项目根目录直接启动全部服务：

```bash
./scripts/start.sh
```

脚本会按顺序处理：

1. 检查 `.venv`、前端依赖、`backend/.env` 和基础命令；
2. 读取 `DATABASE_URL`：如果 MySQL 端口未监听，且本机存在项目自带的 MySQL（`.local/mysql8` 与 `runtime/mysql-data`），自动启动它；否则复用已有 MySQL；
3. 启动 FastAPI 与 Vite，等待健康检查通过；
4. 检测到图形桌面时打开浏览器，并输出访问地址、演示账号和日志目录；
5. 启动完成后脚本会保持运行，按 `Ctrl+C` 停止本次启动的服务。

再次执行会复用已经运行的服务，不会重复启动。脚本不负责安装依赖、创建数据库和下载模型。

日志写入 `logs/`：`backend.log`、`frontend.log`、`mysql-local.log`。

如果启动脚本被异常终止（例如终端被强制关闭），可以使用下面的命令兜底清理由脚本拉起的服务：

```bash
./scripts/stop.sh
```

- 后端和前端通过 `.run/backend.pid`、`.run/frontend.pid` 识别和停止；
- MySQL 只有在由 `start.sh` 启动时才会停止（`.run/mysql.started-by-script`），否则保持运行；
- 不希望自动打开浏览器时，可使用 `ROBOVISION_NO_BROWSER=1 ./scripts/start.sh`。

## 使用说明

- 支持上传 `.mp4`、`.avi`、`.mov`、`.mkv`、`.webm`，默认大小上限 200 MB。
- 实时相机页面位于 `/camera`，浏览器需要允许摄像头权限。`getUserMedia` 只在 `localhost` 或 HTTPS 页面可用；远程部署时请配置 HTTPS。
- 实时检测通过 `POST /api/vision/detect-frame` 发送单帧图片，不会写入实验或检测记录；录制完成的视频保存后进入数据集列表，可被所有登录用户用于创建实验。
- 浏览器录制格式取决于浏览器支持，通常为 WebM；后端会自动探测没有容器时长信息的录制文件。
- 实验算法可选：
  - `YOLO 目标检测`：只做检测，不分配跟踪 ID。
  - `YOLO + ByteTrack`：检测后做多目标跟踪，记录 Track ID。
- 单次实验默认最多处理 300 帧；上限由 `backend/.env` 的 `MAX_PROCESS_FRAMES` 控制，前端通过 `GET /api/config` 获取并同步，数值越大耗时越长。
- 处理结果视频会同时保存缩略图、逐帧检测结果和类别/轨迹统计。
- 数据集仍被实验引用时不能删除；正在运行的实验不能删除或重复执行。

## 数据库与接口

- 数据库设计、ER 图和示例 SQL：[docs/database-design.md](docs/database-design.md)
- 建表脚本：[backend/sql/schema.sql](backend/sql/schema.sql)
- 接口说明：[docs/api.md](docs/api.md)
- 现场演示脚本：[docs/demo-guide.md](docs/demo-guide.md)
- 实训报告：[docs/training-report.md](docs/training-report.md)
- 长期规划：[docs/project-plan.md](docs/project-plan.md)
- V1.1 验收记录：[docs/v1.1-acceptance.md](docs/v1.1-acceptance.md)
- V1.2 验收记录：[docs/v1.2-acceptance.md](docs/v1.2-acceptance.md)

数据表共 4 张：`users`、`datasets`、`experiments`、`detection_results`，包含 4 个外键关系，满足多表关联、条件查询与聚合统计需求。

## 测试

测试使用独立的 `robovision_test` 数据库，并会在每个测试开始时重建表。请先创建测试库并授权：

```sql
CREATE DATABASE IF NOT EXISTS robovision_test
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

GRANT ALL PRIVILEGES ON robovision_test.* TO 'robovision'@'127.0.0.1';
GRANT ALL PRIVILEGES ON robovision_test.* TO 'robovision'@'localhost';
FLUSH PRIVILEGES;
```

运行：

```bash
cd backend
pytest -q
```

当前测试覆盖健康检查、注册/登录/刷新、管理员用户管理等认证流程，也覆盖数据集上传、权限、媒体访问、实验运行与统计、错误状态、配置透传、孤儿结果清理、HEVC 预览转码、浏览器录制 WebM 探测、实时相机单帧检测和视觉服务核心逻辑。当前基线为 **22 项通过**。

> 测试会清空 `robovision_test` 中的业务表。不要把 `TEST_DATABASE_URL` 指向正式库。若测试端口不是 3307，可通过环境变量覆盖：
>
> ```bash
> TEST_DATABASE_URL='mysql+pymysql://robovision:robovision123@127.0.0.1:3306/robovision_test?charset=utf8mb4' pytest -q
> ```

## 常见问题

### 启动实验后立即失败

先确认模型文件存在：

```bash
ls -lh backend/weights/yolov8n.pt
```

如果不存在，在 `backend` 目录执行：

```bash
python scripts/download_model.py
```

### 数据库连接失败

检查 `backend/.env` 中的 `DATABASE_URL`、MySQL 端口、用户名密码，以及 `robovision` 用户是否有对应主机的权限。V1.0–V1.2 使用 MySQL 8.0 验证。

### 视频处理失败

确认系统可执行 `ffmpeg` 和 `ffprobe`：

```bash
ffmpeg -version
ffprobe -version
```

ByteTrack 所需的 `lap` 已固定在 `requirements.txt` 中，重新安装依赖即可。

### 前端构建提示 chunk 过大

ECharts 已改为按需注册，图表 chunk 体积已明显下降。Vite 仍可能提示主入口 chunk 较大，主要来自 Element Plus；这不影响构建和运行，后续可在 V2.0 继续做组件级按需引入。

### 摄像头无法打开

- 确认当前页面使用 `http://localhost:5173` 或 HTTPS；浏览器通常不会在普通 HTTP 远程页面上授予摄像头权限。
- 在浏览器地址栏的站点设置中允许摄像头访问，并关闭其他占用摄像头的程序。
- 设备选择和预览正常、但检测失败时，确认 `backend/weights/yolov8n.pt` 存在且后端可以访问模型。
- 当前环境没有物理摄像头时，可以用 Chrome 的虚拟摄像头参数验证页面流程：

```bash
google-chrome --use-fake-device-for-media-stream \
  --use-fake-ui-for-media-stream \
  --use-file-for-fake-video-capture=/path/to/video.y4m
```

## 版本与路线

- **V1.0**：视觉实验平台、YOLO 检测、ByteTrack 跟踪、结果分析、角色与 CRUD。
- **V1.1**：结果视频错误提示、轮询防重叠、最大帧数配置统一、孤儿结果清理、路由懒加载与 ECharts 拆包。
- **V1.2（当前）**：浏览器实时相机输入、实时 YOLO 单帧检测、录制视频保存为共享数据集、无时长 WebM 探测。
- **V2.0**：视觉算法能力增强、模型对比与评测体系。
- **V3.0**：RGB-D 深度相机、三维定位与点云。
- **V4.0**：ROS2 节点与真实机器人集成。
- **V5.0**：视觉语言模型、开放词汇检测与具身智能扩展。

详见 [docs/project-plan.md](docs/project-plan.md)。

## 致谢

项目使用了 [Ultralytics](https://github.com/ultralytics/ultralytics)、[ByteTrack](https://github.com/ifzhang/ByteTrack)、[OpenCV](https://opencv.org/)、[FastAPI](https://fastapi.tiangolo.com/)、[Vue](https://vuejs.org/) 和 [Element Plus](https://element-plus.org/) 等开源项目。
