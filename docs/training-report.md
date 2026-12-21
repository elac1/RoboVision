# RoboVision V1.0 项目综合实训报告

- 项目名称：RoboVision——面向机器人应用的视觉感知与目标跟踪系统
- 版本：V1.0
- 完成日期：2026-12-21
- 作者：RoboVision 项目组

## 一、项目概述

RoboVision 是一个面向机器人应用场景的视觉感知与目标跟踪系统。V1.0 阶段以《项目综合实训 2》的数据库与 Web 综合训练为背景，在一周内独立完成了一个包含 MySQL 数据库、FastAPI 后端和 Vue 3 前端的视觉实验平台。

系统以“视频上传 → 视觉实验配置 → YOLO 目标检测 / ByteTrack 多目标跟踪 → 结果查看 → 实验记录查询”为主业务闭环，同时提供用户与权限管理、数据看板、影片与检测结果播放、统计图表等能力。

![工作台总览](images/dashboard.png)

![实验详情](images/experiment-detail.png)

## 二、需求分析

### 2.1 用户角色

| 角色 | 权限 |
| --- | --- |
| 普通用户 | 注册/登录；上传和管理自己的数据集；创建、执行、查看和管理自己的实验；查看所有实验与结果 |
| 管理员 | 拥有普通用户能力；可查看、修改用户角色与启用状态；可管理其他用户的数据集和实验 |

管理员不能禁用或降级当前登录的自己，避免系统失去可用的管理员账号。

### 2.2 功能需求

1. **用户认证**：注册、登录、令牌刷新、获取当前用户；JWT 鉴权与 bcrypt 密码哈希。
2. **数据集管理**：上传视频、解析分辨率/帧数/时长、编辑描述、删除、播放原始视频。
3. **视觉实验管理**：创建实验、配置算法/置信度/IoU/最大帧数、执行、取消查询、查看进度。
4. **目标检测与跟踪**：YOLO 逐帧检测；可选 ByteTrack 生成 Track ID；绘制检测框并输出结果视频。
5. **结果分析**：检测数量、类别分布、帧分布、轨迹数量、处理耗时、逐帧检测记录。
6. **数据看板**：总用户数、数据集数、实验数、检测数、轨迹数、类别分布、最近实验。
7. **用户管理**：管理员分页查看用户、搜索、修改显示名称、角色和启用状态。

### 2.3 非功能需求

- 前后端分离，接口使用 JSON；媒体资源支持浏览器直接播放。
- 密码不落库明文，令牌有效期可控。
- 文件存储与数据库记录分离，文件路径使用相对路径并防止路径穿越。
- 实验在后台线程执行，避免阻塞 API 请求；服务重启后自动清理遗留的 `running` 状态。
- 数据库使用 utf8mb4 与显式外键约束。
- 界面支持桌面端和移动端，不出现横向溢出。

### 2.4 验收指标对照

| 实训要求 | 项目实现 |
| --- | --- |
| ≥3 张关联表、≥2 个外键 | 4 张表、4 个外键（见第三章） |
| ≥3 个页面 | 登录、注册、工作台、数据集、实验列表、实验详情、用户管理，共 7 个页面 |
| ≥2 个可交互表单并校验 | 登录、注册、上传数据集、新建实验、编辑用户等 |
| ≥3 个业务实体、≥2 种角色 | 用户、数据集、实验、检测结果；管理员/普通用户 |
| ≥5 个功能点 | 认证、数据集、实验、检测跟踪、结果分析、看板、用户管理 |
| CRUD 齐全 | 数据集与实验支持创建、查询、修改、删除；用户支持查询与修改 |
| ≥2 个多表连接、≥2 个条件查询、≥1 个聚合 | 见 `database-design.md` 与各 API |
| 源码、建表脚本、测试数据、报告、演示 | 仓库、`backend/sql/schema.sql`、种子脚本、本报告、`demo-guide.md` |

## 三、系统设计

### 3.1 总体架构

```mermaid
flowchart LR
    U[浏览器] -->|Vue 3 + Element Plus| F[前端 SPA]
    F -->|Axios / REST| B[FastAPI 后端]
    B -->|SQLAlchemy + PyMySQL| M[(MySQL 8)]
    B -->|上传/结果文件| R[(runtime/)]
    B -->|推理| V[YOLO / ByteTrack]
    B -->|ffprobe/ffmpeg| FF[媒体工具]
```

- 前端：Vue 3、Vue Router、基于 `reactive` 的轻量认证 Store、Axios、Element Plus、ECharts、Vite。
- 后端：FastAPI、SQLAlchemy 2、Pydantic Settings、PyJWT、bcrypt、Ultralytics YOLO、OpenCV。
- 数据库：MySQL 8.0.46，utf8mb4 字符集。
- 运行时文件：`runtime/` 下的上传文件、结果视频、缩略图、模型文件与 Ultralytics 配置。

### 3.2 数据库设计

数据库包含 4 张表：

- `users`：用户、角色、启用状态。
- `datasets`：视频数据集元数据和上传者。
- `experiments`：实验配置、状态、进度和结果摘要。
- `detection_results`：逐帧检测框、类别、置信度与 Track ID。

外键关系：

- `datasets.uploaded_by → users.id`
- `experiments.dataset_id → datasets.id`
- `experiments.created_by → users.id`
- `detection_results.experiment_id → experiments.id`

实验删除时详情接口同步清理检测结果，数据集被实验引用时禁止删除，运行中的实验禁止删除或重复执行。详细表结构、ER 图和 SQL 示例见 [database-design.md](database-design.md)。

### 3.3 接口设计

后端前缀为 `/api`，认证使用 Bearer JWT；媒体资源额外支持 `?token=`，以适配 `<video>`、`<img>` 的资源加载方式。主要接口包括：

- `/auth/*`：注册、登录、刷新、当前用户。
- `/datasets/*`：上传、列表、详情、视频、编辑、删除。
- `/experiments/*`：创建、列表、详情、执行、视频、缩略图、检测记录、统计。
- `/users/*`：管理员用户管理。
- `/dashboard/overview`：工作台聚合数据。
- `/health`：数据库健康检查。

完整字段、查询参数与错误码见 [api.md](api.md)。

## 四、核心实现

### 4.1 认证与权限

- 密码使用 bcrypt 生成哈希，数据库不保存明文。
- 登录后签发 JWT，包含用户名、角色、签发时间与过期时间。
- 依赖注入 `get_current_user` 校验令牌和账号启用状态；`require_admin` 拒绝普通用户访问管理接口。
- 媒体接口提供 `get_media_user`，允许从查询参数读取令牌。

### 4.2 数据集上传与视频解析

上传接口使用 `multipart/form-data` 接收视频，校验扩展名和大小，先写入 `.part` 临时文件，完成后原子替换到 `runtime/uploads/`。随后调用 ffprobe 解析分辨率、帧数和时长，解析失败时回退 OpenCV，最后写入数据库。读取文件时只接受相对 `runtime/` 的路径，并用路径校验阻止路径穿越。

### 4.3 实验状态机与后台执行

实验状态流转：

```text
pending → running → completed
                  ↘ failed
failed → running（允许重新执行）
```

- 创建实验时默认 `pending`。
- 执行接口使用条件更新原子地把 `pending/failed` 置为 `running`，避免重复点击造成并发执行。
- 后台线程逐帧处理，定期更新 `processed_frames`，批量写入检测记录。
- 完成时写入结果视频、缩略图、摘要、耗时和各类统计；异常时写入 `failed` 和 `error_message`。
- 服务重启时会执行 `mark_interrupted_experiments()`，把遗留的 `running` 实验标记为失败。

### 4.4 视觉处理流程

`vision.process_video` 的主要流程：

1. 加载 YOLO 模型（默认 `yolov8n.pt`）。
2. OpenCV 读取视频帧，按 `max_frames` 截断。
3. `yolo` 模式执行目标检测；`yolo_bytetrack` 模式使用 Ultralytics 的 ByteTrack tracker 进行跨帧关联。
4. 绘制检测框、类别和 Track ID，生成结果视频与缩略图。
5. 汇总类别分布、帧分布、检测数、唯一轨迹数和推理耗时。

OpenCV 写入的结果视频通过 ffmpeg 转码为 H.264 MP4，保证浏览器可直接播放。网页上的中文标签使用 HTML 文本渲染；视频帧内的类别优先使用英文类别名，避免无中文字体时出现乱码。

### 4.5 前端页面

- **登录/注册**：表单校验、演示账号快捷填充、登录后按 `redirect` 跳转。
- **工作台**：KPI、类别分布环形图、最近实验。
- **数据集**：搜索、分页、上传进度、视频预览、编辑和删除。
- **实验**：创建表单、状态/算法/数据集筛选、运行与查看详情。
- **实验详情**：自动轮询进度、结果视频下载、类别与帧图表、检测记录分页。
- **用户管理**：管理员查看/搜索用户，编辑名称、角色和启用状态。

## 五、测试与验证

### 5.1 后端自动化测试

测试使用独立数据库 `robovision_test`，每个用例开始前重建表。全部测试集中在 `backend/tests/`：

- `test_auth_api.py`：健康检查、根路由、注册/登录/刷新/当前用户、禁用账号登录、管理员用户管理与自我保护。
- `test_dataset_experiment_api.py`：上传与列表、非法文件、权限、删除约束、实验运行、检测分页、统计、媒体访问、看板、失败状态记录、权限控制。
- `test_vision_service.py`：真实 YOLO 检测与 ByteTrack 跟踪流程、未知算法拒绝。

运行结果：

```text
12 passed in 5.06s
```

### 5.2 前端与端到端验证

- `npm run build`：2273 个模块构建成功，产物输出到 `frontend/dist/`。
- 浏览器路由冒烟：`/dashboard`、`/datasets`、`/experiments`、`/experiments/1`、`/users` 均正常渲染，运行时异常与控制台错误为空。
- 完整流程脚本：管理员登录 → 上传 `samples/demo.mp4` → 创建实验 → 执行 5 帧 ByteTrack 跟踪 → 查看结果视频与详情 → 清理测试数据，全部通过。
- 390px 宽度移动端检查：登录、工作台、数据集、实验、实验详情、用户管理均无横向溢出，移动端侧栏按钮可用。

### 5.3 演示数据验证

种子数据包含数据集 `示例视频：行人检测`（768×576，300 帧）。示例实验以 60 帧、YOLO+ByteTrack、置信度 0.25、IoU 0.45 运行，结果为：

- 处理帧数：60
- 检测数量：411
- 唯一轨迹数量：12
- 处理耗时：约 2284 ms

## 六、运行与演示

1. 启动 MySQL 8（本地开发实例端口 3307）。
2. 后端：`cd backend && uvicorn app.main:app --host 127.0.0.1 --port 8000`。
3. 前端：`cd frontend && npm run dev`。
4. 浏览器访问 `http://127.0.0.1:5173`。
5. 使用 `admin / Admin@12345` 或 `demo / Demo@12345` 登录。
6. 按 [demo-guide.md](demo-guide.md) 完成现场演示。

项目安装、数据库初始化、模型下载和种子数据脚本见 [README](../README.md)。

## 七、问题与解决

| 问题 | 原因 | 解决方式 |
| --- | --- | --- |
| 系统自带 MySQL 9.7 无法用管理员账号连接 | 环境内未建立可用的 root 连接 | 在项目内运行 MySQL 8.0.46 本地实例，应用账号和测试库单独创建 |
| MySQL 数据目录放在隐藏目录时启动失败 | 本地实例对隐藏数据目录兼容性差 | 改用 `runtime/mysql-data` 作为数据目录 |
| Ultralytics 自动安装 `lap` 并写入全局配置 | 首次跟踪时依赖缺失 | 固定 `lap==0.5.14`，通过 `YOLO_CONFIG_DIR` 将配置放到 `runtime/` |
| `pytest` 从 `backend/` 启动时报 `No module named app` | 测试入口的 `sys.path` 不包含 `backend/` | 在 `conftest.py` 显式加入后端根目录，并在 README 中保持统一运行方式 |
| 前端测试无法判断上传对话框已关闭 | Element Plus 的对话框关闭后仍保留在 DOM 中 | 改为等待对话框中的实际内容消失，而不是等待 `.el-dialog` 节点消失 |
| 浏览器控制台 404 favicon | 页面未配置图标 | 添加 `frontend/public/favicon.svg` 并在 `index.html` 中声明 |
| 视频帧中文字体缺失 | 容器内没有可用中文字体 | 页面展示中文，视频帧内回退为英文类别名 |

## 八、总结与展望

V1.0 完成了一个从视觉算法到 Web 平台、从 MySQL 数据建模到前端交互的完整纵向切片，满足实训的数据库、页面、表单、角色、CRUD、SQL 查询和展示要求。系统结构按 API、服务、数据访问和前端页面分层，视觉算法封装在 `vision.py` 中，便于后续替换模型和接入新的跟踪算法。

后续按项目规划推进：

- **V2.0**：引入自定义数据集与训练，增加多模型对比和检测/跟踪评测指标。
- **V3.0**：接入 RGB-D 相机，完成像素到三维坐标的转换、点云与位姿估计。
- **V4.0**：封装 ROS2 节点，使用 TF2 发布检测、跟踪与三维定位结果。
- **V5.0**：探索 VLM、开放词汇检测以及视觉与任务规划的结合。

详细路线图见 [project-plan.md](project-plan.md)。
