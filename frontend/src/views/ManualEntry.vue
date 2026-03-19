<template>
  <div class="manual-page">
    <el-card>
      <template #header>
        <span>手工填报</span>
      </template>
      <p class="desc">手工填报数据将直接写入企业层级，无需再执行跑批。</p>
      <el-tabs v-model="activeTab">
        <el-tab-pane label="在线填报" name="online">
          <div class="online-section">
            <el-form :model="onlineForm" label-width="140px" style="max-width: 600px">
              <el-form-item label="统计年度">
                <el-input-number v-model="statYear" :min="2000" :max="2100" style="width: 150px" />
              </el-form-item>
              <el-form-item label="所属一级集团">
                <el-select v-model="onlineForm.group1_id" placeholder="请选择一级集团" filterable style="width: 100%">
                  <el-option v-for="g in group1List" :key="g.group1_id" :label="g.group1_fullname" :value="g.group1_id" />
                </el-select>
              </el-form-item>
              <el-alert
                v-if="group1List.length === 0"
                type="warning"
                :closable="false"
                show-icon
                style="margin: -8px 0 8px 0; max-width: 600px"
                description="当前年度无可选的一级集团，请在「一级集团名单」页面进行新增。"
              />
              <el-form-item label="企业名称 *">
                <el-input v-model="onlineForm.entity_fullname" />
              </el-form-item>
              <div class="field-tip">
                建议按照层级由上到下录入：先录入一级集团及其直属下级，再录入更低级企业，便于在选择上级单位时直接从系统中选取。
              </div>
              <el-form-item label="统一社会信用代码 *">
                <el-input v-model="onlineForm.entity_id" />
              </el-form-item>
              <el-form-item label="核定主业 *">
                <el-input v-model="onlineForm.main_business" type="textarea" :rows="2" />
              </el-form-item>
              <el-divider class="group-divider" content-position="left">省属管理关系</el-divider>
              <el-form-item label="省属管理级次">
                <el-input-number v-model="onlineForm.prov_mgmt_level" :min="1" :max="20" style="width: 100%" />
              </el-form-item>
              <el-form-item label="上级管理单位">
                <el-autocomplete
                  v-model="onlineForm.mgmt_parent_name"
                  :fetch-suggestions="searchParent"
                  placeholder="输入关键字搜索"
                  value-key="entity_fullname"
                  @select="onSelectParent"
                  style="width: 100%"
                />
              </el-form-item>
              <el-form-item label="上级管理单位代码">
                <el-input v-model="onlineForm.mgmt_parent_id" disabled />
              </el-form-item>
              <el-form-item>
                <el-checkbox v-model="useGroup1AsMgmtParent" @change="applyGroup1AsMgmt">
                  上级管理单位即所属一级集团
                </el-checkbox>
              </el-form-item>
              <el-divider class="group-divider" content-position="left">省属产权关系</el-divider>
              <el-form-item label="省属产权级次">
                <el-input-number v-model="onlineForm.prov_equity_level" :min="1" :max="20" style="width: 100%" />
              </el-form-item>
              <div class="field-tip">
                若尚不能确定产权级次或上级产权单位，或产权级次与管理级次呈跷跷板状态，可暂时留空，先维护管理层级。
              </div>
              <el-form-item label="上级产权单位">
                <el-autocomplete
                  v-model="onlineForm.invest_parent_name"
                  :fetch-suggestions="searchParent"
                  placeholder="输入关键字搜索"
                  value-key="entity_fullname"
                  @select="onSelectInvestParent"
                  style="width: 100%"
                />
              </el-form-item>
              <div class="field-tip">
                上级产权单位如为国资委、财政局或集团外部企业，可只填写名称，代码可留空。
              </div>
              <el-form-item label="上级产权单位代码">
                <el-input v-model="onlineForm.invest_parent_id" disabled />
              </el-form-item>
              <el-form-item>
                <el-checkbox v-model="useGroup1AsInvestParent" @change="applyGroup1AsInvest">
                  上级产权单位即所属一级集团
                </el-checkbox>
              </el-form-item>
              <el-form-item label="是否已核验">
                <el-select v-model="onlineForm.is_manually_verified" style="width: 100%">
                  <el-option label="是" value="是" />
                  <el-option label="否" value="否" />
                </el-select>
              </el-form-item>
              <el-form-item label="备注">
                <el-input v-model="onlineForm.bz" type="textarea" :rows="2" />
              </el-form-item>
              <el-form-item>
                <el-button type="primary" :loading="onlineLoading" @click="submitOnline">保存并写入层级</el-button>
              </el-form-item>
            </el-form>
            <p class="field-tip">
              保存成功后，可在「主业与层级维护」页面，按数据来源=「手工填报」进行筛选查看，并可以进行进一步的编辑。
            </p>
          </div>
        </el-tab-pane>
        <el-tab-pane label="模板导入" name="import">
          <div class="manual-section">
            <el-button type="primary" @click="downloadTemplate">下载手工填报模板</el-button>
            <el-divider />
            <el-form label-width="120px" style="max-width: 500px">
              <el-form-item label="统计年度">
                <el-input-number v-model="statYear" :min="2000" :max="2100" style="width: 150px" />
              </el-form-item>
              <el-form-item label="选择 Excel 文件">
                <el-upload
                  ref="uploadRef"
                  :auto-upload="false"
                  :limit="1"
                  accept=".xlsx,.xls"
                  :on-change="onFileChange"
                  :on-exceed="onExceed"
                  :file-list="fileList"
                >
                  <el-button type="primary">选择文件</el-button>
                </el-upload>
              </el-form-item>
              <el-form-item>
                <el-button :loading="previewLoading" @click="previewImport" :disabled="!selectedFile">预检查</el-button>
                <el-button type="primary" :loading="loading" @click="submit" :disabled="!selectedFile" style="margin-left: 8px">
                  开始导入
                </el-button>
              </el-form-item>
            </el-form>
            <div v-if="previewResult" class="result">
              <h4>预检查结果</h4>
              <p>通过校验的记录：{{ previewResult.added }} 条。</p>
              <el-alert v-if="previewResult.errors?.length" type="warning" :closable="false">
                <ul style="margin: 8px 0 0; padding-left: 20px">
                  <li v-for="(e, i) in previewResult.errors" :key="i">{{ e }}</li>
                </ul>
              </el-alert>
            </div>
            <div v-if="result" class="result">
              <h4>导入结果</h4>
              <p>新增 {{ result.added }} 条，已直接写入企业层级。</p>
              <el-alert v-if="result.errors?.length" type="warning" :closable="false">
                <ul style="margin: 8px 0 0; padding-left: 20px">
                  <li v-for="(e, i) in result.errors" :key="i">{{ e }}</li>
                </ul>
              </el-alert>
            </div>
            <el-divider />
            <h4>导入历史</h4>
            <p class="history-tip">展示最近 50 条「手工填报」模板导入记录，便于追溯导入时间、结果及错误备注。</p>
            <el-table :data="importLogs" border v-loading="logLoading" style="max-width: 700px; margin-top: 8px">
              <el-table-column prop="run_time" label="执行时间" width="200">
                <template #default="{ row }">{{ formatTime(row.run_time) }}</template>
              </el-table-column>
              <el-table-column prop="stat_year" label="年度" width="80" />
              <el-table-column prop="added" label="新增" width="80" />
              <el-table-column prop="error_msg" label="错误/备注" min-width="220" show-overflow-tooltip />
              <el-table-column prop="operator" label="操作人" width="100" />
            </el-table>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { importManual, getImportLog, previewManualImport } from '../api/importApi'
import { getTemplateManualUrl } from '../api/exportApi'
import { getGroup1List } from '../api/group1'
import { searchParent as apiSearchParent, createManualHierarchy } from '../api/hierarchy'

const activeTab = ref('online')
const statYear = ref(new Date().getFullYear())
const fileList = ref([])
const selectedFile = ref(null)
const loading = ref(false)
const result = ref(null)
const previewResult = ref(null)
const previewLoading = ref(false)
const uploadRef = ref()
const importLogs = ref([])
const logLoading = ref(false)

const group1List = ref([])
const onlineForm = reactive({
  group1_id: '',
  entity_fullname: '',
  entity_id: '',
  invest_parent_id: '',
  invest_parent_name: '',
  prov_equity_level: null,
  prov_mgmt_level: null,
  mgmt_parent_id: '',
  mgmt_parent_name: '',
  main_business: '',
  is_manually_verified: '否',
  bz: ''
})
const onlineLoading = ref(false)
const useGroup1AsInvestParent = ref(false)
const useGroup1AsMgmtParent = ref(false)

async function downloadTemplate() {
  const token = localStorage.getItem('token')
  const url = getTemplateManualUrl()
  const res = await fetch(url, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
  const blob = await res.blob()
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = 'manual_template.xlsx'
  a.click()
  URL.revokeObjectURL(a.href)
  ElMessage.success('模板已下载')
}

function onFileChange(file) {
  selectedFile.value = file.raw
  fileList.value = [file]
}

function onExceed() {
  ElMessage.warning('仅支持单文件上传')
}

async function submit() {
  if (!selectedFile.value) {
    ElMessage.warning('请选择文件')
    return
  }
  loading.value = true
  result.value = null
  try {
    result.value = await importManual(selectedFile.value, statYear.value)
    ElMessage.success('导入完成，数据已写入企业层级')
    selectedFile.value = null
    fileList.value = []
    uploadRef.value?.clearFiles?.()
    loadImportLog()
  } catch {
    result.value = null
  } finally {
    loading.value = false
  }
}

async function previewImport() {
  if (!selectedFile.value) {
    ElMessage.warning('请选择文件')
    return
  }
  previewLoading.value = true
  previewResult.value = null
  try {
    previewResult.value = await previewManualImport(selectedFile.value, statYear.value)
    if (!previewResult.value.errors?.length) {
      ElMessage.success(`预检查完成，可导入 ${previewResult.value.added} 条记录`)
    } else {
      ElMessage.warning('预检查完成，存在问题记录，请根据列表修改后再导入')
    }
  } finally {
    previewLoading.value = false
  }
}

async function loadImportLog() {
  logLoading.value = true
  try {
    const data = await getImportLog({ limit: 50, source_type: '手工填报' })
    importLogs.value = Array.isArray(data) ? data : []
  } catch {
    importLogs.value = []
  } finally {
    logLoading.value = false
  }
}

async function loadGroup1() {
  try {
    group1List.value = await getGroup1List(statYear.value)
  } catch {
    group1List.value = []
  }
}

async function searchParent(queryString, cb) {
  if (!queryString || queryString.length < 1) return cb([])
  try {
    const data = await apiSearchParent(statYear.value, queryString)
    cb(data || [])
  } catch {
    cb([])
  }
}

function onSelectParent(item) {
  onlineForm.mgmt_parent_id = item.entity_id
  onlineForm.mgmt_parent_name = item.entity_fullname
}

function onSelectInvestParent(item) {
  onlineForm.invest_parent_id = item.entity_id
  onlineForm.invest_parent_name = item.entity_fullname
}

function applyGroup1AsInvest() {
  if (!useGroup1AsInvestParent.value) {
    // 取消勾选时不强制清空，保留当前值
    return
  }
  const g = group1List.value.find(g => g.group1_id === onlineForm.group1_id)
  if (!g) {
    ElMessage.warning('请先选择所属一级集团')
    useGroup1AsInvestParent.value = false
    return
  }
  onlineForm.invest_parent_id = g.group1_id
  onlineForm.invest_parent_name = g.group1_fullname
}

function applyGroup1AsMgmt() {
  if (!useGroup1AsMgmtParent.value) {
    return
  }
  const g = group1List.value.find(g => g.group1_id === onlineForm.group1_id)
  if (!g) {
    ElMessage.warning('请先选择所属一级集团')
    useGroup1AsMgmtParent.value = false
    return
  }
  onlineForm.mgmt_parent_id = g.group1_id
  onlineForm.mgmt_parent_name = g.group1_fullname
}

async function submitOnline() {
  if (!onlineForm.group1_id || !onlineForm.entity_fullname || !onlineForm.entity_id) {
    ElMessage.warning('请至少填写一级集团、企业名称和统一社会信用代码')
    return
  }
  onlineLoading.value = true
  try {
    await createManualHierarchy({
      stat_year: statYear.value,
      entity_id: onlineForm.entity_id,
      entity_fullname: onlineForm.entity_fullname,
      group1_id: onlineForm.group1_id,
      invest_parent_id: onlineForm.invest_parent_id || null,
      invest_parent_name: onlineForm.invest_parent_name || null,
      prov_equity_level: onlineForm.prov_equity_level,
      prov_mgmt_level: onlineForm.prov_mgmt_level,
      mgmt_parent_id: onlineForm.mgmt_parent_id || null,
      mgmt_parent_name: onlineForm.mgmt_parent_name || null,
      main_business: onlineForm.main_business || null,
      is_manually_verified: onlineForm.is_manually_verified,
      bz: onlineForm.bz || null
    })
    ElMessage.success('保存成功，已写入企业层级')
  } finally {
    onlineLoading.value = false
  }
}

onMounted(() => {
  loadGroup1()
  loadImportLog()
})

watch(statYear, () => {
  loadGroup1()
})

watch(
  () => onlineForm.group1_id,
  () => {
    if (useGroup1AsInvestParent.value) {
      applyGroup1AsInvest()
    }
    if (useGroup1AsMgmtParent.value) {
      applyGroup1AsMgmt()
    }
  }
)

function formatTime(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return d.toLocaleString('zh-CN')
}
</script>

<style scoped>
.desc { color: #606266; margin: 0 0 16px; }
.result h4 { margin: 0 0 12px; }
.result p { margin: 0 0 12px; color: #606266; }
.group-divider {
  margin: 8px 0;
  font-size: 13px;
  color: #909399;
}
.field-tip {
  margin: -6px 0 6px 0;
  font-size: 12px;
  color: #909399;
}
.history-tip {
  margin: 0 0 8px 0;
  font-size: 12px;
  color: #909399;
}
.manual-page :deep(.el-alert__title),
.manual-page :deep(.el-alert__description) {
  font-size: 12px;
}
</style>
