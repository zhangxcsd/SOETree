<template>
  <div class="tree-page">
    <el-card>
      <template #header>
        <span>组织层级树</span>
      </template>
      <div class="toolbar">
        <el-radio-group v-model="viewType" @change="load">
          <el-radio-button value="invest">产权层级树</el-radio-button>
          <el-radio-button value="mgmt">管理层级树</el-radio-button>
        </el-radio-group>
        <el-select v-model="year" placeholder="年度" style="width: 100px" @change="load">
          <el-option v-for="y in years" :key="y" :label="`${y}年`" :value="y" />
        </el-select>
        <el-select v-model="group1Id" placeholder="一级集团" style="width: 220px" @change="load">
          <el-option v-for="g in group1List" :key="g.group1_id" :label="g.group1_fullname" :value="g.group1_id" />
        </el-select>
        <el-button @click="toggleExpandAll">{{ allExpanded ? '收起到 1 级' : '展开全部' }}</el-button>
        <el-button @click="fullscreen = !fullscreen">{{ fullscreen ? '退出全屏' : '全屏' }}</el-button>
      </div>
      <div class="legend">
        <span class="legend-item"><span class="dot dot-quanzi" />全资</span>
        <span class="legend-item"><span class="dot dot-konggu" />控股</span>
        <span class="legend-item"><span class="dot dot-cangu" />参股</span>
        <span class="legend-item"><span class="dot dot-inactive" />已注销/非在营</span>
      </div>
      <!-- 产权树/管理树共用同一棵树与连线样式，切换 Tab 仅更换数据 -->
      <div
        class="tree-container"
        :style="{ height: fullscreen ? 'calc(100vh - 200px)' : '520px' }"
        v-loading="loading"
      >
        <el-tree
          ref="treeRef"
          :key="treeKey"
          v-if="treeData.length"
          :data="treeData"
          node-key="id"
          :default-expand-all="allExpanded"
          :default-expanded-keys="allExpanded ? [] : defaultExpandedKeys"
          highlight-current
          :expand-on-click-node="false"
          :indent="24"
          @node-click="onNodeClick"
        >
          <template #default="{ data }">
            <span :class="['node-label', statusClass(data)]">
              {{ data.entity_fullname }}（{{ viewType === 'invest' ? '产权' : '管理' }}{{ viewType === 'invest' ? (data.prov_equity_level ?? '-') : (data.prov_mgmt_level ?? '-') }}级
              <template v-if="data.rel_to_invest_parent"> · {{ data.rel_to_invest_parent }}</template>）
            </span>
          </template>
        </el-tree>
        <el-empty v-else description="请选择年度和一级集团" />
      </div>
    </el-card>

    <el-drawer v-model="detailVisible" title="企业详情" size="720px">
      <template v-if="detail">
        <el-descriptions :column="1" border>
          <el-descriptions-item label="企业名称">{{ detail.entity_fullname || '—' }}</el-descriptions-item>
          <el-descriptions-item label="统一社会信用代码">{{ detail.entity_id || '—' }}</el-descriptions-item>
          <el-descriptions-item label="所属一级集团">{{ detail.group1_fullname || '—' }}</el-descriptions-item>
        </el-descriptions>
        <el-divider content-position="left">管理层级</el-divider>
        <!-- 管理层级字段顺序与“主业与层级维护”保持一致 -->
        <el-form :model="editForm" label-width="130px" size="small">
          <el-form-item label="省属管理级次">
            <el-input-number
              v-model="editForm.prov_mgmt_level"
              :min="1"
              :max="20"
              style="width: 100%"
              :disabled="viewType !== 'mgmt'"
            />
          </el-form-item>
          <el-form-item label="上级管理单位">
            <el-autocomplete
              v-model="editForm.mgmt_parent_name"
              :fetch-suggestions="searchParent"
              placeholder="输入关键字搜索"
              value-key="entity_fullname"
              @select="onSelectMgmtParent"
              style="width: 100%"
              :disabled="viewType !== 'mgmt'"
            />
          </el-form-item>
          <el-form-item label="上级管理单位代码">
            <el-input v-model="editForm.mgmt_parent_id" disabled />
          </el-form-item>
          <el-form-item label="管理排序号">
            <el-input-number v-model="editForm.mgmt_sort_order" :min="0" style="width: 100%" :disabled="viewType !== 'mgmt'" />
          </el-form-item>

          <el-divider content-position="left">产权层级</el-divider>
          <el-form-item label="省属产权级次">
            <el-input-number
              v-model="editForm.prov_equity_level"
              :min="1"
              :max="20"
              style="width: 100%"
              :disabled="!canEditInvestFields"
            />
          </el-form-item>
          <el-form-item label="上级产权单位">
            <el-autocomplete
              v-model="editForm.invest_parent_name"
              :fetch-suggestions="searchParent"
              placeholder="输入关键字搜索"
              value-key="entity_fullname"
              @select="onSelectInvestParent"
              style="width: 100%"
              :disabled="!canEditInvestFields"
            />
          </el-form-item>
          <el-form-item label="上级产权单位代码">
            <el-input v-model="editForm.invest_parent_id" disabled />
          </el-form-item>
          <el-form-item label="产权排序号">
            <el-input-number v-model="editForm.invest_sort_order" :min="0" style="width: 100%" :disabled="viewType !== 'invest'" />
          </el-form-item>
          <el-alert
            v-if="viewType === 'invest' && !equityEditableInSource"
            type="info"
            :closable="false"
            show-icon
            style="margin: -4px 0 8px 0"
            description="来源为产权登记数据的企业，其产权级次和上级产权单位通常由系统导入/跑批确定，建议在源系统中调整。"
          />
          <el-divider content-position="left">主业与核验</el-divider>
          <el-form-item label="核定主业">
            <el-input v-model="editForm.main_business" type="textarea" :rows="2" disabled />
          </el-form-item>
          <el-form-item label="是否已核验">
            <el-select v-model="editForm.is_manually_verified" style="width: 100%" disabled>
              <el-option label="是" value="是" />
              <el-option label="否" value="否" />
            </el-select>
          </el-form-item>
          <el-form-item label="备注">
            <el-input v-model="editForm.bz" type="textarea" :rows="2" disabled />
          </el-form-item>
        </el-form>
      </template>
      <template #footer>
        <el-button @click="detailVisible = false">关闭</el-button>
        <el-button type="primary" :loading="saving" @click="saveFromTree">保存</el-button>
      </template>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, onMounted, reactive, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { getInvestTree, getMgmtTree } from '../api/tree'
import { getGroup1List, getGroup1Years } from '../api/group1'
import { updateHierarchy, searchParent as apiSearchParent } from '../api/hierarchy'

const viewType = ref('invest')
const year = ref(new Date().getFullYear())
const group1Id = ref('')
const years = ref([])
const group1List = ref([])
const treeData = ref([])
const loading = ref(false)
const fullscreen = ref(false)
const treeKey = ref(0)
const allExpanded = ref(false)
const defaultExpandedKeys = ref([])
const treeRef = ref()
const lastClickInfo = ref({ id: null, time: 0 })
const detailVisible = ref(false)
const detail = ref(null)

const editForm = reactive({
  hier_uuid: '',
  mgmt_parent_id: '',
  mgmt_parent_name: '',
  mgmt_sort_order: null,
  prov_mgmt_level: null,
  prov_equity_level: null,
  invest_parent_id: '',
  invest_parent_name: '',
  invest_sort_order: null,
  data_source: '',
  main_business: '',
  is_manually_verified: '否',
  bz: ''
})
const saving = ref(false)

const equityEditableInSource = computed(
  () => detail.value && (detail.value.data_source === '手工填报' || detail.value.data_source === '有限合伙数据')
)
const canEditInvestFields = computed(() => viewType.value === 'invest' && equityEditableInSource.value)

function statusClass(data) {
  if (data.invest_status === 0 || data.mgmt_status === 0) return 'status-inactive'
  if (data.rel_to_invest_parent === '全资') return 'rel-quanzi'
  if (data.rel_to_invest_parent === '控股') return 'rel-konggu'
  if (data.rel_to_invest_parent === '参股') return 'rel-cangu'
  return ''
}

async function load() {
  if (!year.value || !group1Id.value) {
    treeData.value = []
    return
  }
  loading.value = true
  try {
    const fn = viewType.value === 'invest' ? getInvestTree : getMgmtTree
    const raw = await fn(year.value, group1Id.value)
    treeData.value = viewType.value === 'mgmt' ? buildMgmtTreeWithUnassigned(raw) : raw
    allExpanded.value = false
    computeDefaultExpandedKeys()
    treeKey.value += 1
  } catch {
    treeData.value = []
  } finally {
    loading.value = false
  }
}

// 管理层级树：从一级向末级构建，有关联的直接挂载，未形成上下级的挂到「未指定上级」
function buildMgmtTreeWithUnassigned(rawRoots) {
  const roots = rawRoots || []
  if (!roots.length) return []

  // 扁平化原始节点（保留引用）
  const origNodes = []
  function dfsOrig(n) {
    if (!n || !n.id) return
    origNodes.push(n)
    ;(n.children || []).forEach(child => dfsOrig(child))
  }
  roots.forEach(r => dfsOrig(r))
  if (!origNodes.length) return []

  const origById = new Map()
  origNodes.forEach(n => {
    origById.set(n.id, n)
    if (String(n.id) !== n.id) origById.set(String(n.id), n)
  })
  const getOrigById = (id) => origById.get(id) ?? (id != null ? origById.get(String(id)) : null)

  // 根节点：当前选中的一级集团（兼容 id 字符串/数字）
  const g1Id = group1Id.value
  const rootOrig = getOrigById(g1Id) ?? origNodes.find((n) => n.prov_mgmt_level === 1 && (n.entity_id === g1Id || String(n.entity_id) === String(g1Id)))
  if (!rootOrig) {
    return roots
  }

  const cloneById = new Map()
  function cloneNode(n) {
    return { ...n, children: [] }
  }
  origNodes.forEach((n) => {
    cloneById.set(n.id, cloneNode(n))
    if (String(n.id) !== n.id) cloneById.set(String(n.id), cloneById.get(n.id))
  })
  const getCloneById = (id) => cloneById.get(id) ?? (id != null ? cloneById.get(String(id)) : null)

  const root = getCloneById(rootOrig.id)
  const unassigned3 = []
  const unassigned4 = []
  const unassigned5plus = []

  // 按级次从 1 到末级排序，保证挂载时父节点已在树中
  const byLevel = (a, b) => (a.prov_mgmt_level ?? 99) - (b.prov_mgmt_level ?? 99)
  const sortedNodes = [...origNodes].sort(byLevel)

  for (const orig of sortedNodes) {
    if (orig.id === rootOrig.id || String(orig.id) === String(rootOrig.id)) continue
    const level = orig.prov_mgmt_level
    const clone = getCloneById(orig.id)
    if (!clone) continue
    const parentId = orig.mgmt_parent_id
    const parentOrig = parentId ? getOrigById(parentId) : null
    const parentClone = parentOrig ? getCloneById(parentOrig.id) : null
    const parentLevelOk = parentOrig && parentOrig.prov_mgmt_level === (level != null ? level - 1 : null)
    const parentOk = level != null && level >= 2 && parentClone && parentLevelOk

    if (parentOk) {
      parentClone.children = parentClone.children || []
      parentClone.children.push(clone)
    } else if (level != null && level >= 3) {
      if (level === 3) unassigned3.push(clone)
      else if (level === 4) unassigned4.push(clone)
      else unassigned5plus.push(clone)
    } else {
      root.children = root.children || []
      root.children.push(clone)
    }
  }

  // 仅当该层级存在未指定上级时，才追加对应虚拟节点，并在名称中标明数量
  function makeVirtual(label, bucket, level) {
    if (!bucket.length) return
    const count = bucket.length
    const id = `virtual-unassigned-${label}`
    const displayName = `未指定上级（${label}）-${count}家`
    root.children = root.children || []
    root.children.push({
      id,
      hier_uuid: id,
      label: displayName,
      entity_fullname: displayName,
      entity_id: id,
      prov_mgmt_level: level,
      rel_to_invest_parent: null,
      invest_status: 1,
      mgmt_status: 1,
      group1_fullname: root.group1_fullname,
      invest_parent_name: null,
      invest_parent_id: null,
      mgmt_parent_name: null,
      mgmt_parent_id: null,
      invest_sort_order: 0,
      mgmt_sort_order: 0,
      main_business: null,
      data_source: '虚拟分组',
      is_manually_verified: '否',
      bz: null,
      equity_ratio_to_parent: null,
      children: bucket,
    })
  }

  makeVirtual('3级', unassigned3, 3)
  makeVirtual('4级', unassigned4, 4)
  makeVirtual('5级及以下', unassigned5plus, 5)

  return [root]
}

function computeDefaultExpandedKeys() {
  const keys = []
  const walk = (nodes, depth) => {
    if (!nodes) return
    nodes.forEach(n => {
      if (depth <= 1) {
        keys.push(n.id)
      }
      if (n.children && n.children.length) {
        walk(n.children, depth + 1)
      }
    })
  }
  walk(treeData.value, 1)
  defaultExpandedKeys.value = keys
}

function toggleExpandAll() {
  allExpanded.value = !allExpanded.value
  treeKey.value += 1
}

function onNodeClick(data) {
  const now = Date.now()
  if (lastClickInfo.value.id === data.id && now - lastClickInfo.value.time < 300) {
    // 视为双击：切换当前节点的展开/收起状态，方便快速浏览
    const tree = treeRef.value
    if (tree) {
      const node = tree.getNode(data)
      if (node) {
        node.expanded = !node.expanded
      }
    }
  }
  lastClickInfo.value = { id: data.id, time: now }

  detail.value = data
  Object.assign(editForm, {
    hier_uuid: data.hier_uuid,
    mgmt_parent_id: data.mgmt_parent_id || '',
    mgmt_parent_name: data.mgmt_parent_name || '',
    mgmt_sort_order: data.mgmt_sort_order ?? null,
    prov_mgmt_level: data.prov_mgmt_level ?? null,
    prov_equity_level: data.prov_equity_level ?? null,
    invest_parent_id: data.invest_parent_id || '',
    invest_parent_name: data.invest_parent_name || '',
    invest_sort_order: data.invest_sort_order ?? null,
    data_source: data.data_source || '',
    main_business: data.main_business || '',
    is_manually_verified: data.is_manually_verified || '否',
    bz: data.bz || ''
  })
  detailVisible.value = true
}

async function searchParent(queryString, cb) {
  if (!queryString || queryString.length < 1) return cb([])
  try {
    const data = await apiSearchParent(year.value, queryString)
    cb(data || [])
  } catch {
    cb([])
  }
}

function onSelectMgmtParent(item) {
  editForm.mgmt_parent_id = item.entity_id
  editForm.mgmt_parent_name = item.entity_fullname
}

function onSelectInvestParent(item) {
  editForm.invest_parent_id = item.entity_id
  editForm.invest_parent_name = item.entity_fullname
}

async function saveFromTree() {
  if (!editForm.hier_uuid) {
    detailVisible.value = false
    return
  }
  const payload = {}
  if (viewType.value === 'mgmt') {
    payload.mgmt_parent_id = editForm.mgmt_parent_id || null
    payload.mgmt_parent_name = editForm.mgmt_parent_name || null
    payload.mgmt_sort_order = editForm.mgmt_sort_order
    payload.prov_mgmt_level = editForm.prov_mgmt_level
  }
  if (viewType.value === 'invest') {
    payload.prov_equity_level = editForm.prov_equity_level
    payload.invest_parent_id = editForm.invest_parent_id || null
    payload.invest_parent_name = editForm.invest_parent_name || null
    payload.invest_sort_order = editForm.invest_sort_order
  }
  saving.value = true
  try {
    await updateHierarchy(editForm.hier_uuid, payload)
    ElMessage.success('保存成功')
    detailVisible.value = false
    load()
  } finally {
    saving.value = false
  }
}

async function loadYears() {
  try {
    years.value = await getGroup1Years()
    if (!years.value?.length) years.value = [new Date().getFullYear()]
  } catch {
    years.value = [new Date().getFullYear()]
  }
}

async function loadGroup1() {
  try {
    group1List.value = await getGroup1List(year.value)
    if (group1List.value?.length && !group1Id.value) group1Id.value = group1List.value[0].group1_id
  } catch {
    group1List.value = []
  }
}

onMounted(async () => {
  await loadYears()
  await loadGroup1()
  load()
})
</script>

<style scoped>
.toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 16px;
}
.tree-container {
  border: 1px solid #ebeef5;
  border-radius: 4px;
  padding: 12px;
  overflow: auto;
}

/* 自定义树形连线（Element Plus 2.x 无 show-line 实现，用 CSS 绘制） */
.tree-container :deep(.el-tree-node__content) {
  position: relative;
}
/* 选中行 / hover 行背景置为透明，避免遮挡连线 */
.tree-container :deep(.el-tree-node__content:hover),
.tree-container :deep(.el-tree-node.is-current > .el-tree-node__content) {
  background-color: transparent !important;
}
/* 节点左侧横线：从竖线连到节点文字 */
.tree-container :deep(.el-tree-node__content::before) {
  content: '';
  position: absolute;
  left: -12px;
  top: 50%;
  width: 12px;
  height: 0;
  border-top: 1px solid #b1b3b8;
}
/* 根节点不显示横线 */
.tree-container :deep(.el-tree > .el-tree-node > .el-tree-node__content::before) {
  display: none;
}
/* 子节点容器：左侧竖线（按层级递增位置，indent=24） */
.tree-container :deep(.el-tree-node.is-expanded > .el-tree-node__children) {
  position: relative;
}
.tree-container :deep(.el-tree-node.is-expanded > .el-tree-node__children::before) {
  content: '';
  position: absolute;
  top: 0;
  bottom: 0;
  width: 0;
  border-left: 1px solid #b1b3b8;
}
/* 第1层子节点竖线 */
.tree-container :deep(.el-tree > .el-tree-node > .el-tree-node__children::before) {
  left: 12px;
}
/* 第2层及以下：每多一层 +24px */
.tree-container :deep(.el-tree .el-tree-node .el-tree-node > .el-tree-node__children::before) {
  left: 36px;
}
.tree-container :deep(.el-tree .el-tree-node .el-tree-node .el-tree-node > .el-tree-node__children::before) {
  left: 60px;
}
.tree-container :deep(.el-tree .el-tree-node .el-tree-node .el-tree-node .el-tree-node > .el-tree-node__children::before) {
  left: 84px;
}
.tree-container :deep(.el-tree .el-tree-node .el-tree-node .el-tree-node .el-tree-node .el-tree-node > .el-tree-node__children::before) {
  left: 108px;
}
.tree-container :deep(.el-tree .el-tree-node .el-tree-node .el-tree-node .el-tree-node .el-tree-node .el-tree-node > .el-tree-node__children::before) {
  left: 132px;
}
.tree-container :deep(.el-tree .el-tree-node .el-tree-node .el-tree-node .el-tree-node .el-tree-node .el-tree-node .el-tree-node > .el-tree-node__children::before) {
  left: 156px;
}

.node-label {
  font-weight: 500;
  font-size: 13px;
}
.node-label.rel-quanzi {
  color: #67c23a;
}
.node-label.rel-konggu {
  color: #e6a23c;
}
.node-label.rel-cangu {
  color: #909399;
}
.node-label.status-inactive {
  color: #f56c6c;
  text-decoration: line-through;
}
.legend {
  display: flex;
  gap: 16px;
  align-items: center;
  font-size: 12px;
  color: #606266;
  margin-bottom: 8px;
}
.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  display: inline-block;
}
.dot-quanzi {
  background-color: #67c23a;
}
.dot-konggu {
  background-color: #e6a23c;
}
.dot-cangu {
  background-color: #909399;
}
.dot-inactive {
  background-color: #f56c6c;
}
.tree-page :deep(.el-descriptions__label),
.tree-page :deep(.el-descriptions__content) {
  font-size: 13px;
}
.tree-page :deep(.el-form-item__label),
.tree-page :deep(.el-input__inner),
.tree-page :deep(.el-textarea__inner),
.tree-page :deep(.el-select__selected-item) {
  font-size: 13px;
}
/* 提示信息比正文小一号 */
.tree-page :deep(.el-alert__description),
.tree-page :deep(.el-alert__title) {
  font-size: 12px;
}
</style>
