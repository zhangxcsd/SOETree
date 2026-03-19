<template>
  <div class="hierarchy-page">
    <el-card>
      <template #header>
        <span>主业与层级维护</span>
      </template>
      <div class="toolbar">
        <el-select v-model="year" placeholder="年度" style="width: 100px" @change="onYearChange">
          <el-option v-for="y in years" :key="y" :label="`${y}年`" :value="y" />
        </el-select>
        <el-select v-model="filters.group1_id" placeholder="一级集团" clearable style="width: 200px" @change="load">
          <el-option v-for="g in group1List" :key="g.group1_id" :label="g.group1_fullname" :value="g.group1_id" />
        </el-select>
        <el-input v-model="filters.keyword" placeholder="企业名称" clearable style="width: 150px" @clear="load" @keyup.enter="load" />
        <el-select v-model="filters.data_source" placeholder="数据来源" clearable style="width: 140px" @change="load">
          <el-option label="产权登记数据" value="产权登记数据" />
          <el-option label="有限合伙数据" value="有限合伙数据" />
          <el-option label="手工填报" value="手工填报" />
          <el-option label="有限合伙虚拟节点" value="有限合伙虚拟节点" />
        </el-select>
        <el-select v-model="filters.level_filled" placeholder="级次填报" clearable style="width: 130px" @change="load">
          <el-option label="已填全部级次" value="all" />
          <el-option label="未填管理级次" value="missing_mgmt" />
          <el-option label="未填产权级次" value="missing_equity" />
        </el-select>
        <el-select v-model="filters.has_main_business" placeholder="主业填报" clearable style="width: 120px" @change="load">
          <el-option label="已填主业" value="yes" />
          <el-option label="未填主业" value="no" />
        </el-select>
        <el-select v-model="filters.is_manually_verified" placeholder="核验状态" clearable style="width: 100px" @change="load">
          <el-option label="已核验" value="是" />
          <el-option label="未核验" value="否" />
        </el-select>
        <el-button type="primary" @click="load">查询</el-button>
        <el-button
          v-if="userStore.role === 'admin'"
          @click="onImportMgmtFromInvest"
          :disabled="!year || !filters.group1_id"
        >
          按产权上级补管理上级
        </el-button>
        <el-button
          v-if="userStore.role === 'admin'"
          @click="onImportMainBusiness"
          :disabled="!year || !filters.group1_id"
        >
          引入上年度主责主业
        </el-button>
        <el-button v-if="userStore.role === 'admin'" @click="batchVerify" :disabled="!selectedRows.length">已核验</el-button>
        <el-button v-if="userStore.role === 'admin'" @click="batchUnverify" :disabled="!selectedRows.length">取消核验</el-button>
        <el-button v-if="userStore.role === 'admin'" type="danger" @click="batchDeleteRows" :disabled="!canDelete">删除</el-button>
        <el-button @click="exportData">导出 Excel</el-button>
        <el-button @click="exportDataJson">导出 JSON</el-button>
        <el-button @click="exportDataManualFormat">导出为填报格式</el-button>
      </div>
      <div class="stats">
        共 {{ stats.total }} 家，已填上级管理 {{ stats.has_mgmt_parent }} 家，已核验 {{ stats.verified }} 家
      </div>
      <div class="table-container">
        <el-table
          ref="tableRef"
          :data="pagedList"
          border
          stripe
          v-loading="loading"
          highlight-current-row
          @selection-change="onSelect"
          :default-sort="{ prop: 'prov_mgmt_level', order: 'ascending' }"
          @sort-change="onSortChange"
          @row-dblclick="onRowDblClick"
        >
          <el-table-column type="selection" width="50" />
          <el-table-column prop="entity_fullname" label="企业名称" min-width="180" />
          <el-table-column prop="entity_id" label="社会信用代码" width="200" />
          <el-table-column prop="data_source" label="数据来源" width="130" show-overflow-tooltip />
          <el-table-column prop="prov_equity_level" label="省属产权级次" width="110" align="center" sortable="custom" />
          <el-table-column label="企业产权级次" width="110" align="center">
            <template #default="{ row }">{{ row.equity_level_national ?? '—' }}</template>
          </el-table-column>
          <el-table-column prop="prov_mgmt_level" label="省属管理级次" width="110" align="center" sortable="custom" />
          <el-table-column label="企业管理级次" width="110" align="center">
            <template #default="{ row }">{{ row.mgmt_level_national ?? '—' }}</template>
          </el-table-column>
          <el-table-column prop="mgmt_parent_name" label="上级管理单位" min-width="150" />
          <el-table-column prop="main_business" label="核定主业" min-width="120" show-overflow-tooltip />
          <el-table-column prop="is_manually_verified" label="已核验" width="80" />
          <el-table-column v-if="userStore.role === 'admin'" label="操作" width="100" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
            </template>
          </el-table-column>
        </el-table>
        <div class="pager">
          <div class="pager-summary">
            共 {{ list.length }} 条
            <span v-if="stats.virtual_node_count">，其中有 {{ stats.virtual_node_count }} 条记录是系统自动生成的有限合伙虚拟节点</span>
          </div>
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[20, 50, 100, 200]"
            layout="sizes, prev, pager, next, jumper"
            :total="list.length"
            background
          />
        </div>
      </div>
    </el-card>

    <el-dialog v-model="editVisible" title="主业与层级维护" width="600px">
      <el-form :model="form" ref="formRef" label-width="130px">
        <el-divider content-position="left">管理层级</el-divider>
        <el-form-item label="省属管理级次">
          <el-input-number v-model="form.prov_mgmt_level" :min="1" :max="20" style="width: 100%" />
        </el-form-item>
        <el-form-item label="上级管理单位">
          <el-autocomplete
            v-model="form.mgmt_parent_name"
            :fetch-suggestions="searchParent"
            placeholder="输入关键字搜索"
            value-key="entity_fullname"
            @select="onSelectParent"
            @input="onMgmtNameInput"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="上级管理单位代码">
          <el-input v-model="form.mgmt_parent_id" disabled />
        </el-form-item>
        <el-form-item label="管理排序号">
          <el-input-number v-model="form.mgmt_sort_order" :min="0" style="width: 100%" />
        </el-form-item>
        <el-divider content-position="left">产权层级</el-divider>
        <el-form-item label="省属产权级次">
          <el-input-number v-model="form.prov_equity_level" :min="1" :max="20" style="width: 100%" :disabled="!equityEditable" />
        </el-form-item>
        <el-form-item label="上级产权单位">
          <el-autocomplete
            v-model="form.invest_parent_name"
            :fetch-suggestions="searchParent"
            placeholder="输入关键字搜索"
            value-key="entity_fullname"
            @select="onSelectInvestParent"
            @input="onInvestNameInput"
            style="width: 100%"
            :disabled="!equityEditable"
          />
        </el-form-item>
        <el-form-item label="上级产权单位代码">
          <el-input v-model="form.invest_parent_id" disabled />
        </el-form-item>
        <el-form-item label="产权排序号">
          <el-input-number v-model="form.invest_sort_order" :min="0" style="width: 100%" />
        </el-form-item>
        <el-alert
          v-if="!equityEditable"
          type="info"
          :closable="false"
          show-icon
          style="margin: -4px 0 8px 0"
          description="来源为产权登记数据的企业，其产权级次和上级产权单位通常由系统导入/跑批确定，建议在源系统中调整。"
        />
        <el-divider content-position="left">主业与核验</el-divider>
        <el-form-item label="核定主业">
          <el-input v-model="form.main_business" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="是否已核验">
          <el-select v-model="form.is_manually_verified" style="width: 100%">
            <el-option label="是" value="是" />
            <el-option label="否" value="否" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.bz" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" @click="submitEdit" :loading="submitting">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getHierarchyList, getHierarchyStats, updateHierarchy, searchParent as apiSearchParent, batchVerify as apiBatchVerify, batchUnverify as apiBatchUnverify, batchDelete as apiBatchDelete, importMainBusinessFromPrev, importMgmtFromInvestParent } from '../api/hierarchy'
import { getGroup1List, getGroup1Years } from '../api/group1'
import { getExportHierarchyUrl, getExportHierarchyJsonUrl, getExportHierarchyManualFormatUrl } from '../api/exportApi'
import { useUserStore } from '../store/user'

const userStore = useUserStore()
const year = ref(new Date().getFullYear())
const years = ref([])
const group1List = ref([])
const list = ref([])
const stats = ref({ total: 0, has_mgmt_parent: 0, verified: 0, virtual_node_count: 0 })
const loading = ref(false)
const filters = reactive({
  group1_id: '',
  keyword: '',
  data_source: '',
  has_main_business: '',
  level_filled: '',
  is_manually_verified: ''
})
const sortState = ref({ prop: 'prov_mgmt_level', order: 'ascending' })
const currentPage = ref(1)
const pageSize = ref(20)
const selectedRows = ref([])
const editVisible = ref(false)
const editRow = ref(null)
const tableRef = ref()
const lastEditedUuid = ref('')
const form = reactive({
  mgmt_parent_id: '',
  mgmt_parent_name: '',
  invest_sort_order: null,
  mgmt_sort_order: null,
  prov_mgmt_level: null,
  prov_equity_level: null,
  invest_parent_id: '',
  invest_parent_name: '',
  main_business: '',
  is_manually_verified: '否',
  bz: ''
})
const equityEditable = computed(
  () => editRow.value && (editRow.value.data_source === '手工填报' || editRow.value.data_source === '有限合伙数据')
)
const canDelete = computed(() => {
  // 仅当选中记录中至少有一条是"手工填报"时，才启用删除按钮
  return selectedRows.value.length > 0 && selectedRows.value.some(r => r.data_source === '手工填报')
})
const formRef = ref()
const submitting = ref(false)

async function load(resetPage = true) {
  loading.value = true
  try {
    const data = await getHierarchyList({ year: year.value, ...filters })
    list.value = applySort(data || [])
    if (resetPage) currentPage.value = 1
    const s = await getHierarchyStats({ year: year.value, group1_id: filters.group1_id })
    stats.value = s
    if (!resetPage && lastEditedUuid.value) {
      await highlightEditedRow()
    }
  } finally {
    loading.value = false
  }
}

async function loadGroup1() {
  try {
    group1List.value = await getGroup1List(year.value)
  } catch {
    group1List.value = []
  }
}

async function onYearChange() {
  load()
  loadGroup1()
}

async function loadYears() {
  try {
    years.value = await getGroup1Years()
    if (!years.value?.length) years.value = [new Date().getFullYear()]
  } catch {
    years.value = [new Date().getFullYear()]
  }
}

function onSelect(rows) {
  selectedRows.value = rows
}

function onSortChange({ prop, order }) {
  sortState.value = { prop, order }
  list.value = applySort(list.value)
}

function applySort(data) {
  const arr = Array.isArray(data) ? [...data] : []
  const { prop, order } = sortState.value
  if (!prop || !order) return arr
  const factor = order === 'ascending' ? 1 : -1
  return arr.sort((a, b) => {
    const va = a[prop] ?? Number.MAX_SAFE_INTEGER
    const vb = b[prop] ?? Number.MAX_SAFE_INTEGER
    if (va === vb) return 0
    return va > vb ? factor : -factor
  })
}

const pagedList = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  const end = start + pageSize.value
  return list.value.slice(start, end)
})

function onRowDblClick(row) {
  // 仅管理员支持通过双击进入编辑，避免只读角色误触
  if (userStore.role !== 'admin') return
  openEdit(row)
}

function openEdit(row) {
  editRow.value = row
  Object.assign(form, {
    mgmt_parent_id: row.mgmt_parent_id || '',
    mgmt_parent_name: row.mgmt_parent_name || '',
    invest_sort_order: row.invest_sort_order,
    mgmt_sort_order: row.mgmt_sort_order,
    prov_mgmt_level: row.prov_mgmt_level,
    prov_equity_level: row.prov_equity_level,
    invest_parent_id: row.invest_parent_id || '',
    invest_parent_name: row.invest_parent_name || '',
    main_business: row.main_business || '',
    is_manually_verified: row.is_manually_verified || '否',
    bz: row.bz || ''
  })
  editVisible.value = true
}

function onSelectParent(item) {
  form.mgmt_parent_id = item.entity_id
  form.mgmt_parent_name = item.entity_fullname
}

function onSelectInvestParent(item) {
  form.invest_parent_id = item.entity_id
  form.invest_parent_name = item.entity_fullname
}

function onMgmtNameInput() {
  // 只要用户直接编辑了名称，就立即清空代码，避免出现“无名称但有代码”的不一致状态
  form.mgmt_parent_id = ''
}

function onInvestNameInput() {
  form.invest_parent_id = ''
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

async function submitEdit() {
  // 校验：若填写了上级管理单位名称但没有匹配出的社会信用代码，则不允许保存
  if (form.mgmt_parent_name && !form.mgmt_parent_id) {
    ElMessage.warning('请通过下拉选择上级管理单位，以保证名称与社会信用代码一致；如不确定上级，请清空名称后再保存。')
    return
  }
  submitting.value = true
  try {
    // 保证“名称”和“代码”字段同步：若名称被清空，相应代码也一并清空
    const payload = {
      mgmt_parent_id: form.mgmt_parent_id,
      mgmt_parent_name: form.mgmt_parent_name,
      invest_sort_order: form.invest_sort_order,
      mgmt_sort_order: form.mgmt_sort_order,
      prov_mgmt_level: form.prov_mgmt_level,
      // 产权相关字段仅在允许编辑的数据来源下生效，后端会再做一次校验
      prov_equity_level: form.prov_equity_level,
      invest_parent_id: form.invest_parent_id,
      invest_parent_name: form.invest_parent_name,
      main_business: form.main_business,
      is_manually_verified: form.is_manually_verified,
      bz: form.bz
    }
    if (!payload.mgmt_parent_name) payload.mgmt_parent_id = ''
    if (!payload.invest_parent_name) payload.invest_parent_id = ''

    await updateHierarchy(editRow.value.hier_uuid, payload)
    ElMessage.success('保存成功')
    lastEditedUuid.value = editRow.value?.hier_uuid || ''
    editVisible.value = false
    await load(false)
  } finally {
    submitting.value = false
  }
}

async function highlightEditedRow() {
  const uuid = lastEditedUuid.value
  if (!uuid) return
  const index = list.value.findIndex(r => r.hier_uuid === uuid)
  if (index === -1) return
  const page = Math.floor(index / pageSize.value) + 1
  currentPage.value = page
  await nextTick()
  const row = list.value[index]
  const table = tableRef.value
  if (table && row) {
    table.setCurrentRow(row)
  }
}

async function exportData() {
  const url = getExportHierarchyUrl(year.value, filters.group1_id || undefined)
  const token = localStorage.getItem('token')
  try {
    const res = await fetch(url, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
    const blob = await res.blob()
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `hierarchy_${year.value}.xlsx`
    a.click()
    URL.revokeObjectURL(a.href)
    ElMessage.success('导出成功')
  } catch (e) {
    ElMessage.error('导出失败')
  }
}

async function exportDataJson() {
  const url = getExportHierarchyJsonUrl(year.value, filters.group1_id || undefined)
  const token = localStorage.getItem('token')
  try {
    const res = await fetch(url, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
    if (!res.ok) {
      throw new Error('导出失败')
    }
    const data = await res.json()
    const jsonStr = JSON.stringify(data, null, 2)
    const blob = new Blob([jsonStr], { type: 'application/json' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `hierarchy_${year.value}.json`
    a.click()
    URL.revokeObjectURL(a.href)
    ElMessage.success('导出成功')
  } catch (e) {
    ElMessage.error('导出失败')
  }
}

async function exportDataManualFormat() {
  const url = getExportHierarchyManualFormatUrl(year.value, filters.group1_id || undefined)
  const token = localStorage.getItem('token')
  try {
    const res = await fetch(url, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
    const blob = await res.blob()
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `hierarchy_manual_${year.value}.xlsx`
    a.click()
    URL.revokeObjectURL(a.href)
    ElMessage.success('导出成功')
  } catch (e) {
    ElMessage.error('导出失败')
  }
}

async function batchVerify() {
  const uuids = selectedRows.value.map(r => r.hier_uuid)
  await apiBatchVerify(uuids)
  ElMessage.success(`已核验 ${uuids.length} 条`)
  load(false)
}

async function batchUnverify() {
  const uuids = selectedRows.value.map(r => r.hier_uuid)
  await apiBatchUnverify(uuids)
  ElMessage.success(`已取消核验 ${uuids.length} 条`)
  load(false)
}

async function batchDeleteRows() {
  const manualRows = selectedRows.value.filter(r => r.data_source === '手工填报')
  const nonManualRows = selectedRows.value.filter(r => r.data_source !== '手工填报')

  if (manualRows.length === 0) {
    ElMessage.warning('所选记录中没有"手工填报"的数据，不允许删除')
    return
  }

  let confirmMsg = `确定要删除选中的 ${manualRows.length} 条手工填报记录吗？此操作不可恢复。`
  if (nonManualRows.length > 0) {
    confirmMsg += `\n\n注：另有 ${nonManualRows.length} 条非手工填报记录将被跳过（不允许删除）。`
  }

  try {
    await ElMessageBox.confirm(confirmMsg, '删除确认', {
      type: 'warning',
      confirmButtonText: '确定删除',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }

  loading.value = true
  try {
    const uuids = selectedRows.value.map(r => r.hier_uuid)
    const res = await apiBatchDelete(uuids)
    const deleted = res?.deleted ?? res?.data?.deleted ?? 0
    const skipped = res?.skipped ?? res?.data?.skipped ?? 0
    let msg = `已删除 ${deleted} 条记录`
    if (skipped > 0) {
      msg += `，${skipped} 条非手工填报记录已跳过`
    }
    ElMessage.success(msg)
    await load(false)
  } catch (e) {
    ElMessage.error('删除失败')
  } finally {
    loading.value = false
  }
}

async function onImportMainBusiness() {
  if (!year.value || !filters.group1_id) {
    ElMessage.warning('请先选择年度和一级集团')
    return
  }
  const currYear = year.value
  const prevYear = currYear - 1
  try {
    await ElMessageBox.confirm(
      `将把 ${prevYear} 年的核定主业批量复制到 ${currYear} 年，仅填充当前年度主业为空的企业。是否继续？`,
      '导入上一年度主责主业',
      {
        type: 'warning',
        confirmButtonText: '确定',
        cancelButtonText: '取消'
      }
    )
  } catch {
    return
  }

  loading.value = true
  try {
    const res = await importMainBusinessFromPrev(currYear, filters.group1_id)
    const updated = res?.updated ?? res?.data?.updated ?? 0
    ElMessage.success(`已从 ${prevYear} 年复制主责主业到本年度，共更新 ${updated} 家企业`)
    await load(false)
  } catch (e) {
    ElMessage.error('导入上一年度主责主业失败')
  } finally {
    loading.value = false
  }
}

async function onImportMgmtFromInvest() {
  if (!year.value || !filters.group1_id) {
    ElMessage.warning('请先选择年度和一级集团')
    return
  }
  const currYear = year.value
  try {
    await ElMessageBox.confirm(
      '将按当前年度的产权上级，为省属管理 3 级及以上且管理上级为空的企业，补充上级管理单位（仅当产权上级的管理级次 = 本企业管理级次 - 1 时才会引入，不覆盖已填写的管理上级，且不处理有限合伙虚拟节点）。是否继续？',
      '按产权上级补管理上级',
      {
        type: 'warning',
        confirmButtonText: '确定',
        cancelButtonText: '取消'
      }
    )
  } catch {
    return
  }

  loading.value = true
  try {
    const res = await importMgmtFromInvestParent(currYear, filters.group1_id)
    const updated = res?.updated ?? res?.data?.updated ?? 0
    ElMessage.success(`已按产权上级补充管理上级，共更新 ${updated} 家企业`)
    await load(false)
  } catch (e) {
    ElMessage.error('按产权上级补管理上级失败')
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await loadYears()
  load()
  loadGroup1()
})
</script>

<style scoped>
.hierarchy-page { padding-bottom: 12px; }
.toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
  padding: 8px 0;
  margin-bottom: 8px;
  background: #fff;
}
.stats { margin-bottom: 8px; color: #606266; font-size: 13px; }
.table-container {
  max-height: calc(100vh - 260px);
  overflow-y: auto;
  padding-bottom: 8px;
}
.pager {
  position: sticky;
  bottom: 0;
  z-index: 5;
  display: flex;
  justify-content: space-between;
  margin-top: 12px;
  padding: 8px 12px;
  background: #fff;
  border-top: 1px solid #ebeef5;
}
.pager-summary {
  align-self: center;
  font-size: 13px;
  color: #606266;
}
/* 隐藏表头排序小箭头，仅保留点击排序能力 */
:deep(.el-table th .caret-wrapper) {
  display: none;
}
</style>
