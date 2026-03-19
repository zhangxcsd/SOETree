<template>
  <div class="group1-page">
    <el-card>
      <template #header>
        <span>一级集团名单管理</span>
      </template>
      <div class="toolbar">
        <el-select v-model="year" placeholder="选择年度" style="width: 120px" @change="loadList">
          <el-option v-for="y in years" :key="y" :label="`${y}年`" :value="y" />
        </el-select>
        <el-button type="primary" @click="openEdit()">新增</el-button>
        <el-button @click="showCopy = true">按年度复制</el-button>
      </div>
      <el-table :data="list" border stripe v-loading="loading">
        <el-table-column prop="group1_fullname" label="一级集团全称" min-width="200" />
        <el-table-column prop="group1_id" label="社会信用代码" width="200" />
        <el-table-column prop="group1_shortname" label="简称" width="120" />
        <el-table-column prop="sasac_name" label="国资监管机构" width="150" />
        <el-table-column prop="status" label="状态" width="80">
          <template #default="{ row }">{{ row.status === 1 ? '正常' : '注销' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" @click="handleDelete(row)" v-if="row.status === 1">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="editVisible" :title="editRow ? '编辑一级集团' : '新增一级集团'" width="500px">
      <el-form :model="form" :rules="rules" ref="formRef" label-width="120px">
        <el-form-item label="统计年度" prop="stat_year">
          <el-input-number v-model="form.stat_year" :min="2000" :max="2100" style="width: 100%" :disabled="!!editRow" />
        </el-form-item>
        <el-form-item label="社会信用代码" prop="group1_id">
          <el-input v-model="form.group1_id" placeholder="统一社会信用代码" :disabled="!!editRow" />
        </el-form-item>
        <el-form-item label="一级集团全称" prop="group1_fullname">
          <el-input v-model="form.group1_fullname" placeholder="必填" />
        </el-form-item>
        <el-form-item label="简称" prop="group1_shortname">
          <el-input v-model="form.group1_shortname" />
        </el-form-item>
        <el-form-item label="国资监管机构" prop="sasac_name">
          <el-select v-model="form.sasac_name" placeholder="请选择或搜索" filterable allow-create default-first-option style="width: 100%">
            <el-option v-for="r in regulators" :key="r" :label="r" :value="r" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注" prop="bz">
          <el-input v-model="form.bz" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" @click="submitEdit" :loading="submitting">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showCopy" title="按年度复制" width="400px">
      <el-form label-width="100px">
        <el-form-item label="源年度">
          <el-select v-model="copyForm.from_year" placeholder="选择" style="width: 100%">
            <el-option v-for="y in years" :key="y" :label="`${y}年`" :value="y" />
          </el-select>
        </el-form-item>
        <el-form-item label="目标年度">
          <el-input-number v-model="copyForm.to_year" :min="2000" :max="2100" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCopy = false">取消</el-button>
        <el-button type="primary" @click="doCopy" :loading="copyLoading">复制</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getGroup1List, getGroup1Years, createGroup1, updateGroup1, deleteGroup1, copyFromYear, getRegulators } from '../api/group1'

const year = ref(new Date().getFullYear())
const years = ref([])
const list = ref([])
const regulators = ref([])
const loading = ref(false)
const editVisible = ref(false)
const editRow = ref(null)
const formRef = ref()
const submitting = ref(false)
const form = reactive({ stat_year: new Date().getFullYear(), group1_id: '', group1_fullname: '', group1_shortname: '', sasac_name: '', bz: '' })
const rules = {
  stat_year: [{ required: true, message: '请输入年度', trigger: 'blur' }],
  group1_id: [{ required: true, message: '请输入社会信用代码', trigger: 'blur' }],
  group1_fullname: [{ required: true, message: '请输入一级集团全称', trigger: 'blur' }]
}
const showCopy = ref(false)
const copyForm = reactive({ from_year: new Date().getFullYear(), to_year: new Date().getFullYear() + 1 })
const copyLoading = ref(false)

async function loadYears() {
  try {
    const data = await getGroup1Years()
    years.value = data && data.length ? data : [new Date().getFullYear()]
    if (!year.value && years.value.length) year.value = years.value[0]
  } catch {
    years.value = [new Date().getFullYear()]
  }
}

async function loadList() {
  if (!year.value) return
  loading.value = true
  try {
    list.value = await getGroup1List(year.value)
  } finally {
    loading.value = false
  }
}

async function loadRegulators() {
  try {
    regulators.value = await getRegulators()
  } catch {
    regulators.value = []
  }
}

function openEdit(row) {
  editRow.value = row
  if (row) {
    Object.assign(form, { stat_year: row.stat_year, group1_id: row.group1_id, group1_fullname: row.group1_fullname, group1_shortname: row.group1_shortname, sasac_name: row.sasac_name, bz: row.bz })
  } else {
    Object.assign(form, { stat_year: year.value, group1_id: '', group1_fullname: '', group1_shortname: '', sasac_name: '', bz: '' })
  }
  editVisible.value = true
}

async function submitEdit() {
  await formRef.value.validate()
  submitting.value = true
  try {
    if (editRow.value) {
      await updateGroup1(editRow.value.catalog_uuid, { group1_fullname: form.group1_fullname, group1_shortname: form.group1_shortname, sasac_name: form.sasac_name, bz: form.bz })
      ElMessage.success('修改成功')
    } else {
      await createGroup1(form)
      ElMessage.success('新增成功')
    }
    editVisible.value = false
    loadList()
    loadYears()
  } finally {
    submitting.value = false
  }
}

async function handleDelete(row) {
  await ElMessageBox.confirm('确定软删除该记录？', '提示', { type: 'warning' })
  await deleteGroup1(row.catalog_uuid)
  ElMessage.success('删除成功')
  loadList()
}

async function doCopy() {
  copyLoading.value = true
  try {
    const data = await copyFromYear(copyForm.from_year, copyForm.to_year)
    ElMessage.success(`已复制 ${data.copied_count} 条记录`)
    showCopy.value = false
    year.value = copyForm.to_year
    loadYears()
    loadList()
  } finally {
    copyLoading.value = false
  }
}

onMounted(() => {
  loadYears()
  loadList()
  loadRegulators()
})
</script>

<style scoped>
.toolbar { margin-bottom: 16px; display: flex; gap: 12px; align-items: center; }
</style>
