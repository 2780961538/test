# 图片处理API服务（FastAPI + Celery 版）

## 项目简介
本项目是一套基于 **FastAPI + Celery + Redis + MySQL** 构建的高性能图片处理解决方案，支持图片上传、同步处理、异步任务调度及结果查询。核心通过调用 SiliconFlow 视觉模型对图片内容进行结构化描述，适配小图片即时处理、大图片批量异步处理等多场景需求，同时具备完善的日志记录、格式验证和跨系统兼容能力。


## 核心功能
- 📤 **智能上传校验**：自动验证图片格式（JPG/PNG/WebP/BMP）和大小（默认10MB），生成唯一`file_id`，本地存储+数据库记录双保障
- ⚡ **双模式处理机制**：
  - 同步处理：阻塞式调用，即时返回模型描述结果（适合小图片/低并发场景）
  - 异步处理：Celery 任务队列调度，非阻塞返回`task_id`，支持状态轮询（适合大图片/高并发场景，失败自动重试3次）
- 📊 **全链路结果查询**：
  - 按`file_id`查询图片上传信息、处理状态及结果
  - 按`task_id`查询异步任务状态（PENDING/RUNNING/SUCCESS/FAILURE）
- 📝 **日志持久化**：按日期切割日志文件，记录请求明细、错误信息、模型调用耗时等关键数据
- 🔧 **跨系统适配**：自动兼容 Windows/macOS/Linux，处理路径分隔符、Celery 进程池差异（Windows用solo，Linux/macOS用gevent）
- 

## 一、项目代码目录结构
module-10-image-port/                  # 项目根目录
├── app/                               # 核心应用代码
│   ├── __init__.py                    # FastAPI应用创建与初始化
│   ├── config.py                      # 全局配置管理（数据库、Redis、路径等）
│   ├── database.py                    # MySQL数据库操作类（CRUD实现）
│   ├── routes.py                      # API路由定义（上传/处理/查询接口）
│   ├── services.py                    # 业务服务层（日志服务、模型调用）
│   ├── utils.py                       # 工具函数（图片编码、格式验证等）
│   ├── tasks/                         # Celery异步任务模块
│   │   ├── __init__.py                # Celery实例初始化配置
│   │   └── tasks.py                   # 异步图片处理任务定义
│   └── static/                        # 静态资源目录
│       └── images/                    # 图片静态访问目录（通过FastAPI挂载）
├── uploads/                           # 图片上传存储目录（自动创建）
├── logs/                              # 日志文件目录（按日期分割，自动创建）
├── test_img/                          # 测试图片目录（存放示例图片）
├── celery_worker.py                   # Celery Worker启动脚本
├── run.py                             # API服务启动入口（UVicorn配置）
├── test_image_processing.py           # 自动化测试脚本（全流程测试用例）
├── requirements.txt                   # 项目依赖列表
├── .env                               # 本地环境变量配置（私有，不上传Git）
├── env.example                        # 环境变量示例（公开，供参考配置）
└── README.md                          # 项目说明文档
## 二、核心文件说明

### 1. 应用入口文件

#### `app/__init__.py`
- 功能：创建并配置FastAPI应用实例
- 主要内容：
  - 初始化FastAPI应用，设置标题、版本和描述
  - 配置CORS跨域支持
  - 挂载静态图片目录（支持浏览器直接访问）
  - 注册API路由
  - 定义健康检查接口
  - 实现服务启动事件（初始化日志）

#### `run.py`
- 功能：API服务启动脚本
- 主要特性：
  - 自动将项目根目录添加到Python路径
  - 根据操作系统自动调整UVicorn进程数（Windows单进程）
  - 显示服务启动信息（地址、文档地址、模型信息等）
  - 支持热重载（开发环境）

#### `celery_worker.py`
- 功能：Celery Worker启动脚本
- 主要特性：
  - 自动适配操作系统（Windows使用solo进程池，Linux/macOS使用gevent）
  - 配置并发数（默认4）和日志级别
  - 处理Worker启动异常和手动停止信号

### 2. 配置与核心服务

#### `app/config.py`
- 功能：全局配置管理中心
- 主要内容：
  - 定义`Settings`类，使用Pydantic管理配置
  - 包含API基础配置（地址、端口、前缀）
  - 数据库配置（MySQL连接信息）
  - Redis配置（Celery依赖）
  - 模型配置（SiliconFlow API令牌、支持格式等）
  - 路径配置（上传目录、日志目录等）
  - 自动创建所需目录（uploads/logs等）

#### `app/database.py`
- 功能：数据库操作封装
- 主要功能：
  - 建立和关闭数据库连接
  - 图片信息查询（`get_image`）
  - 插入图片记录（`insert_image`）
  - 更新图片处理结果（`update_image_processing_result`）
  - 处理非JSON可序列化类型（日期、Decimal等）

#### `app/services.py`
- 功能：业务服务封装
- 包含服务：
  - `LogService`：日志服务，支持控制台和文件双输出，按日期分割日志
  - `ModelService`：模型调用服务，封装SiliconFlow API调用逻辑，包含：
    - 图片验证（存在性、大小）
    - Base64编码处理
    - API请求构建与响应处理
    - 错误处理与结果封装

### 3. 接口与任务

#### `app/routes.py`
- 功能：API接口定义
- 主要接口：
  - `POST /image/upload`：图片上传接口
  - `GET /image/{file_id}`：图片信息查询接口
  - `POST /image/process`：同步图片处理接口
  - `POST /image/process-async`：异步图片处理接口（提交任务）
  - `GET /image/task/{task_id}`：异步任务状态查询接口

#### `app/tasks/__init__.py`
- 功能：Celery实例初始化
- 主要配置：
  - 任务队列名称（`image_tasks`）
  - Redis作为Broker和Backend的配置
  - 任务和结果序列化方式（JSON）
  - 时区配置（Asia/Shanghai）
  - 结果过期时间（1小时）

#### `app/tasks/tasks.py`
- 功能：异步任务定义
- 主要任务：
  - `process_image_task`：异步图片处理任务
  - 支持任务绑定和失败自动重试（最多3次）
  - 包含图片查找、模型处理、结果更新数据库等完整流程

### 4. 工具与测试

#### `app/utils.py`
- 功能：通用工具函数
- 主要函数：
  - `encode_image`：图片Base64编码
  - `validate_image_format`：图片格式验证
  - `get_file_size`：获取文件大小

#### `test_image_processing.py`
- 功能：自动化测试脚本
- 测试用例：
  - 图片上传测试
  - 图片信息查询测试
  - 同步处理测试
  - 异步处理及任务查询测试

## 三、核心业务流程

### 1. 图片上传与处理流程
1. **上传流程**：
   - 客户端上传图片 → 验证格式和大小 → 生成唯一file_id → 保存本地 → 数据库记录初始化

2. **同步处理流程**：
   - 客户端提交file_id → 查找本地图片 → 调用模型服务 → 处理结果更新数据库 → 返回结果

3. **异步处理流程**：
   - 客户端提交file_id → 生成Celery任务 → 返回task_id → 客户端轮询任务状态
   - 后台：Worker执行任务 → 调用模型服务 → 更新数据库 → 存储结果到Redis

### 2. 数据流转
- **文件流**：客户端 → uploads目录（本地存储）→ 模型服务（Base64编码）
- **数据流**：
  - 元数据：数据库（ai_img_speech_recognition表）
  - 任务状态：Redis（Celery结果存储）
  - 日志数据：logs目录（按日期文件）

## 四、配置说明

### 1. 核心配置项（.env文件）
- **API配置**：`HOST`、`PORT`、`API_V1_PREFIX`、`DEBUG`
- **数据库配置**：`DB_HOST`、`DB_USER`、`DB_PASSWORD`、`DB_NAME`、`DB_PORT`
- **Redis配置**：`REDIS_HOST`、`REDIS_PORT`、`REDIS_PASSWORD`、`REDIS_DB`
- **模型配置**：`VISION_MODEL`、`API_TOKEN`、`MAX_IMAGE_SIZE`

### 2. 目录配置（自动生成）
- `uploads/`：图片上传原始文件存储
- `logs/`：日志文件存储
- `test_img/`：测试图片存储
- `app/static/images/`：静态访问图片目录

## 五、部署与启动说明

### 1. 启动步骤
1. 安装依赖：`pip install -r requirements.txt`
2. 配置环境变量：`cp env.example .env` 并修改配置
3. 启动API服务：`python run.py`
4. 启动Celery Worker：`python celery_worker.py`（新终端）

### 2. 访问地址
- API服务：`http://{HOST}:{PORT}`
- 接口文档：`http://{HOST}:{PORT}/docs`
- 静态图片：`http://{HOST}:{PORT}/static/images/{file_id}.{ext}`

## 六、常见问题处理

1. **数据库连接失败**：
   - 检查.env中数据库配置是否正确
   - 确认数据库服务是否启动且网络可达

2. **Celery任务不执行**：
   - 检查Redis配置和服务状态
   - 确认Celery Worker是否已启动
   - 查看Worker日志排查错误

3. **模型调用失败**：
   - 检查API_TOKEN是否有效
   - 确认网络是否能访问SiliconFlow API
   - 检查图片大小是否超过限制

4. **跨环境数据库问题**：
   - 确保所有环境数据库表结构一致
   - 新增字段时需同步所有环境（或设置默认值）
