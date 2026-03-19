---
name: soetree-template
description: 针对 SOETree 项目的专用 Skill，总结本项目在 FastAPI+SQLAlchemy 后端、Vue3+Element Plus 前端上的架构约定、跑批逻辑、虚拟节点与数据来源规则、以及补录层级信息等页面模式。用于在本项目内持续改进和扩展功能时作为规范基线。
---

# SOETree 项目专用 Skill

本 Skill 聚焦当前 `SOETree` 项目本身（国有企业层级与产权信息报送系统），作为**项目级规范与记忆**。  
如果你要在本项目内继续扩展功能或修复 bug，应优先参考这里的约定。

> 更通用、可在其它项目复用的模版见：`D:\PythonCode\soetree-template\SKILL.md`。

## 一、项目背景与核心目标

- 管理省属国有企业的**层级与产权信息**。
- 数据来源包括：
  - 产权登记数据（Excel 导入）；
  - 有限合伙数据（Excel 导入）；
  - 手工填报（录入员/管理员上传模板）。
- 核心任务：
  - 按年度维护 **企业与股东维度表**；
  - 跑批生成 **组织层级维度表**；
  - 提供「补录层级信息」等页面进行人工校对与维护；
  - 输出统计、树形展示、历史对比等视图。

## 二、关键表与字段约定（后端）

### 2.1 企业维度表 `EquityEntity`

- 主键：`entity_uuid = md5(entity_id, stat_year)`。
- 关键字段：
  - `entity_id`：统一社会信用代码（或组织机构代码）；
  - `entity_fullname`：企业全称；
  - `nat_invest_corp_name`：国家出资企业名称（用于匹配一级集团）；
  - `equity_level` / `mgmt_level`：企业自身的产权/管理级次（源系统维度）；
  - `source_system`：数据来源：
    - `"产权登记数据"`；
    - `"有限合伙数据"`；
    - `"有限合伙虚拟节点"`（虚拟企业）。

### 2.2 组织维度表 `OrgHierarchy`（DIM_ORG_HIERARCHY）

- 主键：`hier_uuid = md5(entity_id, stat_year)`。
- 关键字段：
  - `group1_id` / `group1_fullname`：所属一级集团；
  - `invest_parent_id` / `invest_parent_name`：投资上级；
  - `mgmt_parent_id` / `mgmt_parent_name`：管理上级；
  - `prov_equity_level` / `prov_mgmt_level`：**省属**产权/管理级次（跑批计算）；
  - `equity_level_national` / `mgmt_level_national`：企业自身级次（由 `EquityEntity` 回填）；
  - `data_source`：组织数据来源：
    - `"产权登记数据"`：来自产权登记导入；
    - `"有限合伙数据"`：来自有限合伙导入；
    - `"手工填报"`：来自手工填报表合并；
    - `"有限合伙虚拟节点"`：系统为每个一级集团自动创建的虚拟 2 级节点；
  - `is_manually_verified`：人工核验状态（"是"/"否"）。

> 规则：跑批不会覆盖人工字段，只更新系统字段。人工字段包括：排序号、管理上级、主业、核验状态、备注等。

## 三、ETL 与跑批逻辑（services）

### 3.1 产权登记数据 ETL（`services/etl_equity.py`）

- 从产权登记 Excel 解析企业 & 股东，写入：
  - `EquityEntity`：企业信息；
  - `EquityShareholder`：股东信息；
- `source_system` 一律标记为 `"产权登记数据"`。
- 对同一 `entity_uuid`：
  - 若已存在，则使用产权登记数据更新大多数字段；
  - 否则插入新记录。

### 3.2 有限合伙数据 ETL（`services/etl_limited.py`）

- 从有限合伙 Excel 解析：
  - 企业层面字段（统一社会信用代码在第 3 列）；
  - 合伙人层面字段（出资额在第 38/41 列）。
- 写入/补充：
  - `EquityEntity`：**只在原字段为空时用有限合伙数据补充**，不覆盖已有值；
  - `EquityShareholder`：追加股东记录，`source_system = "有限合伙数据"`。
- 同一批次对同一 `entity_uuid` 只处理一次企业层面，避免唯一约束冲突。

### 3.3 跑批服务（`services/batch_service.py`）

核心步骤（简化）：

1. **Step1/2：源表 → 层级表**
   - 遍历 `EquityEntity`（产权登记 + 有限合伙数据），按 `nat_invest_corp_name` 匹配一级集团：
     - 若在层级表不存在该企业 → 插入；
     - 已存在 → 仅更新系统字段，人工字段保留。
   - `data_source` 按 `source_system` 映射：
     - `"产权登记数据"` → `"产权登记数据"`；
     - `"有限合伙数据"` → `"有限合伙数据"`；
     - 其它 → 视场景而定。

2. **Step3：手工填报合并**
   - 从 `OrgManualInput` 读取补录表，将记录合并进 `OrgHierarchy`；
   - 新增记录的 `data_source = "手工填报"`。

3. **Step3.5：有限合伙虚拟节点挂接**
   - 为每个一级集团创建虚拟企业 + 虚拟层级节点：
     - `entity_id = "00000000" + group1_id 的后 10 位`；
     - `source_system = data_source = "有限合伙虚拟节点"`；
     - 级次：2 级。
   - 将**来源为「有限合伙数据」且省属产权/管理级次均为空**的企业，统一挂到对应虚拟节点之下，作为 3 级企业。

4. **Step4/5：省属级次递归**
   - 从一级集团自身开始，将其视作 1 级；
   - 按 `invest_parent_id` / `mgmt_parent_id` 逐层向下递归，计算 2～N 级。

5. **Step6：回填名称与级次**
   - 用 `EquityEntity` 回填 `OrgHierarchy` 的：
     - 企业名称（缺则补，必要时用 `entity_id` 占位）；
     - `equity_level_national` / `mgmt_level_national`；
   - 若企业表缺少名称但层级表已有，则反向回写企业表。

## 四、「补录层级信息」页面模式（前端 `HierarchyList.vue`）

页面结构：

1. **工具条（筛选 + 操作）**
   - 年度（必选）、一级集团、企业名称关键字；
   - 数据来源（产权登记数据 / 有限合伙数据 / 手工填报 / 有限合伙虚拟节点）；
   - 核验状态（已核验/未核验）；
   - 操作按钮：
     - 查询；
     - 批量核验（仅 admin，勾选后可用）；
     - 批量取消核验（仅 admin，勾选后可用）；
     - 导出 Excel。

2. **统计区**
   - 展示：总企业数、已填上级管理单位数、已核验数。
   - 后端接口：`GET /hierarchy/stats`，统计时排除虚拟节点（`entity_id` 前 8 位为 `"00000000"`）。

3. **表格 + 分页**
   - 列：企业名称、社会信用代码、数据来源、省属级次、企业级次、上级管理单位、主业、已核验、操作等。
   - 默认按 `prov_mgmt_level`、`prov_equity_level`、`mgmt_sort_order`、`entity_fullname` 排序；
   - 前端分页：内部 `pagedList`，`el-pagination` 控制每页 20/50/100/200 条；
   - 表格所在容器使用固定 `max-height` + `overflow-y: auto`，保证工具条不随内容滚动离开视野。

4. **编辑弹窗**
   - 只允许编辑人工字段：
     - 管理上级（自动补全搜索）；
     - 投资/管理排序号；
     - 主业；
     - 核验状态；
     - 备注。
   - 保存后调用 `PUT /hierarchy/{hier_uuid}`。

5. **批量核验/取消核验**
   - 接口：
     - `POST /hierarchy/batch-verify` → `is_manually_verified = "是"`；
     - `POST /hierarchy/batch-unverify` → `is_manually_verified = "否"`。
   - 前端：
     - 勾选行 → 提取 `hier_uuid` 数组 → 调用对应 API；
     - 操作成功后刷新列表并提示。

## 五、权限与菜单约定

- 角色：
  - `admin`：可见所有菜单；可导入、跑批、补录、核验、用户管理；
  - `entry`：可访问「手工填报」以及部分只读页面；
  - 其他角色：主要为只读/浏览。
- 菜单控制在 `MainLayout.vue` 中通过 `userStore.role` 实现；
- 接口权限控制通过 `utils/permission.py` 中的依赖实现，前后端都要校验。

## 六、文档、样式与注释在本项目中的实际落地

- `README.md`：
  - 简要介绍项目；
  - 有「文档与业务逻辑」小节，并链接到 `docs/业务逻辑说明.md`；
  - 「功能模块」表格对每个模块做一句话说明。

- `docs/业务逻辑说明.md`：
  - 详细阐述数据来源、跑批步骤、虚拟节点规则、统计排除策略；
  - 说明关键代码位置，便于新成员上手。

- 关键 service 与 router 顶部均有模块级注释：
  - 例如 `etl_equity.py`、`etl_limited.py`、`import_router.py`、`batch_service.py`；
  - 注释只写「业务规则与约定」，不描述具体语句怎么写。

### 6.1 前端文字与提示信息样式约定

- 主体内容（表格、表单、树节点等）的正文字号统一为 **13px**，保证可读性和一致性：
  - 在本项目中，通过在页面局部覆盖 Element Plus 默认字号实现。
- **提示性/说明性文本**（如 `el-alert` 中的说明、字段下方的小提示）一律比正文小一号：
  - 例如在 `OrgTree.vue` 中，将提示信息设置为 12px，而表单/详情正文保持 13px。
  - 目的：弱化提示信息的视觉权重，让用户视线优先关注核心数据和可操作控件。
- 以后在新增页面或调整样式时，遇到「辅助说明」「提示信息」类文案，默认沿用：
  - **正文 13px，提示 12px** 的层级关系；
  - 提示使用次要颜色（如 Element Plus 的 `#909399` 等），避免喧宾夺主。

### 6.2 输入联想与实时下拉（el-autocomplete）

当页面上需要用户输入「名称或代码」类关键字，并希望**输入过程中实时展示匹配候选**、选一条再查询时，采用「联想接口 + el-autocomplete」模式。

**后端：**

- 单独提供「联想/建议」接口，例如：`GET /api/xxx/suggest?keyword=xx&group1_id=可选`。
- 按 `keyword` 对名称、代码等字段做模糊匹配（`like %keyword%`），可选在某一维度内限定（如 `group1_id`）。
- 返回列表项至少包含：**唯一标识（如 `entity_id`）** 和 **展示用名称（如 `entity_fullname`）**；按主键去重，条数限制（如 20 条）。
- `keyword` 为空或过短时直接返回空数组。

**前端：**

- 使用 **`el-autocomplete`** 替代普通 `el-input`：
  - `v-model` 绑定用户输入的文案（或选中后展示的名称）；
  - `:fetch-suggestions="fetchSuggest"`：异步请求上述建议接口，在回调中执行 `cb(列表)`，无结果时 `cb([])`；
  - `value-key` 设为展示字段名（如 `entity_fullname`），下拉展示该项；
  - `@select`：用户点选某一项时，将该项的**唯一 id** 存到 ref（如 `entityIdForQuery`），便于主查询用 id 精确查；
  - `@clear`：清空输入时同时清空该 id ref，避免沿用上一次选择。
- **主查询**（如「查询」按钮）：
  - 若当前有「选中的 id」（ref 有值），则主查询接口优先传 **id 参数**（如 `entity_id`），保证查的是用户选中的那条；
  - 若未选过（仅输入关键词），则主查询仍传 **keyword**，与原有「按关键词查」行为兼容。

**本项目参考实现：**

- 跨年度历史对比 · 企业维度：`HistoryCompare.vue` 中企业名称/代码输入框 + `GET /api/history/entity-suggest`；主查询为 `GET /api/history/entity`，支持 `entity_id` 或 `keyword`。
- 主业与层级维护、组织树等「上级单位」选择：`el-autocomplete` + `GET /hierarchy/search-parent`，选后回填名称与代码。

## 七、在本项目继续开发新功能时的使用方式

当你在 SOETree 中做下列事情时，优先参考本 Skill：

- 新增一个导入 + 跑批 + 补录类的功能模块（例如新增某类专项数据）；
- 调整跑批规则（尤其是涉及 `data_source`、虚拟节点或级次计算）；
- 改造「补录层级信息」样式、筛选项或者交互方式；
- 扩展角色/权限、增加新的菜单或统计视图；
- 为新同事整理项目文档或业务说明。

扩展或修改本 Skill 时建议：

- 若是「只对本项目生效」的约定（例如新的虚拟节点类型），写在本文件；
- 若是「可以通用到其它项目」的经验，总结后同步更新 `D:\PythonCode\soetree-template\SKILL.md`。

