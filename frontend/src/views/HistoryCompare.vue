<template>
  <div class="history-page">
    <el-card>
      <template #header>
        <span>跨年度历史对比</span>
      </template>
      <el-tabs v-model="activeTab">
        <el-tab-pane label="企业数量" name="group">
          <div class="section">
            <el-select v-model="group1Id" placeholder="选择集团" style="width: 250px" filterable>
              <el-option v-for="g in group1List" :key="g.group1_id" :label="g.group1_fullname" :value="g.group1_id" />
            </el-select>
            <div class="year-range-group">
              <el-date-picker
                v-model="yearStart"
                type="year"
                placeholder="开始年度"
                value-format="YYYY"
              />
              <span class="range-separator-inline">➡️</span>
              <el-date-picker
                v-model="yearEnd"
                type="year"
                placeholder="结束年度"
                value-format="YYYY"
              />
            </div>
            <el-button type="primary" @click="searchGroup" :loading="groupLoading">查询数量</el-button>
            <el-button @click="goToChangeDetail" :loading="groupChangeLoading">查看变动明细</el-button>
          </div>
          <el-table :data="groupHistory" border v-loading="groupLoading" v-if="groupHistory.length">
            <el-table-column prop="stat_year" label="年度" width="80" />
            <el-table-column prop="total" label="企业总数" width="100" />
            <el-table-column prop="active" label="正常企业数" width="110" />
            <el-table-column prop="limited_count" label="其中，有限合伙家数" min-width="140" show-overflow-tooltip />
          </el-table>
          <el-empty v-else-if="!groupLoading" description="选择集团和年度区间查询" />
        </el-tab-pane>
        <el-tab-pane label="企业历年" name="entity">
          <div class="section">
            <el-select v-model="entityGroup1Id" placeholder="一级集团（可选）" clearable style="width: 240px" filterable>
              <el-option v-for="g in group1List" :key="g.group1_id" :label="g.group1_fullname" :value="g.group1_id" />
            </el-select>
            <el-autocomplete
              v-model="entityKeyword"
              :fetch-suggestions="fetchEntitySuggest"
              placeholder="输入企业名称或社会信用代码"
              value-key="entity_fullname"
              style="width: 320px"
              clearable
              @select="onSelectEntity"
              @clear="entityIdForQuery = ''"
            />
            <el-button type="primary" @click="searchEntity" :loading="entityLoading">查询</el-button>
          </div>
          <el-table :data="entityHistory" border v-loading="entityLoading" v-if="entityHistory.length">
            <el-table-column prop="stat_year" label="年度" width="80" />
            <el-table-column prop="entity_fullname" label="企业名称" min-width="180" />
            <el-table-column prop="group1_fullname" label="所属集团" min-width="150" />
            <el-table-column prop="prov_equity_level" label="省属产权级次" width="110" />
            <el-table-column prop="equity_level_national" label="企业产权级次" width="110" />
            <el-table-column prop="prov_mgmt_level" label="省属管理级次" width="110" />
            <el-table-column prop="mgmt_level_national" label="企业管理级次" width="110" />
            <el-table-column prop="invest_parent_name" label="上级投资单位" min-width="150" />
            <el-table-column prop="mgmt_parent_name" label="上级管理单位" min-width="150" />
          </el-table>
          <el-empty v-else-if="!entityLoading" description="输入企业名称/代码查询历年变化" />
        </el-tab-pane>
        <el-tab-pane label="年度明细比对" name="change">
          <div class="section">
            <el-select v-model="group1Id" placeholder="选择集团" style="width: 250px" filterable>
              <el-option v-for="g in group1List" :key="g.group1_id" :label="g.group1_fullname" :value="g.group1_id" />
            </el-select>
            <div class="year-range-change">
              <el-date-picker
                v-model="yearStart"
                type="year"
                placeholder="开始年度"
                value-format="YYYY"
              />
              <span class="range-separator-inline">VS</span>
              <el-date-picker
                v-model="yearEnd"
                type="year"
                placeholder="结束年度"
                value-format="YYYY"
              />
            </div>
            <el-button type="primary" @click="searchGroupChange" :loading="groupChangeLoading">查看变动明细</el-button>
          </div>
          <el-table :data="pagedGroupChanges" border v-loading="groupChangeLoading" v-if="groupChanges.length">
            <el-table-column prop="entity_id" label="统一社会信用代码" width="200" />
            <el-table-column prop="entity_name_from" label="企业名称（起始年度）" min-width="180" show-overflow-tooltip />
            <el-table-column prop="entity_name_to" label="企业名称（结束年度）" min-width="180" show-overflow-tooltip />
            <el-table-column
              prop="change_types"
              label="变动类型"
              min-width="120"
            >
              <template #default="{ row }">
                {{ Array.isArray(row.change_types) ? row.change_types.join('、') : row.change_types }}
              </template>
            </el-table-column>
            <el-table-column label="省属产权级次（起→止）" width="180">
              <template #default="{ row }">
                <span>{{ row.prov_equity_from ?? '—' }}</span>
                <span
                  :class="{ 'changed-text': row.prov_equity_from !== row.prov_equity_to }"
                >
                  &nbsp;→ {{ row.prov_equity_to ?? '—' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="省属管理级次（起→止）" width="180">
              <template #default="{ row }">
                <span>{{ row.prov_mgmt_from ?? '—' }}</span>
                <span
                  :class="{ 'changed-text': row.prov_mgmt_from !== row.prov_mgmt_to }"
                >
                  &nbsp;→ {{ row.prov_mgmt_to ?? '—' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="主营业务（起止对比）" min-width="260" show-overflow-tooltip>
              <template #default="{ row }">
                <span>{{ row.main_business_from || '—' }}</span>
                <span
                  v-if="row.main_business_to && row.main_business_to !== row.main_business_from"
                  class="changed-text"
                >
                  &nbsp;→ {{ row.main_business_to }}
                </span>
              </template>
            </el-table-column>
          </el-table>
          <div v-if="groupChanges.length" class="pager">
            <el-pagination
              v-model:current-page="groupChangePage"
              v-model:page-size="groupChangePageSize"
              :page-sizes="[20, 50, 100, 200]"
              layout="total, sizes, prev, pager, next, jumper"
              :total="groupChanges.length"
              background
            />
          </div>
          <el-empty
            v-else-if="!groupChangeLoading"
            description="选择集团和年度区间后，可查看企业新增/减少/改名及级次、主营业务变更"
          />
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, computed, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { getEntitySuggest, getEntityHistory, getGroupHistory, getGroupChange } from '../api/history'
import { getGroup1List, getGroup1Years } from '../api/group1'

const activeTab = ref('group')
const entityKeyword = ref('')
const entityIdForQuery = ref('')
const entityGroup1Id = ref('')
const entityHistory = ref([])
const entityLoading = ref(false)
const group1Id = ref('')
const group1List = ref([])
const yearRange = ref([String(new Date().getFullYear() - 3), String(new Date().getFullYear())])
const yearStart = computed({
  get() {
    return yearRange.value?.[0] || ''
  },
  set(val) {
    const [, end] = yearRange.value || ['', '']
    yearRange.value = [val || '', end]
  }
})
const yearEnd = computed({
  get() {
    return yearRange.value?.[1] || ''
  },
  set(val) {
    const [start] = yearRange.value || ['', '']
    yearRange.value = [start, val || '']
  }
})
const groupHistory = ref([])
const groupLoading = ref(false)
const groupChanges = ref([])
const groupChangeLoading = ref(false)
const groupChangePage = ref(1)
const groupChangePageSize = ref(20)

const pagedGroupChanges = computed(() => {
  const start = (groupChangePage.value - 1) * groupChangePageSize.value
  const end = start + groupChangePageSize.value
  return groupChanges.value.slice(start, end)
})

async function fetchEntitySuggest(queryString, cb) {
  if (!queryString || !queryString.trim()) {
    cb([])
    return
  }
  try {
    const data = await getEntitySuggest(queryString.trim(), entityGroup1Id.value || null)
    cb(Array.isArray(data) ? data : [])
  } catch {
    cb([])
  }
}

function onSelectEntity(item) {
  if (item && item.entity_id) entityIdForQuery.value = item.entity_id
}

async function searchEntity() {
  const kw = entityKeyword.value?.trim()
  if (!entityIdForQuery.value && !kw) {
    ElMessage.warning('请输入企业名称或代码，或从下拉中选择')
    return
  }
  entityLoading.value = true
  try {
    entityHistory.value = await getEntityHistory(
      kw || null,
      entityGroup1Id.value || null,
      entityIdForQuery.value || null
    ) || []
  } catch {
    entityHistory.value = []
  } finally {
    entityLoading.value = false
  }
}

async function searchGroup() {
  if (!group1Id.value || !yearRange.value?.length) {
    ElMessage.warning('请选择集团和年度区间')
    return
  }
  groupLoading.value = true
  try {
    groupHistory.value = await getGroupHistory(group1Id.value, yearRange.value[0], yearRange.value[1])
  } catch {
    groupHistory.value = []
  } finally {
    groupLoading.value = false
  }
}

async function searchGroupChange() {
  if (!group1Id.value || !yearRange.value?.length) {
    ElMessage.warning('请选择集团和年度区间')
    return
  }
  groupChangeLoading.value = true
  try {
    groupChanges.value = await getGroupChange(group1Id.value, yearRange.value[0], yearRange.value[1]) || []
    groupChangePage.value = 1
  } catch {
    groupChanges.value = []
  } finally {
    groupChangeLoading.value = false
  }
}

/** 从「企业数量」页点击「查看变动明细」：先切到年度明细比对 Tab，再带当前集团与年度请求数据 */
async function goToChangeDetail() {
  if (!group1Id.value || !yearRange.value?.length) {
    ElMessage.warning('请选择集团和年度区间')
    return
  }
  activeTab.value = 'change'
  await nextTick()
  await searchGroupChange()
}

async function loadGroup1() {
  try {
    group1List.value = await getGroup1List(new Date().getFullYear())
  } catch {
    group1List.value = []
  }
}

onMounted(() => loadGroup1())
</script>

<style scoped>
.section { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; margin-bottom: 16px; }
.year-range-group,
.year-range-change {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.year-range-group :deep(.el-date-editor),
.year-range-change :deep(.el-date-editor) {
  width: 120px;
}
.range-separator-inline {
  padding: 0 4px;
}
.changed-text {
  color: var(--el-color-danger);
  font-weight: 500;
}
.pager {
  margin-top: 12px;
  display: flex;
  justify-content: flex-end;
}
</style>
