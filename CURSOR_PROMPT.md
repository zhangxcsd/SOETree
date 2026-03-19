# 国有企业层级与产权信息报送系统 —— Cursor 开发提示词

> 将本文件放入项目根目录，命名为 `CURSOR_PROMPT.md`。
> 每次开启新的 Cursor 对话时，将本文件内容粘贴作为第一条消息，
> 让 Cursor 充分理解项目背景后再开始开发。

---

## 一、项目基本信息

| 项目 | 内容 |
|------|------|
| 中文名 | 国有企业层级与产权信息报送系统 |
| 英文名 | SOE Hierarchy & Equity Management System |
| 可执行程序 | SOETree.exe |
| 目标平台 | Windows（桌面端单文件可执行程序） |
| 打包方式 | PyInstaller（后端）+ Vite build（前端静态文件内嵌） |

## 二、项目背景与目标

本系统服务于**省级审计厅**，用于掌握省属国有企业的组织层级与产权结构全貌，支撑国有企业审计工作中对被审计单位隶属关系、股权层级、管理层级的快速查询与核实。

> **背景说明：** 省属国有企业的层级与产权信息，原始数据来源于省国资委的产权登记系统。
> 审计厅通过本系统将上述数据与手工补录数据（文化类等未纳入产权系统的企业）整合，
> 形成完整的省属企业组织图谱，供审计人员在立项、延伸、核查等环节使用。

**核心业务逻辑：**

- 省属国有企业存在两套层级视角，必须分开维护：
  - **投资层级**：按股权出资关系构建（谁持股谁），数据来源于产权登记系统
  - **管理层级**：按行政管理汇报关系构建（谁管谁），股权关系无法推导，必须人工录入
- 数据有两个来源：
  - **产权登记系统**：覆盖大多数省属企业，通过 Excel 导入
  - **手工填报**：文化类等未接入产权系统的企业，通过 Excel 模板导入
- 每年度独立统计，支持跨年度历史数据对比

---

## 三、技术栈

**技术方案已确定为 Vue 3 + FastAPI，禁止改用 Streamlit 或其他方案。**
理由：本系统核心功能包含可拖拽 OrgChart 可视化和复杂表格人工维护，
Streamlit 在这两个场景的交互能力不足，Vue 3 + Element Plus 是更合适的选择。

| 层级 | 技术选型 | 说明 |
|------|----------|------|
| 后端 | Python 3.11+ / FastAPI | API 服务 + 打包入口 |
| 前端 | Vue 3 + Vite + Element Plus | 管理界面，表格交互能力强 |
| 数据库 | SQLite | 单文件，随程序一起分发，ORM 用 SQLAlchemy 便于后续迁移 PostgreSQL |
| 组织树可视化 | AntV G6 | 支持可拖拽 OrgChart、节点展开/收起、节点样式自定义 |
| Excel 处理 | openpyxl | 导入解析 + 导出生成 |
| 包管理 | pip + requirements.txt（后端），npm（前端） | |
| 打包 | PyInstaller | 前端 build 产物内嵌到 FastAPI StaticFiles，打成单一 SOETree.exe |

---

## 四、数据库表结构

以下是完整的 5 张表，**请严格按照此结构建表，不要自行增减字段**。

### 3.1 DIM_GROUP1_CATALOG（一级集团名单，人工维护）

```sql
CREATE TABLE IF NOT EXISTS DIM_GROUP1_CATALOG (
    catalog_uuid        CHAR(32)        NOT NULL PRIMARY KEY, -- md5(group1_id + stat_year)
    stat_year           INT             NOT NULL,             -- 统计年度
    group1_id           VARCHAR(50)     NOT NULL,             -- 一级集团社会信用代码
    group1_fullname     VARCHAR(500)    NOT NULL,             -- 一级集团全称
    group1_shortname    VARCHAR(50),                          -- 一级集团简称
    sasac_name          VARCHAR(200),                         -- 国资监管机构名称
    status              SMALLINT        NOT NULL DEFAULT 1,   -- 1=正常，0=注销
    bz                  VARCHAR(500),                         -- 备注
    update_time         TIMESTAMP
);
```

### 3.2 DIM_EQUITY_ENTITY（标的企业基础信息，产权系统导入）

```sql
CREATE TABLE IF NOT EXISTS DIM_EQUITY_ENTITY (
    entity_uuid             CHAR(32)        NOT NULL PRIMARY KEY, -- md5(entity_id + stat_year)
    stat_year               INT             NOT NULL,
    entity_id               VARCHAR(50)     NOT NULL,  -- 统一社会信用代码
    entity_fullname         VARCHAR(500)    NOT NULL,
    nat_invest_corp_name    VARCHAR(500),   -- 国家出资企业名称（产权系统原始值，可能不完整）
    nat_invest_corp_id      VARCHAR(50),    -- ETL批量回写
    main_investor_name      VARCHAR(500),   -- 主要出资人名称（直接上级股东）
    main_investor_id        VARCHAR(50),    -- ETL批量回写
    enterprise_category     VARCHAR(50),
    org_form                VARCHAR(50),
    main_industry           VARCHAR(100),
    currency                VARCHAR(20),
    reg_capital_orig        DECIMAL(20,4),
    reg_capital_cny         DECIMAL(20,4),
    equity_level            INT,            -- 产权级次（国家口径）
    mgmt_level              INT,            -- 管理级次（国家口径）
    reg_date                DATE,
    rel_to_nat_invest_corp  VARCHAR(50),    -- 与国家出资企业关系：全资/控股/参股
    is_listed               VARCHAR(2),
    is_consolidated         VARCHAR(2),
    has_dormant             VARCHAR(2),
    is_shell                VARCHAR(2),
    has_proxy_holding       VARCHAR(2),
    is_spv                  VARCHAR(2),
    reg_purpose             VARCHAR(500),
    sasac_name              VARCHAR(200),
    rel_to_sasac            VARCHAR(200),
    is_overseas             VARCHAR(10),
    is_overseas_to_domestic VARCHAR(2),
    reg_location            VARCHAR(500),   -- 境内外注册地合并字段
    total_paid_capital_cny  DECIMAL(20,4),
    total_paid_capital_orig DECIMAL(20,4),
    source_system           VARCHAR(50)     DEFAULT '国资委产权登记系统',
    update_time             TIMESTAMP
);
```

### 3.3 DIM_EQUITY_SHAREHOLDER（出资人股权信息，产权系统导入）

```sql
CREATE TABLE IF NOT EXISTS DIM_EQUITY_SHAREHOLDER (
    shareholder_uuid        CHAR(32)        NOT NULL PRIMARY KEY, -- md5(entity_id+shareholder_id+stat_year)
    entity_uuid             CHAR(32)        NOT NULL,
    stat_year               INT             NOT NULL,
    entity_id               VARCHAR(50)     NOT NULL,
    entity_fullname         VARCHAR(500),
    shareholder_name        VARCHAR(500)    NOT NULL,
    shareholder_id          VARCHAR(50),
    shareholder_category    VARCHAR(100),
    invest_method           VARCHAR(200),
    invest_info             VARCHAR(500),
    rel_to_entity           VARCHAR(50),    -- 与标的企业关系：全资/控股/参股
    paid_capital_orig       DECIMAL(20,6),
    paid_capital_cny        DECIMAL(20,6),
    subscribed_capital_orig DECIMAL(20,6),
    subscribed_capital_cny  DECIMAL(20,6),
    equity_ratio            DECIMAL(10,4),  -- 股权比例（%，如70.0000表示70%）
    source_system           VARCHAR(50)     DEFAULT '国资委产权登记系统',
    update_time             TIMESTAMP
);
```

### 3.4 DIM_ORG_HIERARCHY（年度组织层级表，核心结果表）

**重要：本表字段分两类，跑批策略不同**

- ★ 系统字段：跑批自动覆盖
- ✎ 人工字段：跑批不覆盖，只有人工操作才能修改

```sql
CREATE TABLE IF NOT EXISTS DIM_ORG_HIERARCHY (
    hier_uuid               CHAR(32)        NOT NULL PRIMARY KEY, -- md5(entity_id + stat_year)
    stat_year               INT             NOT NULL,

    -- ★ 企业基本信息（系统字段）
    entity_id               VARCHAR(50)     NOT NULL,
    entity_fullname         VARCHAR(500),
    enterprise_category     VARCHAR(50),
    is_listed               VARCHAR(2),
    is_consolidated         VARCHAR(2),
    is_overseas             VARCHAR(10),
    is_shell                VARCHAR(2),
    has_dormant             VARCHAR(2),
    has_proxy_holding       VARCHAR(2),
    is_spv                  VARCHAR(2),

    -- ★ 一级集团归属（系统字段，以DIM_GROUP1_CATALOG校准）
    group1_id               VARCHAR(50),
    group1_fullname         VARCHAR(500),
    group1_shortname        VARCHAR(50),

    -- ★ 投资层级（系统字段）
    invest_parent_name      VARCHAR(500),   -- 上级投资单位名称
    invest_parent_id        VARCHAR(50),    -- 上级投资单位社会信用代码
    rel_to_invest_parent    VARCHAR(50),    -- 与上级关系：全资/控股/参股
    equity_ratio_to_parent  DECIMAL(10,4), -- 上级持股比例（%）
    equity_level_national   INT,            -- 产权级次（国家口径）
    prov_equity_level       INT,            -- 产权级次（省属口径，跑批递归计算）

    -- ✎ 投资层级（人工字段）
    invest_sort_order       INT,            -- 同级投资单位排序号，人工填写

    -- ★/✎ 投资层级状态（跑批置值，人工可覆盖）
    invest_status           SMALLINT        NOT NULL DEFAULT 1, -- 1=正常，0=注销/停用

    -- ✎ 管理层级（人工字段，跑批不覆盖）
    mgmt_parent_id          VARCHAR(50),    -- 上级管理单位社会信用代码，必须人工录入
    mgmt_parent_name        VARCHAR(500),   -- 上级管理单位名称
    mgmt_sort_order         INT,            -- 同级管理单位排序号

    -- ★ 管理层级（系统字段）
    mgmt_level_national     INT,            -- 管理级次（国家口径）
    prov_mgmt_level         INT,            -- 管理级次（省属口径，依赖mgmt_parent_id递归计算）

    -- ★/✎ 管理层级状态
    mgmt_status             SMALLINT        NOT NULL DEFAULT 1, -- 1=正常，0=注销/停用

    -- ✎ 核定主业（人工字段）
    main_business           VARCHAR(1000),
    -- 填报规则：一级企业填国资委批复内容，二级及以下填一级集团核定内容

    -- 数据质量管理
    data_source             VARCHAR(50)     NOT NULL DEFAULT '产权登记系统',
    -- 可选值：'产权登记系统' | '手工填报'

    is_manually_verified    VARCHAR(2)      DEFAULT '否', -- ✎ 人工字段
    bz                      VARCHAR(500),                 -- ✎ 人工字段
    batch_time              TIMESTAMP,                    -- ★ 系统字段
    update_time             TIMESTAMP
);
```

### 3.5 STG_ORG_MANUAL_INPUT（手工填报暂存表）

```sql
CREATE TABLE IF NOT EXISTS STG_ORG_MANUAL_INPUT (
    stg_uuid                CHAR(32)        NOT NULL PRIMARY KEY, -- md5(entity_id+stat_year+'manual')
    stat_year               INT             NOT NULL,
    entity_id               VARCHAR(50)     NOT NULL,   -- 必填
    entity_fullname         VARCHAR(500)    NOT NULL,   -- 必填
    group1_fullname         VARCHAR(500)    NOT NULL,   -- 必填，需与DIM_GROUP1_CATALOG一致
    enterprise_category     VARCHAR(50),
    org_form                VARCHAR(50),
    is_overseas             VARCHAR(10),
    reg_location            VARCHAR(500),
    currency                VARCHAR(20),
    reg_capital_cny         DECIMAL(20,4),
    is_listed               VARCHAR(2),
    is_consolidated         VARCHAR(2),
    is_shell                VARCHAR(2),
    invest_parent_name      VARCHAR(500),
    rel_to_invest_parent    VARCHAR(50),
    equity_ratio_to_parent  DECIMAL(10,4),
    equity_level            INT,
    invest_sort_order       INT,
    mgmt_parent_name        VARCHAR(500),
    mgmt_level              INT,
    mgmt_sort_order         INT,
    main_business           VARCHAR(1000),
    bz                      VARCHAR(500),
    import_batch            VARCHAR(100),   -- 导入批次，格式：YYYYMMDD_序号
    submit_user             VARCHAR(100),
    submit_time             TIMESTAMP,
    update_time             TIMESTAMP
);
```

---

## 五、用户角色

| 角色 | 权限说明 |
|------|----------|
| 管理员（admin） | 全部功能：数据导入、跑批触发、人工维护、一级集团名单管理、用户管理 |
| 普通用户（user） | 手工录入，只能查询自己录入的数据；只读：查询、浏览组织树、导出数据 |

---

## 六、分阶段开发计划

请严格按以下顺序分阶段开发，**每个阶段完成后等待确认再进入下一阶段**。

---

### Phase 1：项目骨架与数据库初始化

**目标：跑通最基本的项目结构，能启动、能建表**

任务清单：

1. 初始化项目目录结构（前后端分离）
2. 后端：FastAPI 项目初始化，配置 SQLAlchemy + SQLite
3. 后端：按第三节表结构创建所有 5 张表的 SQLAlchemy Model
4. 后端：实现数据库初始化脚本（`init_db.py`），运行后自动建表
5. 后端：实现健康检查接口 `GET /api/health`
6. 前端：初始化项目（推荐 Vue 3 + Vite + Element Plus），配置代理转发到后端
7. 前端：实现基础布局（左侧菜单 + 顶部导航 + 右侧内容区）
8. 前端：实现登录页（用户名/密码，JWT 认证）

验收标准：

- 运行 `init_db.py` 后能看到 5 张表创建成功
- 前端能正常启动，登录页可访问
- `GET /api/health` 返回 `{"status": "ok"}`
- `main.py` 从第一行起就使用 `get_db_path()` 管理数据库路径，不使用任何硬编码相对路径

---

### Phase 2：一级集团名单管理

**目标：维护省属一级集团年度名单（整个体系的"边界锚点"）**

任务清单：

1. 后端：`DIM_GROUP1_CATALOG` 的增删改查 API
   - `GET /api/group1?year=2025` 查询某年度名单列表
   - `POST /api/group1` 新增一级集团
   - `PUT /api/group1/{catalog_uuid}` 修改
   - `DELETE /api/group1/{catalog_uuid}` 软删除（status 置0）
2. 前端：一级集团名单管理页面
   - 表格展示（含年度筛选）
   - 新增/编辑弹窗
   - 支持按年度复制上年数据（新年度开始时减少重复录入）

验收标准：

- 能增删改查一级集团名单
- 年度筛选正常工作

---

### Phase 3：产权登记系统数据导入（Excel → DIM_EQUITY_ENTITY + DIM_EQUITY_SHAREHOLDER）

**目标：实现产权登记系统导出 Excel 的解析和入库**

Excel 文件格式说明（原始文件共48列，A到AV）：

- 前37列（A-AK）：标的企业信息 → 去重后写入 `DIM_EQUITY_ENTITY`
- 后12列（AL-AV）：出资人信息 → 每行写入 `DIM_EQUITY_SHAREHOLDER`
- 同一企业因多个出资人存在多行重复，ETL 时需对前37列去重

关键字段映射（Excel 列标题 → 数据库字段）：

```
企业名称              → entity_fullname
统一社会信用编码        → entity_id
国家出资企业           → nat_invest_corp_name
主要出资人             → main_investor_name
企业类别              → enterprise_category
组织形式              → org_form
主要行业              → main_industry（取第一个非空的行业列）
币种                  → currency
注册资本（人民币万元）  → reg_capital_cny
注册资本（原币万元）   → reg_capital_orig
企业产权级次           → equity_level
企业管理级次           → mgmt_level
注册日期              → reg_date
与国家出资企业的关系    → rel_to_nat_invest_corp
是否上市公司           → is_listed
是否并表              → is_consolidated
是否存在休眠           → has_dormant
是否空壳              → is_shell
是否存在个人代持股      → has_proxy_holding
是否特殊目的公司        → is_spv
注册目的              → reg_purpose
国资监管机构           → sasac_name
与隶属的国资监管机构的关系 → rel_to_sasac
境内/境外             → is_overseas
是否境外转投境内企业    → is_overseas_to_domestic
境内注册地 + 境外注册地 → reg_location（两列去空格后合并，非空取一个）
合计出资实缴资本（人民币万元） → total_paid_capital_cny
合计出资实缴资本（原币万元）  → total_paid_capital_orig
国民经济行业大类        → main_industry（若上述行业列为空则取此列）

出资人名称             → shareholder_name
出资人组织机构代码      → shareholder_id
出资人类别             → shareholder_category
出资方式              → invest_method
出资信息              → invest_info
与标的企业关系          → rel_to_entity
实缴金额（原币万元）   → paid_capital_orig
实缴金额（人民币万元）  → paid_capital_cny
认缴金额（原币万元）   → subscribed_capital_orig
认缴金额（人民币万元）  → subscribed_capital_cny
股权比例              → equity_ratio
```

ETL 处理步骤：

1. 读取 Excel，跳过第1行（标题行）
2. 对前37列按 entity_id 去重，写入 `DIM_EQUITY_ENTITY`
3. 每行出资人数据写入 `DIM_EQUITY_SHAREHOLDER`
4. 批量回写：对 `DIM_EQUITY_ENTITY` 中 main_investor_name 不为空的记录，
   通过 main_investor_name 关联同年度其他企业的 entity_fullname，
   反查 entity_id 写回 main_investor_id
5. 同理回写 nat_invest_corp_id

任务清单：

1. 后端：实现 ETL 解析模块 `services/etl_equity.py`
2. 后端：`POST /api/import/equity` 接收 Excel 文件 + stat_year，执行 ETL，返回导入结果摘要
   - 返回：新增企业数、更新企业数、出资人记录数、解析错误列表
3. 前端：数据导入页面
   - 选择统计年度
   - 上传 Excel 文件（拖拽或点击）
   - 显示导入进度和结果摘要

验收标准：

- 上传附件中的模拟数据文件能正确解析入库
- 同一年度重复导入不报错（幂等处理，覆盖更新）
- 错误行有明确提示（如格式不对、必填项为空）

---

### Phase 4：跑批功能（ETL → DIM_ORG_HIERARCHY）

**目标：将产权系统数据整合为年度组织层级结果表**

跑批逻辑（严格按以下步骤执行）：

**Step 1：产权系统新增企业 INSERT**

- 来源：DIM_EQUITY_ENTITY JOIN DIM_GROUP1_CATALOG（通过 nat_invest_corp_name 关联）
- 只有能关联到有效一级集团的企业才纳入
- 人工字段（mgmt_parent_id、main_business、排序等）置 NULL

**Step 2：产权系统已有企业 UPDATE（仅系统字段）**

- 更新企业基本信息、一级集团归属、投资层级信息
- 不覆盖：invest_sort_order、invest_status（人工修改过的）、
  mgmt_parent_id、mgmt_parent_name、mgmt_sort_order、mgmt_status、
  main_business、is_manually_verified、bz

**Step 3：手工填报数据合并（来自 STG_ORG_MANUAL_INPUT）**

- 逻辑同 Step 1/2，data_source 置 '手工填报'

**Step 4：省属口径投资级次递归计算**

- 以 group1_id = entity_id 的企业为根节点（prov_equity_level=1）
- 沿 invest_parent_id 向下递归，最大深度15层
- 更新 prov_equity_level

**Step 5：省属口径管理级次递归计算**

- 依赖人工已录入的 mgmt_parent_id
- 逻辑同 Step 4，沿 mgmt_parent_id 递归
- 未录入 mgmt_parent_id 的企业不更新（prov_mgmt_level 保持 NULL）

任务清单：

1. 后端：实现跑批服务 `services/batch_service.py`，封装以上5个步骤
2. 后端：`POST /api/batch/run` 触发跑批，参数：stat_year
   - 返回：各步骤处理记录数、耗时、错误信息
3. 后端：`GET /api/batch/log` 查询跑批历史记录
4. 前端：跑批管理页面
   - 选择年度，点击"开始跑批"按钮
   - 显示跑批进度（各步骤状态）
   - 显示历史跑批记录

验收标准：

- 跑批后 DIM_ORG_HIERARCHY 有数据
- 重复跑批：系统字段刷新，人工字段不被覆盖
- 跑批结果摘要准确

---

### Phase 5：人工维护功能

**目标：让业务人员能在界面上录入/修改人工字段**

人工字段清单（DIM_ORG_HIERARCHY 中标注 ✎ 的字段）：

- mgmt_parent_id / mgmt_parent_name（上级管理单位）
- invest_sort_order（同级投资排序）
- mgmt_sort_order（同级管理排序）
- invest_status（投资层级状态）
- mgmt_status（管理层级状态）
- main_business（核定主业）
- is_manually_verified（是否已人工核验）
- bz（备注）

任务清单：

1. 后端：`GET /api/hierarchy?year=2025&group1_id=xxx` 查询企业层级列表
   - 支持按一级集团、企业名称、年度、数据来源、人工核验状态过滤
2. 后端：`PUT /api/hierarchy/{hier_uuid}` 更新人工字段（只允许更新 ✎ 字段）
3. 后端：`GET /api/hierarchy/search-parent?year=2025&keyword=浪潮`
   - 搜索上级管理单位候选（用于录入 mgmt_parent 时的联想输入）
4. 前端：企业列表维护页面
   - 表格展示（含多维度筛选）
   - 内联编辑或弹窗编辑人工字段
   - 上级管理单位支持搜索联想（输入名称关键字，下拉候选）
   - 批量标记"已核验"
   - 显示人工维护完成度统计（已填/未填上级管理单位数量等）

验收标准：

- 修改人工字段后重新跑批，验证人工字段未被覆盖
- 上级管理单位搜索联想正常工作

---

### Phase 6：组织层级树可视化

**目标：实现可拖拽的 OrgChart 图形化展示**

功能要求：

- 支持切换视图：**投资层级树** / **管理层级树**
- 支持选择一级集团和年度
- 树形图支持：
  - 节点展开/收起
  - 可拖拽调整节点位置（仅调整排序号，不改变父子关系）
  - 点击节点显示企业详情面板（右侧抽屉或浮层）
  - 节点颜色区分企业类别（全资/控股/参股）或状态（正常/注销）
- 节点内容显示：企业简称、产权级次、与上级关系
- 支持全屏展示
- 支持导出为图片（PNG）

任务清单：

1. 后端：`GET /api/tree/invest?year=2025&group1_id=xxx` 返回投资层级树数据（嵌套 JSON）
2. 后端：`GET /api/tree/mgmt?year=2025&group1_id=xxx` 返回管理层级树数据
3. 后端：`PUT /api/hierarchy/sort` 批量更新排序号（拖拽后调用）
4. 前端：组织树页面
   - 集成 AntV G6 或 OrgChart.js
   - 实现上述交互功能

验收标准：

- 树形图能正确渲染全部层级
- 拖拽节点后排序号变化，刷新页面排序保持
- 企业详情面板数据准确

---

### Phase 7：Excel 导出与手工填报模板

**目标：数据可以导出，手工填报有标准模板**

任务清单：

1. 后端：`GET /api/export/hierarchy?year=2025&group1_id=xxx` 导出组织层级数据为 Excel
   - 包含两个 Sheet：投资层级、管理层级
   - 字段包括：企业名称、社会信用代码、所属一级集团、上级单位、层级、核定主业、状态等
2. 后端：`GET /api/export/template/manual` 下载手工填报模板 Excel
   - 模板包含表头（含数据说明）和示例行
   - 必填列标红提示
3. 后端：`POST /api/import/manual` 解析手工填报 Excel，写入 STG_ORG_MANUAL_INPUT
4. 前端：在数据导入页面增加手工填报模板下载和上传入口

验收标准：

- 导出的 Excel 格式整洁，字段完整
- 手工填报模板下载正常，按模板填写的数据能正确解析入库

---

### Phase 8：跨年度历史对比查询

**目标：支持跨年度数据查询和对比**

任务清单：

1. 后端：`GET /api/history/entity?entity_id=xxx` 查询某企业历年层级变化
   - 返回：该企业在各年度的投资级次、管理级次、所属集团、上级单位变化
2. 后端：`GET /api/history/group?group1_id=xxx&year_from=2022&year_to=2025`
   - 返回：某集团在指定年度范围内的企业数量变化（新增、注销、净增）
3. 前端：历史对比查询页面
   - 企业维度：输入企业名称/代码，查看历年变化时间轴
   - 集团维度：选择集团和年度区间，查看企业数量趋势图

验收标准：

- 多年度数据导入后，历史对比数据准确

---

### Phase 9：用户管理与权限控制

**目标：完善用户角色体系**

任务清单：

1. 后端：用户表（USER 表，含 username/password_hash/role/status）
2. 后端：JWT 认证中间件
3. 后端：权限装饰器，管理员接口加 `@require_admin`
4. 前端：用户管理页面（管理员可见）
5. 前端：根据角色控制菜单和操作按钮显示

角色权限矩阵：

| 功能 | 管理员 | 普通用户 |
|------|--------|----------|
| 查看组织树 | ✅ | ✅ |
| 导出数据 | ✅ | ✅ |
| 历史对比查询 | ✅ | ✅ |
| 人工维护（编辑人工字段） | ✅ | ❌ |
| Excel 导入 | ✅ | ❌ |
| 触发跑批 | ✅ | ❌ |
| 一级集团名单管理 | ✅ | ❌ |
| 用户管理 | ✅ | ❌ |

---

## 七、通用开发规范（请始终遵守）

1. **API 统一规范**
   - 所有接口路径以 `/api/` 开头
   - 统一返回格式：`{"code": 0, "msg": "success", "data": ...}`
   - 错误返回：`{"code": 非0, "msg": "错误描述", "data": null}`

2. **数据库操作规范**
   - 使用 SQLAlchemy ORM，不直接拼接 SQL（跑批脚本中的复杂 SQL 除外）
   - 所有写操作（INSERT/UPDATE）记录 update_time = 当前时间
   - 软删除优先（status 置0），不物理删除数据

3. **人工字段保护（核心规范，任何时候都不能违反）**
   - DIM_ORG_HIERARCHY 中标注 ✎ 的字段，**跑批时绝对不能覆盖**
   - 跑批 UPDATE 语句的 SET 子句中，不得包含任何人工字段
   - 只有通过 `PUT /api/hierarchy/{uuid}` 接口才能修改人工字段

4. **MD5 主键生成**
   - Python 中：`import hashlib; hashlib.md5("字符串".encode()).hexdigest()`
   - DIM_EQUITY_ENTITY：`md5(entity_id + str(stat_year))`
   - DIM_EQUITY_SHAREHOLDER：`md5(entity_id + (shareholder_id or shareholder_name) + str(stat_year))`
   - DIM_ORG_HIERARCHY：`md5(entity_id + str(stat_year))`
   - STG_ORG_MANUAL_INPUT：`md5(entity_id + str(stat_year) + 'manual')`

5. **代码组织**

```
project/
├── backend/
│   ├── main.py              # FastAPI 入口（含打包模式检测和浏览器自启动）
│   ├── database.py          # SQLAlchemy 连接配置（含 get_db_path()）
│   ├── models/              # SQLAlchemy Model（每张表一个文件）
│   ├── schemas/             # Pydantic Schema（请求/响应模型）
│   ├── routers/             # 路由（每个功能模块一个文件）
│   ├── services/            # 业务逻辑（ETL、跑批等）
│   ├── utils/               # 工具函数（MD5、Excel处理等）
│   ├── init_db.py           # 数据库初始化脚本
│   └── requirements.txt     # 含 pyinstaller
├── frontend/
│   ├── src/
│   │   ├── views/           # 页面组件
│   │   ├── components/      # 通用组件
│   │   ├── api/             # API 调用封装
│   │   ├── store/           # 状态管理
│   │   └── router/          # 路由配置
│   └── package.json
├── database/
│   └── soetree.db           # SQLite 数据库文件（开发环境）
└── build.bat                # 一键打包脚本，生成 SOETree.exe
```

1. **每个阶段完成后**，请主动告知：
   - 已完成的功能清单
   - 如何启动验证（命令）
   - 当前阶段遗留的已知问题
   - 准备开始 Phase N+1 的确认请求

---

## 八、打包为 SOETree.exe（Phase 9 完成后执行）

**目标：将前后端整体打包为 Windows 单文件可执行程序 `SOETree.exe`**

### 打包原理

```
前端 (Vue 3)          后端 (FastAPI)            打包
  npm run build   →   dist/ 静态文件
                      挂载到 FastAPI StaticFiles  →  PyInstaller  →  SOETree.exe
                      main.py 启动时自动打开浏览器
                      SQLite 数据库文件存放在 database 文件夹
```

程序启动流程：

1. 用户双击 `SOETree.exe`
2. FastAPI 后端在本地随机端口启动（默认 `127.0.0.1:8000`）
3. 自动调用 `webbrowser.open("http://127.0.0.1:8000")` 打开默认浏览器
4. 前端页面从 FastAPI 的 StaticFiles 直接访问，无需额外 Node 环境

### 关键实现要点

**1. main.py 需支持打包模式检测**

```python
import sys, os, webbrowser, threading, uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

app = FastAPI(title="SOE Hierarchy & Equity Management System")

# 注册所有 API 路由
# ...

# 挂载前端静态文件（打包后 dist 在同级目录）
def get_frontend_path():
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后的路径
        return os.path.join(sys._MEIPASS, "frontend_dist")
    else:
        # 开发模式
        return os.path.join(os.path.dirname(__file__), "../frontend/dist")

frontend_path = get_frontend_path()
if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")

# 数据库文件存放在 database 文件夹（开发：项目根下 database/；打包：exe 同目录下 database/）
def get_db_path():
    if getattr(sys, 'frozen', False):
        return os.path.join(os.path.dirname(sys.executable), "database", "soetree.db")
    else:
        return os.path.join(os.path.dirname(__file__), "../database/soetree.db")

if __name__ == "__main__":
    # 延迟1秒后打开浏览器（等待服务启动）
    threading.Timer(1.0, lambda: webbrowser.open("http://127.0.0.1:8000")).start()
    uvicorn.run(app, host="127.0.0.1", port=8000)
```

**2. 打包步骤（开发完成后执行一次）**

```bash
# Step 1：构建前端
cd frontend
npm run build
# 产物在 frontend/dist/

# Step 2：将前端 dist 复制到后端 build 准备目录
cp -r dist ../backend/frontend_dist

# Step 3：PyInstaller 打包
cd ../backend
pip install pyinstaller
pyinstaller --onefile \
  --name SOETree \
  --add-data "frontend_dist;frontend_dist" \
  --add-data "alembic.ini;." \
  --hidden-import=uvicorn.logging \
  --hidden-import=uvicorn.loops \
  --hidden-import=uvicorn.loops.auto \
  --hidden-import=uvicorn.protocols \
  --hidden-import=uvicorn.protocols.http \
  --hidden-import=uvicorn.protocols.http.auto \
  --hidden-import=uvicorn.protocols.websockets \
  --hidden-import=uvicorn.protocols.websockets.auto \
  --hidden-import=uvicorn.lifespan \
  --hidden-import=uvicorn.lifespan.on \
  --hidden-import=sqlalchemy.dialects.sqlite \
  main.py
# 产物在 dist/SOETree.exe
```

**3. 项目目录中需新增 `build.bat` 一键打包脚本**

```bat
@echo off
echo ===== SOETree 打包脚本 =====

echo [1/3] 构建前端...
cd frontend
call npm run build
cd ..

echo [2/3] 复制前端产物...
xcopy /E /Y /I frontend\dist backend\frontend_dist

echo [3/3] PyInstaller 打包...
cd backend
pyinstaller --onefile --name SOETree ^
  --add-data "frontend_dist;frontend_dist" ^
  --hidden-import=uvicorn.logging ^
  --hidden-import=uvicorn.loops.auto ^
  --hidden-import=uvicorn.protocols.http.auto ^
  --hidden-import=uvicorn.protocols.websockets.auto ^
  --hidden-import=uvicorn.lifespan.on ^
  --hidden-import=sqlalchemy.dialects.sqlite ^
  main.py
cd ..

echo ===== 打包完成：backend\dist\SOETree.exe =====
pause
```

**4. 注意事项（开发阶段即需遵守，避免打包踩坑）**

- 数据库文件路径必须使用 `get_db_path()` 函数，**绝对不能用相对路径硬编码**
- 任何需要读取的静态资源文件（如 Excel 模板），都必须通过 `sys._MEIPASS` 适配
- `requirements.txt` 中需包含 `pyinstaller`，便于 CI 环境重复打包
- 每次 Phase 开发完成后，开发者应验证 `build.bat` 能正常生成 `SOETree.exe` 并启动

---

## 九、附：业务术语说明

| 术语 | 说明 |
|------|------|
| 审计厅 | 本系统的使用方，用于审计国有企业时查阅组织层级与产权结构 |
| 国资委 | 省属国有企业的监管机构，产权登记系统的归口管理方，是数据的原始来源 |
| 一级集团 | 由国资委直接持股和监管的省属企业集团顶层公司 |
| 标的企业 | 产权登记系统中登记的各级权属企业 |
| 国家出资企业 | 产权系统字段，指该企业归属的顶层一级集团（可能不准确，需校准） |
| 主要出资人 | 持股比例最大的直接上级股东，用于推导投资层级 |
| 省属口径 | 以省属一级集团为根节点（=1级）重新计算的层级深度 |
| 国家口径 | 产权系统原始层级数值，以国家出资企业为基准 |
| 跑批 | 将产权系统源数据和手工填报数据整合写入 DIM_ORG_HIERARCHY 的批处理过程 |
| 人工字段 | 跑批不会覆盖、只能通过界面人工修改的字段 |
| 系统字段 | 每次跑批自动刷新的字段 |
| 核定主业 | 国资委/集团核定的企业主营业务方向，属于人工字段 |
| 延伸审计 | 审计从主体企业延伸到其下属企业，需借助层级树快速定位下属单位范围 |
