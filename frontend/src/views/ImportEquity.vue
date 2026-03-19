<template>
  <div class="import-page">
    <el-card>
      <template #header>
        <span>导入产权数据</span>
      </template>
      <el-tabs v-model="activeTab">
        <el-tab-pane label="产权登记数据" name="equity">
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
              <el-button type="primary" :loading="loading" @click="submit" :disabled="!selectedFile">开始导入</el-button>
              <el-button type="danger" plain style="margin-left: 8px" @click="confirmClearEquity">清空本年度产权源数据</el-button>
            </el-form-item>
          </el-form>
          <el-divider v-if="result" />
          <div v-if="result" class="result">
            <h4>导入结果</h4>
            <p>新增企业：{{ result.added }}，更新企业：{{ result.updated }}，出资人记录：{{ result.shareholder_count }}</p>
            <el-alert v-if="result.errors && result.errors.length" type="warning" :closable="false" show-icon>
              <template #title>解析提示</template>
              <ul style="margin: 8px 0 0; padding-left: 20px; max-height: 200px; overflow-y: auto">
                <li v-for="(e, i) in result.errors" :key="i">{{ e }}</li>
              </ul>
            </el-alert>
          </div>
        </el-tab-pane>

        <el-tab-pane label="有限合伙数据" name="limited">
          <el-form label-width="120px" style="max-width: 500px">
            <el-form-item label="统计年度">
              <el-input-number v-model="limitedYear" :min="2000" :max="2100" style="width: 150px" />
            </el-form-item>
            <el-form-item label="选择 Excel 文件">
              <el-upload
                ref="limitedUploadRef"
                :auto-upload="false"
                :limit="1"
                accept=".xlsx,.xls"
                :on-change="onLimitedFileChange"
                :on-exceed="onExceed"
                :file-list="limitedFileList"
              >
                <el-button type="primary">选择文件</el-button>
              </el-upload>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="limitedLoading" @click="submitLimited" :disabled="!limitedFile">开始导入</el-button>
            </el-form-item>
          </el-form>
          <el-divider v-if="limitedResult" />
          <div v-if="limitedResult" class="result">
            <h4>导入结果</h4>
            <p>新增企业：{{ limitedResult.added }}，更新企业：{{ limitedResult.updated }}，出资人记录：{{ limitedResult.shareholder_count }}</p>
            <el-alert v-if="limitedResult.errors && limitedResult.errors.length" type="warning" :closable="false" show-icon>
              <template #title>解析提示</template>
              <ul style="margin: 8px 0 0; padding-left: 20px; max-height: 200px; overflow-y: auto">
                <li v-for="(e, i) in limitedResult.errors" :key="i">{{ e }}</li>
              </ul>
            </el-alert>
          </div>
        </el-tab-pane>

      </el-tabs>

      <el-divider />
      <h4>导入历史</h4>
      <div class="toolbar">
        <el-select
          v-model="logSourceType"
          placeholder="数据来源"
          clearable
          style="width: 180px"
          @change="loadImportLog"
        >
          <el-option label="全部" value="" />
          <el-option label="产权登记数据" value="产权登记数据" />
          <el-option label="有限合伙数据" value="有限合伙数据" />
        </el-select>
        <el-button @click="loadImportLog">刷新</el-button>
      </div>
      <el-table :data="importLogs" border v-loading="logLoading" style="margin-top: 12px">
        <el-table-column prop="run_time" label="执行时间" width="200">
          <template #default="{ row }">{{ formatTime(row.run_time) }}</template>
        </el-table-column>
        <el-table-column prop="source_type" label="数据来源" width="110" />
        <el-table-column prop="stat_year" label="年度" width="80" />
        <el-table-column prop="added" label="新增" width="80" />
        <el-table-column prop="updated" label="更新" width="80" />
        <el-table-column prop="shareholder_count" label="出资人/条数" width="110" />
        <el-table-column prop="error_msg" label="错误/备注" min-width="180" show-overflow-tooltip />
        <el-table-column prop="operator" label="操作人" width="100" />
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { importEquity, importLimitedPartnership, getImportLog, clearEquityByYear } from '../api/importApi'

const activeTab = ref('equity')
const statYear = ref(new Date().getFullYear())
const limitedYear = ref(new Date().getFullYear())
const fileList = ref([])
const selectedFile = ref(null)
const loading = ref(false)
const result = ref(null)
const uploadRef = ref()

const limitedFileList = ref([])
const limitedFile = ref(null)
const limitedUploadRef = ref()
const limitedLoading = ref(false)
const limitedResult = ref(null)

const importLogs = ref([])
const logLoading = ref(false)
const logSourceType = ref('')

function formatTime(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return d.toLocaleString('zh-CN')
}

async function loadImportLog() {
  logLoading.value = true
  try {
    const data = await getImportLog({ limit: 50, source_type: logSourceType.value || undefined })
    importLogs.value = Array.isArray(data) ? data : []
  } catch {
    importLogs.value = []
  } finally {
    logLoading.value = false
  }
}

function onLimitedFileChange(file) {
  limitedFile.value = file.raw
  limitedFileList.value = [file]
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
    const data = await importEquity(selectedFile.value, statYear.value)
    result.value = data
    ElMessage.success('导入完成')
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

async function submitLimited() {
  if (!limitedFile.value) return
  limitedLoading.value = true
  limitedResult.value = null
  try {
    const data = await importLimitedPartnership(limitedFile.value, limitedYear.value)
    limitedResult.value = data
    ElMessage.success('导入完成')
    limitedFile.value = null
    limitedFileList.value = []
    limitedUploadRef.value?.clearFiles?.()
    loadImportLog()
  } catch {
    limitedResult.value = null
  } finally {
    limitedLoading.value = false
  }
}

async function confirmClearEquity() {
  try {
    await ElMessageBox.confirm(
      `确定要清空 ${statYear.value} 年的产权源数据（企业+股东）吗？此操作不可恢复，请谨慎操作。`,
      '清空年度产权数据',
      {
        confirmButtonText: '确定清空',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )
  } catch {
    return
  }
  try {
    const res = await clearEquityByYear(statYear.value)
    ElMessage.success(`已清空 ${statYear.value} 年产权源数据：企业 ${res.entity_deleted} 条，股东 ${res.shareholder_deleted} 条（操作已记录在导入历史中）`)
    // 清空后导入历史会新增一条操作记录，便于审计；如需查看可点击下方“刷新”
  } catch {
    // 错误已在 request 拦截器中提示
  }
}

onMounted(() => loadImportLog())
</script>

<style scoped>
.result h4 { margin: 0 0 12px; }
.result p { margin: 0 0 12px; color: #606266; }
.toolbar { display: flex; align-items: center; gap: 8px; }
/* 提示信息比正文小一号（导入结果中的解析提示） */
.import-page :deep(.el-alert__title),
.import-page :deep(.el-alert__description) {
  font-size: 12px;
}
</style>
