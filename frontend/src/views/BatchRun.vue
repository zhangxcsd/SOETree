<template>
  <div class="batch-page">
    <el-card>
      <template #header>
        <span>批量生成层级表</span>
      </template>
      <div class="toolbar">
        <el-input-number v-model="statYear" :min="2000" :max="2100" placeholder="统计年度" style="width: 150px" />
        <el-button type="primary" :loading="loading" @click="run">生成/更新本年度层级表</el-button>
      </div>
      <el-divider />
      <h4>生成历史</h4>
      <div class="step-desc">
        <p class="desc-title">各阶段含义（按年度批量生成 DIM_ORG_HIERARCHY）：</p>
        <ul>
          <li><strong>导入新增</strong>：根据导入的「产权登记数据」「有限合伙数据」，向层级表新增企业记录的条数（原本不存在的企业）</li>
          <li><strong>导入更新</strong>：根据导入数据，对层级表中已有企业记录进行系统字段更新的条数</li>
          <li><strong>手工维护</strong>：本次生成过程中，由手工填报合并进层级表的记录数</li>
          <li><strong>产权级次核算</strong>：在本次生成中，按投资关系计算并写入「省属产权级次」的节点数（含根与子级）</li>
          <li><strong>管理级次核算</strong>：在本次生成中，按管理关系计算并写入「省属管理级次」的节点数（含根与子级）</li>
        </ul>
      </div>
      <el-table :data="logs" v-loading="logLoading" border>
        <el-table-column prop="stat_year" label="年度" width="80" />
        <el-table-column prop="step1_insert" label="导入新增" width="100" align="right" />
        <el-table-column prop="step2_update" label="导入更新" width="100" align="right" />
        <el-table-column prop="step3_manual" label="手工维护" width="100" align="right" />
        <el-table-column prop="step4_equity_level" label="产权级次核算" width="120" align="right" />
        <el-table-column prop="step5_mgmt_level" label="管理级次核算" width="120" align="right" />
        <el-table-column prop="duration_ms" label="耗时(ms)" width="100" align="right" />
        <el-table-column prop="error_msg" label="错误" min-width="150" show-overflow-tooltip />
        <el-table-column label="执行时间" width="180">
          <template #default="{ row }">{{ formatRunTime(row.run_time) }}</template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { runBatch, getBatchLog } from '../api/batch'

const statYear = ref(new Date().getFullYear())
const loading = ref(false)
const logs = ref([])
const logLoading = ref(false)

function formatRunTime(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  const h = String(d.getHours()).padStart(2, '0')
  const min = String(d.getMinutes()).padStart(2, '0')
  const s = String(d.getSeconds()).padStart(2, '0')
  return `${y}-${m}-${day} ${h}:${min}:${s}`
}

async function run() {
  loading.value = true
  try {
    const data = await runBatch(statYear.value)
    ElMessage.success('跑批完成')
    loadLogs()
  } finally {
    loading.value = false
  }
}

async function loadLogs() {
  logLoading.value = true
  try {
    logs.value = await getBatchLog(20)
  } finally {
    logLoading.value = false
  }
}

onMounted(() => loadLogs())
</script>

<style scoped>
.step-desc {
  margin-bottom: 16px;
  padding: 12px 16px;
  background: #f5f7fa;
  border-radius: 8px;
  font-size: 13px;
  color: #606266;
}
.step-desc .desc-title {
  margin: 0 0 8px;
  font-weight: 600;
  color: #303133;
}
.step-desc ul {
  margin: 0;
  padding-left: 20px;
  line-height: 1.8;
}
</style>
