-- ============================================================
-- 省属企业组织层级数据体系 —— 完整 DDL
-- ============================================================
-- 【体系概述】
--   本体系用于管理省属国有企业的组织层级关系，支持两种视角：
--     - 投资层级：按股权出资关系构建的层级树（谁持股谁）
--     - 管理层级：按行政管理汇报关系构建的层级树（谁管谁）
--   两种视角在现实中往往不一致，因此分开维护。
--
-- 【表清单与职责】
--   1. DIM_GROUP1_CATALOG       一级集团名单（人工维护，年度更新）
--                                → 整个体系的"边界锚点"，确定哪些企业属于省属范围
--   2. DIM_EQUITY_ENTITY        标的企业基础信息（系统导入，来自产权登记系统）
--                                → 每家企业每年度一条记录，含注册、层级、标志等信息
--   3. DIM_EQUITY_SHAREHOLDER   出资人股权信息（系统导入，来自产权登记系统）
--                                → 与主表1:N，一家企业可有多个出资人
--   4. DIM_ORG_HIERARCHY        年度组织层级表（混合维护）
--                                → 跑批写入系统字段，人工补录管理关系、排序、主业等字段
--   5. STG_ORG_MANUAL_INPUT     手工填报暂存表
--                                → 承接文化类等无产权系统数据的企业手工填报（支持 Excel 导入）
--                                → 数据审核通过后由跑批程序合并写入 DIM_ORG_HIERARCHY
--
-- 【数据流向】
--   产权登记系统导出
--       └─► DIM_EQUITY_ENTITY（主表）
--       └─► DIM_EQUITY_SHAREHOLDER（子表）
--               │
--               │  每年度跑批（来源标识：产权登记系统）
--               ▼
--   DIM_GROUP1_CATALOG ──► DIM_ORG_HIERARCHY ◄── STG_ORG_MANUAL_INPUT
--                                   │              （手工填报，来源标识：手工填报）
--                                   │  人工补录
--                                   ▼
--                          上级管理单位、核定主业、排序字段、
--                          状态校正、备注等人工字段
--
-- 【跑批策略说明】
--   跑批采用"分字段覆盖"策略：
--     - 系统字段（企业基本信息、投资关系等）：每次跑批全量覆盖，以产权系统为准
--     - 人工字段（上级管理单位、核定主业、排序、备注等）：跑批不覆盖，保护人工维护成果
--   具体逻辑：新企业 INSERT 全量字段（人工字段置 NULL），已有企业仅 UPDATE 系统字段
--
-- 【状态字段说明】
--   每张层级相关的表均设有 status 字段：
--     1 = 正常（在营、有效）
--     0 = 注销/停用（已注销、已退出省属管理范围等）
--   状态字段由系统跑批时根据产权系统数据自动置值，
--   人工也可手动调整（如产权系统尚未更新但已实际注销的情况）。
--
-- 【主键设计说明】
--   各表主键均采用 CHAR(32) 的 MD5 哈希值，生成规则在各表注释中说明。
--   这样做的好处：跨系统/跨环境主键一致，便于增量同步和幂等写入。
--
-- 数据库兼容性：PostgreSQL / MySQL（部分语法需微调）
-- 创建时间：见 update_time 字段
-- ============================================================


-- ============================================================
-- 表1：DIM_GROUP1_CATALOG（省属一级集团名单）
-- ============================================================
-- 【用途】
--   人工维护的省属一级集团权威名单，按年度管理。
--   产权登记系统中"国家出资企业"字段存在不完整、名称不规范等问题，
--   因此需要本表作为校准基准，圈定省属企业的统计范围。
--
-- 【维护方式】
--   每年年初由业务人员确认本年度一级集团名单后录入，
--   全年新增/注销的集团也需及时更新 status 字段。
--
-- 【与其他表的关系】
--   DIM_ORG_HIERARCHY 跑批时，以本表为过滤条件，
--   只有能关联到本表的企业才会被纳入省属组织层级体系。
-- ============================================================
CREATE TABLE IF NOT EXISTS DIM_GROUP1_CATALOG (
    catalog_uuid        CHAR(32)        NOT NULL PRIMARY KEY,
    -- 主键生成规则：md5(group1_id + stat_year)
    -- 保证同一集团在同一年度只有一条记录

    stat_year           INT             NOT NULL,
    -- 统计年度，如：2025
    -- 名单按年度管理，因为集团可能新增或退出

    group1_id           VARCHAR(50)     NOT NULL,
    -- 一级集团统一社会信用代码（18位）
    -- 是关联其他表的核心字段

    group1_fullname     VARCHAR(500)    NOT NULL,
    -- 一级集团工商注册全称，需与产权登记系统中"国家出资企业"字段的名称保持一致
    -- 若名称不一致，跑批时将无法校准，需在此备注并人工处理

    group1_shortname    VARCHAR(50),
    -- 一级集团常用简称，用于报表展示
    -- 如："浪潮集团"、"山能集团"等

    sasac_name          VARCHAR(200),
    -- 所属国资监管机构名称
    -- 如："山东省国资委"、"济南市国资委"等
    -- 用于支持按监管机构分组统计

    status              SMALLINT        NOT NULL DEFAULT 1,
    -- 状态：1=正常，0=注销/退出省属管理范围
    -- 注销的集团保留记录，不物理删除，便于历史数据追溯

    bz                  VARCHAR(500),
    -- 备注，如：集团重组合并说明、名称变更历史等

    update_time         TIMESTAMP
    -- 记录最后更新时间，便于追踪数据变更
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_group1_catalog_id_year
    ON DIM_GROUP1_CATALOG (group1_id, stat_year);
-- 唯一索引：同一集团同一年度只允许一条记录

CREATE INDEX IF NOT EXISTS idx_group1_catalog_year
    ON DIM_GROUP1_CATALOG (stat_year);
-- 按年度查询索引，跑批时频繁使用


-- ============================================================
-- 表2：DIM_EQUITY_ENTITY（标的企业基础信息表）
-- ============================================================
-- 【用途】
--   存储从产权登记系统导出的标的企业基础信息，
--   每家企业每个统计年度对应一条记录。
--
-- 【数据来源】
--   产权登记系统导出的 Excel 文件，经 ETL 程序处理后写入本表。
--   原始 Excel 中一家企业因有多个出资人而存在多行，
--   ETL 时去重取主表字段（前36列），出资人信息写入子表。
--
-- 【注意事项】
--   1. nat_invest_corp_name（国家出资企业）字段不完整，
--      需结合 DIM_GROUP1_CATALOG 校准后才能确定省属归属。
--   2. nat_invest_corp_id / main_investor_id 产权系统未直接提供，
--      由 ETL 程序批量回写（通过名称关联反查社会信用代码）。
--   3. reg_location 字段由 ETL 将原始境内/境外注册地去空格后合并存储。
-- ============================================================
CREATE TABLE IF NOT EXISTS DIM_EQUITY_ENTITY (
    entity_uuid             CHAR(32)        NOT NULL PRIMARY KEY,
    -- 主键生成规则：md5(entity_id + stat_year)

    stat_year               INT             NOT NULL,
    -- 统计年度

    entity_id               VARCHAR(50)     NOT NULL,
    -- 标的企业统一社会信用代码（18位）
    -- 境外企业可能为产权系统自定义编码

    entity_fullname         VARCHAR(500)    NOT NULL,
    -- 企业工商注册全称

    -- ── 集团归属与上级关系 ──────────────────────────────────
    nat_invest_corp_name    VARCHAR(500),
    -- 国家出资企业名称（产权系统原始值）
    -- 即该企业所归属的顶层一级集团名称
    -- ⚠️ 注意：此字段在产权系统中并不完整，需结合 DIM_GROUP1_CATALOG 校准

    nat_invest_corp_id      VARCHAR(50),
    -- 国家出资企业社会信用代码
    -- 产权系统未直接提供，由 ETL 程序通过名称反查后批量回写

    main_investor_name      VARCHAR(500),
    -- 主要出资人名称，即持股比例最大的直接上级股东
    -- 用于推导投资层级中的"上级投资单位"

    main_investor_id        VARCHAR(50),
    -- 主要出资人社会信用代码
    -- 产权系统未直接提供，由 ETL 程序通过名称反查后批量回写

    -- ── 企业分类属性 ────────────────────────────────────────
    enterprise_category     VARCHAR(50),
    -- 企业类别，如：国有全资企业、国有控股企业、国有参股企业、国有实际控制企业

    org_form                VARCHAR(50),
    -- 组织形式，如：有限责任公司、股份有限公司、国有独资公司

    main_industry           VARCHAR(100),
    -- 主要行业（产权登记系统内部分类，非 GB/T 4754 标准）

    -- ── 注册资本 ────────────────────────────────────────────
    currency                VARCHAR(20),
    -- 币种，如：人民币、美元、港元

    reg_capital_orig        DECIMAL(20,4),
    -- 注册资本（原币，万元）
    -- 境外企业以注册地货币计

    reg_capital_cny         DECIMAL(20,4),
    -- 注册资本（折算人民币，万元）

    -- ── 层级信息 ────────────────────────────────────────────
    equity_level            INT,
    -- 企业产权级次（以国家出资企业为基准）
    -- 一级集团=1，一级集团直属子公司=2，以此类推
    -- ⚠️ 注意：此为国家口径，省属口径见 DIM_ORG_HIERARCHY.prov_equity_level

    mgmt_level              INT,
    -- 企业管理级次（以国家出资企业为基准）
    -- ⚠️ 同上，省属口径见 DIM_ORG_HIERARCHY.prov_mgmt_level

    -- ── 日期信息 ────────────────────────────────────────────
    reg_date                DATE,
    -- 企业注册日期（工商登记日期）

    -- ── 与上级关系 ──────────────────────────────────────────
    rel_to_nat_invest_corp  VARCHAR(50),
    -- 与国家出资企业的关系，如：全资、控股、参股、实际控制

    -- ── 上市/并表/特殊标志 ──────────────────────────────────
    is_listed               VARCHAR(2),     -- 是否上市公司：是/否
    is_consolidated         VARCHAR(2),     -- 是否并表：是/否
    has_dormant             VARCHAR(2),     -- 是否存在休眠：是/否
    is_shell                VARCHAR(2),     -- 是否空壳：是/否
    has_proxy_holding       VARCHAR(2),     -- 是否存在个人代持股：是/否
    is_spv                  VARCHAR(2),     -- 是否特殊目的公司（SPV）：是/否
    reg_purpose             VARCHAR(500),   -- 注册目的（SPV 时填写）

    -- ── 国资监管 ────────────────────────────────────────────
    sasac_name              VARCHAR(200),
    -- 国资监管机构名称，如：山东省国资委、济南市国资委

    rel_to_sasac            VARCHAR(200),
    -- 与隶属国资监管机构的关系

    -- ── 境内/境外 ───────────────────────────────────────────
    is_overseas             VARCHAR(10),
    -- 境内/境外（产权系统原始值）

    is_overseas_to_domestic VARCHAR(2),
    -- 是否境外转投境内企业：是/否

    reg_location            VARCHAR(500),
    -- 注册地（境内外合并字段）
    -- ETL 处理规则：将原始"境内注册地"和"境外注册地"去掉空格后合并存入
    -- 境内格式：省-市-区，如"山东省-济南市-历下区"
    -- 境外格式：国家/地区-城市，如"中国香港-香港岛"

    -- ── 出资汇总 ────────────────────────────────────────────
    total_paid_capital_cny  DECIMAL(20,4),
    -- 合计出资实缴资本（折算人民币，万元）
    -- 产权系统快照值，与子表 DIM_EQUITY_SHAREHOLDER 汇总值应一致

    total_paid_capital_orig DECIMAL(20,4),
    -- 合计出资实缴资本（原币，万元）

    -- ── 数据质量管理 ────────────────────────────────────────
    source_system           VARCHAR(50)     DEFAULT '省国资委产权数据导出',
    -- 数据来源标识，便于多数据源时追溯

    update_time             TIMESTAMP
    -- 本条记录最后更新时间
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_equity_entity_id_year
    ON DIM_EQUITY_ENTITY (entity_id, stat_year);
-- 唯一索引：同一企业同一年度只允许一条记录

CREATE INDEX IF NOT EXISTS idx_equity_entity_entity_id
    ON DIM_EQUITY_ENTITY (entity_id);

CREATE INDEX IF NOT EXISTS idx_equity_entity_nat_invest_corp
    ON DIM_EQUITY_ENTITY (nat_invest_corp_name);
-- 按国家出资企业查询，跑批关联 DIM_GROUP1_CATALOG 时频繁使用

CREATE INDEX IF NOT EXISTS idx_equity_entity_stat_year
    ON DIM_EQUITY_ENTITY (stat_year);


-- ============================================================
-- 表3：DIM_EQUITY_SHAREHOLDER（出资人股权信息表）
-- ============================================================
-- 【用途】
--   存储每家标的企业的出资人股权信息，与主表为 1:N 关系。
--   产权登记系统导出的 Excel 中，同一企业因多个出资人而存在多行，
--   ETL 时将出资人相关列（原 Excel 后12列）拆分存入本表。
--
-- 【与主表的关系】
--   通过 entity_uuid 和 entity_id 关联 DIM_EQUITY_ENTITY。
--   查询某企业所有出资人：WHERE entity_id = ? AND stat_year = ?
--   查询某企业主要出资人：上述条件 + ORDER BY equity_ratio DESC LIMIT 1
--
-- 【在层级推导中的作用】
--   跑批生成 DIM_ORG_HIERARCHY 时，
--   通过 shareholder_name = DIM_EQUITY_ENTITY.main_investor_name
--   关联获取主要出资人的持股比例（equity_ratio）等信息。
-- ============================================================
CREATE TABLE IF NOT EXISTS DIM_EQUITY_SHAREHOLDER (
    shareholder_uuid        CHAR(32)        NOT NULL PRIMARY KEY,
    -- 主键生成规则：md5(entity_id + shareholder_id + stat_year)
    -- 若 shareholder_id 为空（如境外企业），可改用 md5(entity_id + shareholder_name + stat_year)

    entity_uuid             CHAR(32)        NOT NULL,
    -- 关联 DIM_EQUITY_ENTITY.entity_uuid

    stat_year               INT             NOT NULL,
    -- 统计年度（冗余，便于按年度直接过滤，避免关联主表）

    entity_id               VARCHAR(50)     NOT NULL,
    -- 标的企业统一社会信用代码（冗余，便于查询）

    entity_fullname         VARCHAR(500),
    -- 标的企业名称（冗余，便于核对数据）

    -- ── 出资人基本信息 ───────────────────────────────────────
    shareholder_name        VARCHAR(500)    NOT NULL,
    -- 出资人名称（工商注册全称）

    shareholder_id          VARCHAR(50),
    -- 出资人统一社会信用代码/组织机构代码
    -- 境外出资人可能没有此字段，国资委产权系统导入的沿用国资监管平台中的编号

    shareholder_category    VARCHAR(100),
    -- 出资人类别，如：国有全资企业、国家和政府机构、境外投资者、社会法人等

    -- ── 出资详情 ────────────────────────────────────────────
    invest_method           VARCHAR(200),
    -- 出资方式，如：货币、实物、知识产权、土地使用权等

    invest_info             VARCHAR(500),
    -- 出资信息描述（产权系统标准分类说明）
    -- 详细描述出资人与标的企业的出资背景

    rel_to_entity           VARCHAR(50),
    -- 出资人与标的企业的关系，如：全资、控股、参股

    -- ── 实缴金额 ────────────────────────────────────────────
    paid_capital_orig       DECIMAL(20,6),
    -- 实缴金额（原币，万元）

    paid_capital_cny        DECIMAL(20,6),
    -- 实缴金额（折算人民币，万元）

    -- ── 认缴金额 ────────────────────────────────────────────
    subscribed_capital_orig DECIMAL(20,6),
    -- 认缴金额（原币，万元）

    subscribed_capital_cny  DECIMAL(20,6),
    -- 认缴金额（折算人民币，万元）

    -- ── 持股比例 ────────────────────────────────────────────
    equity_ratio            DECIMAL(10,4),
    -- 股权比例（百分比，如 70.0000 表示 70%）
    -- 同一企业所有出资人的 equity_ratio 之和理论上应为 100%

    -- ── 数据质量管理 ────────────────────────────────────────
    source_system           VARCHAR(50)     DEFAULT '省国资委产权数据导出',
    update_time             TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_equity_shareholder_entity_uuid
    ON DIM_EQUITY_SHAREHOLDER (entity_uuid);

CREATE INDEX IF NOT EXISTS idx_equity_shareholder_entity_id
    ON DIM_EQUITY_SHAREHOLDER (entity_id, stat_year);
-- 联合索引：按企业+年度查询出资人列表，跑批时高频使用

CREATE INDEX IF NOT EXISTS idx_equity_shareholder_shareholder_id
    ON DIM_EQUITY_SHAREHOLDER (shareholder_id);
-- 按出资人查询其参股的所有企业

CREATE INDEX IF NOT EXISTS idx_equity_shareholder_stat_year
    ON DIM_EQUITY_SHAREHOLDER (stat_year);


-- ============================================================
-- 表4：DIM_ORG_HIERARCHY（年度组织层级表）
-- ============================================================
-- 【用途】
--   省属企业组织层级的核心结果表，融合管理层级和投资层级两个视角。
--   每家企业每个统计年度对应一条记录。
--
-- 【字段分区说明】
--   本表字段分为两类，跑批策略不同：
--
--   ★ 系统字段（跑批自动写入/覆盖）：
--     来自 DIM_EQUITY_ENTITY、DIM_GROUP1_CATALOG 或 STG_ORG_MANUAL_INPUT，
--     每次跑批时自动刷新，反映产权系统或手工填报的最新数据。
--
--   ✎ 人工字段（跑批不覆盖，人工录入/校正）：
--     包括上级管理单位、核定主业、同级排序、状态校正、备注等。
--     新增企业时跑批置 NULL，由业务人员事后补录。
--     若人工已录入值，后续跑批不覆盖，以保护人工维护成果。
--
-- 【跑批执行逻辑】（伪代码）
--   FOR EACH entity IN 本年度产权数据 WHERE 能关联到 DIM_GROUP1_CATALOG:
--     IF 本表中不存在该企业本年度记录:
--       INSERT 全量字段（人工字段置 NULL，status 置 1）
--     ELSE:
--       UPDATE 仅覆盖系统字段（人工字段保持不变）
--   FOR EACH entity IN STG_ORG_MANUAL_INPUT WHERE stat_year = 本年度:
--     （同上逻辑，data_source 标记为"手工填报"）
--
-- 【一级集团校准逻辑】
--   产权系统的 nat_invest_corp_name 字段不完整，
--   跑批时以 DIM_GROUP1_CATALOG 为准进行校准：
--     1. 先用 nat_invest_corp_name 关联 DIM_GROUP1_CATALOG
--     2. 若关联不上，则向上追溯 main_investor_name，再关联
--     3. 若仍关联不上，该企业不写入本表（不在省属范围内）
--
-- 【省属口径层级重算逻辑】
--   产权系统的 equity_level / mgmt_level 以国家出资企业为基准，
--   省属口径需以 DIM_GROUP1_CATALOG 中的一级集团为根节点重新计算：
--     prov_equity_level：在投资层级树中距一级集团的深度（一级集团本身=1，二级集团=2，以此类推）
--     prov_mgmt_level：在管理层级树中距一级集团的深度（一级集团本身=1，二级集团=2，以此类推）
--
-- 【核定主业说明】
--   根据"分级核定、备案监管"原则：
--     - 一级企业的核定主业由国资委核定批复，填报时录入批复内容
--     - 二级及以下企业的核定主业由所属一级集团核定，填报时录入集团核定内容
--   此字段为纯内容记录，不做结构化拆分，方便填报和展示。
--
-- 【数据来源标识说明】
--   data_source 字段用于区分记录的数据来源，便于数据质量管理：
--     '产权登记系统'：来自产权登记系统导出，经 ETL 跑批写入
--     '手工填报'    ：来自 STG_ORG_MANUAL_INPUT，适用于文化类等无产权系统数据的企业
-- ============================================================
CREATE TABLE IF NOT EXISTS DIM_ORG_HIERARCHY (
    hier_uuid               CHAR(32)        NOT NULL PRIMARY KEY,
    -- 主键生成规则：md5(entity_id + stat_year)

    stat_year               INT             NOT NULL,
    -- 统计年度

    -- ════════════════════════════════════════════════
    -- ★ 企业基本信息（系统字段，跑批覆盖）
    -- ════════════════════════════════════════════════
    entity_id               VARCHAR(50)     NOT NULL,
    -- 企业统一社会信用代码

    entity_fullname         VARCHAR(500),
    -- 企业名称

    enterprise_category     VARCHAR(50),
    -- 企业类别（国有全资/控股/参股等）

    is_listed               VARCHAR(2),     -- 是否上市公司：是/否
    is_consolidated         VARCHAR(2),     -- 是否并表：是/否
    is_overseas             VARCHAR(10),    -- 境内/境外
    is_shell                VARCHAR(2),     -- 是否空壳：是/否
    has_dormant             VARCHAR(2),     -- 是否存在休眠：是/否
    has_proxy_holding       VARCHAR(2),     -- 是否存在个人代持股：是/否
    is_spv                  VARCHAR(2),     -- 是否特殊目的公司：是/否

    -- ★ 一级集团归属（系统字段，以 DIM_GROUP1_CATALOG 校准后的结果）
    group1_id               VARCHAR(50),
    -- 所属省属一级集团社会信用代码

    group1_fullname         VARCHAR(500),
    -- 所属省属一级集团全称

    group1_shortname        VARCHAR(50),
    -- 所属省属一级集团简称（来自 DIM_GROUP1_CATALOG.group1_shortname）

    -- ════════════════════════════════════════════════
    -- 投资层级字段
    -- ════════════════════════════════════════════════

    -- ★ 上级投资单位（系统字段，来自产权系统 main_investor_name）
    invest_parent_name      VARCHAR(500),
    -- 上级投资单位名称（主要出资人）
    -- 来源：DIM_EQUITY_ENTITY.main_investor_name

    invest_parent_id        VARCHAR(50),
    -- 上级投资单位社会信用代码
    -- 来源：DIM_EQUITY_ENTITY.main_investor_id（ETL 批量回写字段）

    rel_to_invest_parent    VARCHAR(50),
    -- 与上级投资单位的关系，如：全资、控股、参股
    -- 来源：DIM_EQUITY_ENTITY.rel_to_nat_invest_corp

    equity_ratio_to_parent  DECIMAL(10,4),
    -- 上级投资单位持股比例（%）
    -- 来源：DIM_EQUITY_SHAREHOLDER 中 shareholder_name = main_investor_name 的 equity_ratio

    equity_level_national   INT,
    -- 产权级次（国家口径，来自产权系统原始值）
    -- 以国家出资企业为根节点计算

    -- ★ 省属口径投资级次（系统字段，跑批重算）
    prov_equity_level       INT,
    -- 产权级次（省属口径）
    -- 以 DIM_GROUP1_CATALOG 中的一级集团为根节点（=1）重新计算
    -- 跑批时根据 invest_parent_id 递归计算树深度

    -- ✎ 同级投资单位排序（人工字段，跑批不覆盖）
    invest_sort_order       INT,
    -- 在同一上级投资单位下，本企业的展示排序号
    -- 由业务人员手工录入，建议使用步长为1的整数（如1、2、3）

    -- ★ 投资层级状态（系统字段，跑批置值；人工可覆盖）
    invest_status           SMALLINT        NOT NULL DEFAULT 1,
    -- 投资层级状态：1=正常，0=注销/停用
    -- 跑批规则：若产权系统中该企业已注销，置0；否则置1
    -- 人工可覆盖：如产权系统未及时更新，业务人员可手动将其置0

    -- ════════════════════════════════════════════════
    -- 管理层级字段
    -- ════════════════════════════════════════════════

    -- ✎ 上级管理单位（人工字段，跑批不覆盖）
    mgmt_parent_id          VARCHAR(50),
    -- 上级管理单位社会信用代码
    -- ⚠️ 管理关系 ≠ 股权关系，系统无法推导，必须人工录入
    -- 新企业跑批写入时此字段为 NULL，由业务人员事后补录

    mgmt_parent_name        VARCHAR(500),
    -- 上级管理单位名称（人工录入，与 mgmt_parent_id 对应）

    mgmt_level_national     INT,
    -- 管理级次（国家口径，来自产权系统原始值）

    -- ★ 省属口径管理级次（系统字段，跑批重算）
    prov_mgmt_level         INT,
    -- 管理级次（省属口径）
    -- 以 DIM_GROUP1_CATALOG 中的一级集团为根节点（=1）重新计算
    -- 跑批时根据 mgmt_parent_id 递归计算树深度
    -- ⚠️ 依赖人工录入的 mgmt_parent_id，若尚未录入则此字段为 NULL

    -- ✎ 同级管理单位排序（人工字段，跑批不覆盖）
    mgmt_sort_order         INT,
    -- 在同一上级管理单位下，本企业的展示排序号
    -- 由业务人员手工录入，建议使用步长为1的整数（如1、2、3）

    -- ★ 管理层级状态（系统字段，跑批置值；人工可覆盖）
    mgmt_status             SMALLINT        NOT NULL DEFAULT 1,
    -- 管理层级状态：1=正常，0=注销/停用
    -- 规则同 invest_status

    -- ════════════════════════════════════════════════
    -- ✎ 核定主业（人工字段，跑批不覆盖）
    -- ════════════════════════════════════════════════
    main_business           VARCHAR(1000),
    -- 核定主业内容，纯文本记录，不做结构化拆分
    -- 填报规则（依据"分级核定、备案监管"原则）：
    --   · 一级企业：填写国资委核定批复的主业内容
    --               如："煤炭开采和洗选；电力生产和供应等"
    --   · 二级及以下企业：填写所属一级集团核定的主业内容
    --               如："软件开发；信息技术服务等"
   

    -- ════════════════════════════════════════════════
    -- 数据质量与维护管理
    -- ════════════════════════════════════════════════

    data_source             VARCHAR(50)     NOT NULL DEFAULT '产权登记系统',
    -- 数据来源标识（系统字段，写入时自动赋值，跑批覆盖）
    -- 可选值：
    --   '产权登记系统' → 来自产权登记系统导出，经 ETL 跑批写入（默认值）
    --   '手工填报'     → 来自 STG_ORG_MANUAL_INPUT，适用于文化类等无产权系统数据的企业
    -- 作用：便于快速识别数据来源，辅助数据质量分析
    --       如统计"手工填报企业占比"、"产权系统覆盖率"等

    is_manually_verified    VARCHAR(2)      DEFAULT '否',
    -- 是否已经人工核验：是/否（人工字段，跑批不覆盖）
    -- 人工完成上级管理单位录入、核定主业填写、排序确认后，将此字段置"是"
    -- 便于统计人工维护进度，也便于区分已核验和待核验的数据

    bz                      VARCHAR(500),
    -- 备注（人工字段，跑批不覆盖）
    -- 用于记录特殊情况说明，如：
    --   "该企业管理关系已于2025年3月调整至XX集团"
    --   "产权系统名称与工商注册名称不一致，以工商为准"
    --   "文化类企业，无产权系统数据，手工填报"

    batch_time              TIMESTAMP,
    -- 最后一次跑批时间（系统字段），用于追踪数据新鲜度

    update_time             TIMESTAMP
    -- 记录最后更新时间（跑批或人工修改均更新此字段）
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_org_hierarchy_id_year
    ON DIM_ORG_HIERARCHY (entity_id, stat_year);
-- 唯一索引：同一企业同一年度只允许一条记录

CREATE INDEX IF NOT EXISTS idx_org_hierarchy_group1_year
    ON DIM_ORG_HIERARCHY (group1_id, stat_year);
-- 按一级集团+年度查询下属企业，报表层高频使用

CREATE INDEX IF NOT EXISTS idx_org_hierarchy_invest_parent
    ON DIM_ORG_HIERARCHY (invest_parent_id, stat_year);
-- 按上级投资单位查询直属子公司，构建投资层级树时使用

CREATE INDEX IF NOT EXISTS idx_org_hierarchy_mgmt_parent
    ON DIM_ORG_HIERARCHY (mgmt_parent_id, stat_year);
-- 按上级管理单位查询直属子单位，构建管理层级树时使用

CREATE INDEX IF NOT EXISTS idx_org_hierarchy_stat_year
    ON DIM_ORG_HIERARCHY (stat_year);

CREATE INDEX IF NOT EXISTS idx_org_hierarchy_invest_status
    ON DIM_ORG_HIERARCHY (invest_status, stat_year);

CREATE INDEX IF NOT EXISTS idx_org_hierarchy_mgmt_status
    ON DIM_ORG_HIERARCHY (mgmt_status, stat_year);

CREATE INDEX IF NOT EXISTS idx_org_hierarchy_data_source
    ON DIM_ORG_HIERARCHY (data_source, stat_year);
-- 按数据来源查询，便于统计产权系统覆盖率与手工填报占比


-- ============================================================
-- 表5：STG_ORG_MANUAL_INPUT（手工填报暂存表）
-- ============================================================
-- 【用途】
--   承接文化类等无产权登记系统数据的企业手工填报，
--   支持业务人员通过 Excel 模板导入。
--   本表为暂存区（Staging），数据经人工确认后由跑批程序
--   合并写入 DIM_ORG_HIERARCHY，并将 data_source 标记为"手工填报"。
--
-- 【适用场景】
--   主要适用于以下未接入产权登记系统的企业：
--     - 文化类企业（如省属文化传媒集团下属单位）
--     - 其他因历史原因未纳入产权系统的企业
--   未来若上述企业接入了产权系统，仅需新增一条数据管道，
--   本表和 DIM_ORG_HIERARCHY 的结构无需改动。
--
-- 【Excel 导入模板字段对照】
--   本表字段与 DIM_ORG_HIERARCHY 中人工可填写的字段一一对应，
--   建议 Excel 模板按以下顺序排列列头（标*为必填）：
--     统一社会信用代码*、企业全称*、
--     所属一级集团社会信用代码*、所属一级集团全称*、
--     省属管理级次*、上级管理单位社会信用代码*、上级管理单位名称*、
--     省属产权级次*、上级投资单位社会信用代码*、上级投资单位名称*、
--     核定主业*、备注
--
-- 【与 DIM_ORG_HIERARCHY 的合并规则】
--   跑批合并时逻辑同产权系统数据：
--     - 本表中不存在于 DIM_ORG_HIERARCHY 的企业：INSERT，data_source='手工填报'
--     - 本表中已存在于 DIM_ORG_HIERARCHY 的企业：UPDATE 系统字段，人工字段不覆盖
--   合并完成后，暂存表数据可保留，便于追溯原始填报记录。
-- ============================================================
CREATE TABLE IF NOT EXISTS STG_ORG_MANUAL_INPUT (
    stg_uuid                CHAR(32)        NOT NULL PRIMARY KEY,
    -- 主键生成规则：md5(entity_id + stat_year + 'manual')

    stat_year               INT             NOT NULL,
    -- 统计年度（必填）

    -- ── 企业基本信息（必填项） ──────────────────────────────
    entity_id               VARCHAR(50)     NOT NULL,
    -- 企业统一社会信用代码（必填）
    -- 若为尚未办理工商登记的企业，可暂用内部编号，后续补全

    entity_fullname         VARCHAR(500)    NOT NULL,
    -- 企业工商注册全称（必填）

    group1_id               VARCHAR(50),
    -- 所属一级集团社会信用代码（18位），与 DIM_GROUP1_CATALOG.group1_id 一致
    -- 填报/导入时必填，便于跑批直接关联一级集团

    group1_fullname         VARCHAR(500)    NOT NULL,
    -- 所属一级集团全称（必填）
    -- 填写时需与 DIM_GROUP1_CATALOG.group1_fullname 保持一致，
    -- 跑批时通过 group1_id 或本字段关联 DIM_GROUP1_CATALOG

    -- ── 企业基本属性（选填） ────────────────────────────────
    enterprise_category     VARCHAR(50),
    -- 企业类别，如：国有全资企业、国有控股企业

    org_form                VARCHAR(50),
    -- 组织形式，如：有限责任公司、股份有限公司

    is_overseas             VARCHAR(10),
    -- 境内/境外

    reg_location            VARCHAR(500),
    -- 注册地，格式同 DIM_EQUITY_ENTITY.reg_location

    currency                VARCHAR(20),
    -- 币种，如：人民币

    reg_capital_cny         DECIMAL(20,4),
    -- 注册资本（折算人民币，万元）

    is_listed               VARCHAR(2),     -- 是否上市公司：是/否
    is_consolidated         VARCHAR(2),     -- 是否并表：是/否
    is_shell                VARCHAR(2),     -- 是否空壳：是/否

    -- ── 投资层级信息（选填） ────────────────────────────────
    invest_parent_id        VARCHAR(50),
    -- 上级投资单位社会信用代码（18位），填报/导入时与名称一并填写

    invest_parent_name      VARCHAR(500),
    -- 上级投资单位名称（主要出资人）
    -- 手工填报时与 invest_parent_id 一并填写，跑批时直接使用

    rel_to_invest_parent    VARCHAR(50),
    -- 与上级投资单位的关系，如：全资、控股、参股

    equity_ratio_to_parent  DECIMAL(10,4),
    -- 上级投资单位持股比例（%）

    equity_level            INT,
    -- 产权级次（按省属口径填写，一级集团填1，以此类推）

    invest_sort_order       INT,
    -- 同级投资单位排序号

    -- ── 管理层级信息（选填） ────────────────────────────────
    mgmt_parent_id          VARCHAR(50),
    -- 上级管理单位社会信用代码（18位），填报/导入时与名称一并填写

    mgmt_parent_name        VARCHAR(500),
    -- 上级管理单位名称
    -- 手工填报时与 mgmt_parent_id 一并填写，跑批时直接使用

    mgmt_level              INT,
    -- 管理级次（按省属口径填写）

    mgmt_sort_order         INT,
    -- 同级管理单位排序号

    -- ── 核定主业（选填） ────────────────────────────────────
    main_business           VARCHAR(1000),
    -- 核定主业内容，填写规则同 DIM_ORG_HIERARCHY.main_business

    -- ── 填报管理 ────────────────────────────────────────────
    bz                      VARCHAR(500),
    -- 备注，如：填报原因、数据来源说明等

    import_batch            VARCHAR(100),
    -- 导入批次标识，建议格式：YYYYMMDD_序号，如"20250310_001"
    -- 便于追溯某次 Excel 导入的所有记录，出现问题时可按批次回滚

    submit_user             VARCHAR(100),
    -- 填报人姓名或工号

    submit_time             TIMESTAMP,
    -- 填报/导入时间，由系统自动记录

    update_time             TIMESTAMP
    -- 记录最后更新时间
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_stg_manual_id_year
    ON STG_ORG_MANUAL_INPUT (entity_id, stat_year);
-- 唯一索引：同一企业同一年度只允许一条暂存记录
-- 重复导入时应提示用户并决定是否覆盖

CREATE INDEX IF NOT EXISTS idx_stg_manual_stat_year
    ON STG_ORG_MANUAL_INPUT (stat_year);

CREATE INDEX IF NOT EXISTS idx_stg_manual_import_batch
    ON STG_ORG_MANUAL_INPUT (import_batch);
-- 按导入批次查询，便于批次级别的数据核查和回滚


-- ============================================================
-- 跑批参考 SQL
-- ============================================================
-- 【执行频率】每年度数据更新后执行一次，或按需补跑
-- 【执行前置条件】
--   Step 0a：确保 DIM_GROUP1_CATALOG 本年度名单已维护完毕
--   Step 0b：确保 DIM_EQUITY_ENTITY / DIM_EQUITY_SHAREHOLDER 本年度数据已导入
--   Step 0c：确保 STG_ORG_MANUAL_INPUT 本年度手工填报数据已录入并核查完毕
-- 【执行顺序】
--   Step 1：产权系统数据 → DIM_ORG_HIERARCHY（新增企业 INSERT）
--   Step 2：产权系统数据 → DIM_ORG_HIERARCHY（已有企业系统字段 UPDATE）
--   Step 3：手工填报数据 → DIM_ORG_HIERARCHY（文化类等企业合并写入）
--   Step 4：省属口径投资级次递归重算
--   Step 5：省属口径管理级次递归重算（依赖人工已录入的上级管理单位）
-- ============================================================
/*

-- ─────────────────────────────────────────────────────────────
-- Step 1：产权系统新增企业 INSERT
-- 人工字段（mgmt_parent、核定主业、排序、备注等）均置 NULL，待人工补录
-- ─────────────────────────────────────────────────────────────
INSERT INTO DIM_ORG_HIERARCHY (
    hier_uuid,
    stat_year,
    entity_id, entity_fullname, enterprise_category,
    is_listed, is_consolidated, is_overseas, is_shell,
    has_dormant, has_proxy_holding, is_spv,
    group1_id, group1_fullname, group1_shortname,
    invest_parent_name, invest_parent_id,
    rel_to_invest_parent, equity_ratio_to_parent,
    equity_level_national, prov_equity_level,
    invest_status,
    mgmt_level_national,
    mgmt_status,
    data_source,
    is_manually_verified,
    batch_time, update_time
    -- 以下人工字段不在列表中，新增时置 NULL：
    -- invest_sort_order, mgmt_parent_id, mgmt_parent_name,
    -- mgmt_sort_order, main_business, bz
)
SELECT
    md5(e.entity_id || CAST(e.stat_year AS VARCHAR)),
    e.stat_year,
    e.entity_id,
    e.entity_fullname,
    e.enterprise_category,
    e.is_listed, e.is_consolidated, e.is_overseas, e.is_shell,
    e.has_dormant, e.has_proxy_holding, e.is_spv,

    -- 一级集团归属：用 nat_invest_corp_name 关联 DIM_GROUP1_CATALOG 校准
    g.group1_id,
    g.group1_fullname,
    g.group1_shortname,

    -- 上级投资单位：直接取产权系统"主要出资人"字段
    e.main_investor_name,
    e.main_investor_id,

    -- 与上级投资单位的关系
    e.rel_to_nat_invest_corp,

    -- 主要出资人的持股比例：关联股权子表获取
    s.equity_ratio,

    -- 投资级次（国家口径）
    e.equity_level,

    -- 省属口径投资级次：先填入国家口径值，Step 4 递归重算
    e.equity_level,

    -- 投资层级状态：默认正常
    1,

    -- 管理级次（国家口径）
    e.mgmt_level,

    -- 管理层级状态：默认正常
    1,

    -- 数据来源标识
    '产权登记系统',

    -- 是否已人工核验：新增记录默认否
    '否',

    NOW(), NOW()

FROM DIM_EQUITY_ENTITY e

-- 关联 DIM_GROUP1_CATALOG，只有能校准到省属一级集团的企业才纳入
JOIN DIM_GROUP1_CATALOG g
    ON g.group1_fullname = e.nat_invest_corp_name
    AND g.stat_year      = e.stat_year
    AND g.status         = 1

-- 关联股权子表，获取主要出资人的持股比例
LEFT JOIN DIM_EQUITY_SHAREHOLDER s
    ON  s.entity_id        = e.entity_id
    AND s.stat_year        = e.stat_year
    AND s.shareholder_name = e.main_investor_name

WHERE e.stat_year = 2025

-- 只插入本年度尚未存在的企业，避免覆盖已有人工维护内容
AND NOT EXISTS (
    SELECT 1 FROM DIM_ORG_HIERARCHY h
    WHERE h.entity_id = e.entity_id
      AND h.stat_year = e.stat_year
);


-- ─────────────────────────────────────────────────────────────
-- Step 2：产权系统已有企业 UPDATE（仅刷新系统字段）
-- ⚠️ 人工字段不参与 UPDATE，保护人工维护成果
-- ─────────────────────────────────────────────────────────────
UPDATE DIM_ORG_HIERARCHY h
SET
    entity_fullname         = e.entity_fullname,
    enterprise_category     = e.enterprise_category,
    is_listed               = e.is_listed,
    is_consolidated         = e.is_consolidated,
    is_overseas             = e.is_overseas,
    is_shell                = e.is_shell,
    has_dormant             = e.has_dormant,
    has_proxy_holding       = e.has_proxy_holding,
    is_spv                  = e.is_spv,
    group1_id               = g.group1_id,
    group1_fullname         = g.group1_fullname,
    group1_shortname        = g.group1_shortname,
    invest_parent_name      = e.main_investor_name,
    invest_parent_id        = e.main_investor_id,
    rel_to_invest_parent    = e.rel_to_nat_invest_corp,
    equity_ratio_to_parent  = s.equity_ratio,
    equity_level_national   = e.equity_level,
    prov_equity_level       = e.equity_level,   -- Step 4 递归重算
    mgmt_level_national     = e.mgmt_level,
    data_source             = '产权登记系统',
    batch_time              = NOW(),
    update_time             = NOW()
    -- ⚠️ 以下人工字段不在 SET 中，跑批不覆盖：
    --    invest_sort_order, invest_status（人工校正值保留）
    --    mgmt_parent_id, mgmt_parent_name, mgmt_sort_order
    --    mgmt_status（人工校正值保留）
    --    main_business, is_manually_verified, bz

FROM DIM_EQUITY_ENTITY e
JOIN DIM_GROUP1_CATALOG g
    ON g.group1_fullname = e.nat_invest_corp_name
    AND g.stat_year      = e.stat_year
    AND g.status         = 1
LEFT JOIN DIM_EQUITY_SHAREHOLDER s
    ON  s.entity_id        = e.entity_id
    AND s.stat_year        = e.stat_year
    AND s.shareholder_name = e.main_investor_name
WHERE e.stat_year = 2025
  AND h.entity_id = e.entity_id
  AND h.stat_year = e.stat_year;


-- ─────────────────────────────────────────────────────────────
-- Step 3：手工填报数据合并写入（文化类等无产权系统数据的企业）
-- 逻辑同 Step 1/2，data_source 标记为"手工填报"
-- ─────────────────────────────────────────────────────────────

-- Step 3a：手工填报新增企业 INSERT
INSERT INTO DIM_ORG_HIERARCHY (
    hier_uuid,
    stat_year,
    entity_id, entity_fullname, enterprise_category,
    is_listed, is_consolidated, is_overseas,
    is_shell, reg_location,
    group1_id, group1_fullname, group1_shortname,
    invest_parent_name, rel_to_invest_parent,
    equity_ratio_to_parent, prov_equity_level,
    invest_sort_order, invest_status,
    mgmt_parent_name, prov_mgmt_level,
    mgmt_sort_order, mgmt_status,
    main_business,
    data_source,
    is_manually_verified,
    bz,
    batch_time, update_time
)
SELECT
    md5(m.entity_id || CAST(m.stat_year AS VARCHAR)),
    m.stat_year,
    m.entity_id,
    m.entity_fullname,
    m.enterprise_category,
    m.is_listed, m.is_consolidated, m.is_overseas,
    m.is_shell, m.reg_location,

    -- 通过填报的一级集团名称关联获取 group1_id 等信息
    g.group1_id,
    g.group1_fullname,
    g.group1_shortname,

    m.invest_parent_name,
    m.rel_to_invest_parent,
    m.equity_ratio_to_parent,
    m.equity_level,         -- 手工填报时直接填省属口径级次

    m.invest_sort_order,
    1,                      -- 投资层级状态：默认正常

    m.mgmt_parent_name,
    m.mgmt_level,           -- 手工填报时直接填省属口径级次

    m.mgmt_sort_order,
    1,                      -- 管理层级状态：默认正常

    m.main_business,

    -- 数据来源标识：手工填报
    '手工填报',

    -- 新增记录默认未人工核验（手工填报本身即一种人工行为，
    -- 此字段留给后续二次确认用，可视需求调整为默认"是"）
    '否',

    m.bz,
    NOW(), NOW()

FROM STG_ORG_MANUAL_INPUT m

-- 关联 DIM_GROUP1_CATALOG，校准一级集团信息
JOIN DIM_GROUP1_CATALOG g
    ON g.group1_fullname = m.group1_fullname
    AND g.stat_year      = m.stat_year
    AND g.status         = 1

WHERE m.stat_year = 2025

-- 只插入尚不存在的企业
AND NOT EXISTS (
    SELECT 1 FROM DIM_ORG_HIERARCHY h
    WHERE h.entity_id = m.entity_id
      AND h.stat_year = m.stat_year
);

-- Step 3b：手工填报已有企业 UPDATE（仅刷新系统字段）
UPDATE DIM_ORG_HIERARCHY h
SET
    entity_fullname         = m.entity_fullname,
    enterprise_category     = m.enterprise_category,
    is_listed               = m.is_listed,
    is_consolidated         = m.is_consolidated,
    is_overseas             = m.is_overseas,
    is_shell                = m.is_shell,
    group1_id               = g.group1_id,
    group1_fullname         = g.group1_fullname,
    group1_shortname        = g.group1_shortname,
    invest_parent_name      = m.invest_parent_name,
    rel_to_invest_parent    = m.rel_to_invest_parent,
    equity_ratio_to_parent  = m.equity_ratio_to_parent,
    prov_equity_level       = m.equity_level,
    prov_mgmt_level         = m.mgmt_level,
    data_source             = '手工填报',
    batch_time              = NOW(),
    update_time             = NOW()
    -- ⚠️ 人工字段同样不覆盖：
    --    invest_sort_order, mgmt_parent_name, mgmt_sort_order
    --    main_business, invest_status, mgmt_status, bz

FROM STG_ORG_MANUAL_INPUT m
JOIN DIM_GROUP1_CATALOG g
    ON g.group1_fullname = m.group1_fullname
    AND g.stat_year      = m.stat_year
    AND g.status         = 1
WHERE m.stat_year = 2025
  AND h.entity_id = m.entity_id
  AND h.stat_year = m.stat_year;


-- ─────────────────────────────────────────────────────────────
-- Step 4：省属口径投资级次递归重算
-- 以一级集团（prov_equity_level=1）为根，沿 invest_parent_id 向下递归
-- 产权系统和手工填报的企业均参与重算
-- ─────────────────────────────────────────────────────────────
WITH RECURSIVE invest_tree AS (

    -- 根节点：一级集团本身
    SELECT
        entity_id,
        1 AS prov_equity_level
    FROM DIM_ORG_HIERARCHY
    WHERE stat_year = 2025
      AND group1_id = entity_id   -- 一级集团：自身即为集团根节点

    UNION ALL

    -- 递归：沿上级投资单位向下展开
    SELECT
        h.entity_id,
        t.prov_equity_level + 1
    FROM DIM_ORG_HIERARCHY h
    JOIN invest_tree t ON h.invest_parent_id = t.entity_id
    WHERE h.stat_year = 2025
      AND t.prov_equity_level < 15   -- 防止循环引用，限制最大深度15层

)
UPDATE DIM_ORG_HIERARCHY h
SET    prov_equity_level = t.prov_equity_level,
       update_time       = NOW()
FROM   invest_tree t
WHERE  h.entity_id = t.entity_id
  AND  h.stat_year = 2025;


-- ─────────────────────────────────────────────────────────────
-- Step 5：省属口径管理级次递归重算
-- 逻辑同 Step 4，但沿 mgmt_parent_id 递归
-- ⚠️ 依赖人工已录入的 mgmt_parent_id；
--    mgmt_parent_id 未录入的企业此步骤不更新，prov_mgmt_level 保持 NULL
-- ⚠️ 可随时补跑：每完成一批上级管理单位录入后即可执行，无需等全部录完
-- ─────────────────────────────────────────────────────────────
WITH RECURSIVE mgmt_tree AS (

    -- 根节点：一级集团
    SELECT
        entity_id,
        1 AS prov_mgmt_level
    FROM DIM_ORG_HIERARCHY
    WHERE stat_year = 2025
      AND group1_id = entity_id

    UNION ALL

    -- 递归：沿上级管理单位向下展开
    SELECT
        h.entity_id,
        t.prov_mgmt_level + 1
    FROM DIM_ORG_HIERARCHY h
    JOIN mgmt_tree t ON h.mgmt_parent_id = t.entity_id
    WHERE h.stat_year = 2025
      AND t.prov_mgmt_level < 15

)
UPDATE DIM_ORG_HIERARCHY h
SET    prov_mgmt_level = t.prov_mgmt_level,
       update_time     = NOW()
FROM   mgmt_tree t
WHERE  h.entity_id = t.entity_id
  AND  h.stat_year = 2025;

*/
