<template>
  <div class="user-page">
    <el-card>
      <template #header>
        <span>用户管理</span>
      </template>
      <div class="toolbar">
        <el-button type="primary" @click="openEdit()">新增用户</el-button>
      </div>
      <el-table :data="list" border v-loading="loading">
        <el-table-column prop="username" label="用户名" width="150" />
        <el-table-column prop="role" label="角色" width="100">
          <template #default="{ row }">{{ row.role === 'admin' ? '管理员' : row.role === 'entry' ? '录入员' : '普通用户' }}</template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="80">
          <template #default="{ row }">{{ row.status === 1 ? '正常' : '禁用' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="150">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" @click="handleDelete(row)" v-if="row.username !== 'admin'">禁用</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="editVisible" :title="editRow ? '编辑用户' : '新增用户'" width="400px">
      <el-form :model="form" :rules="rules" ref="formRef" label-width="80px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" placeholder="用户名" :disabled="!!editRow" />
        </el-form-item>
        <el-form-item label="密码" prop="password" v-if="!editRow">
          <el-input v-model="form.password" type="password" placeholder="密码" show-password />
        </el-form-item>
        <el-form-item label="新密码" v-if="editRow">
          <el-input v-model="form.password" type="password" placeholder="留空不修改" show-password />
        </el-form-item>
        <el-form-item label="角色" prop="role">
          <el-select v-model="form.role" style="width: 100%">
            <el-option label="管理员" value="admin" />
            <el-option label="录入员" value="entry" />
            <el-option label="普通用户" value="user" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态" v-if="editRow">
          <el-select v-model="form.status" style="width: 100%">
            <el-option label="正常" :value="1" />
            <el-option label="禁用" :value="0" />
          </el-select>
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
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getUserList, createUser, updateUser, deleteUser } from '../api/userMgmt'

const list = ref([])
const loading = ref(false)
const editVisible = ref(false)
const editRow = ref(null)
const formRef = ref()
const submitting = ref(false)
const form = reactive({ username: '', password: '', role: 'user', status: 1 })
const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, message: '密码至少 6 位', trigger: 'blur' }
  ],
}

async function load() {
  loading.value = true
  try {
    list.value = await getUserList()
  } finally {
    loading.value = false
  }
}

function openEdit(row) {
  editRow.value = row
  if (row) {
    Object.assign(form, { username: row.username, password: '', role: row.role, status: row.status })
  } else {
    Object.assign(form, { username: '', password: '', role: 'user', status: 1 })
  }
  editVisible.value = true
}

async function submitEdit() {
  if (!editRow.value && !form.password) {
    ElMessage.warning('请输入密码')
    return
  }
  if (editRow.value && form.password && form.password.length < 6) {
    ElMessage.warning('新密码至少 6 位')
    return
  }
  try { await formRef.value.validate() } catch { return }
  submitting.value = true
  try {
    if (editRow.value) {
      const data = { role: form.role, status: form.status }
      if (form.password) data.password = form.password
      await updateUser(editRow.value.id, data)
      ElMessage.success('修改成功')
    } else {
      await createUser({ username: form.username, password: form.password, role: form.role })
      ElMessage.success('新增成功')
    }
    editVisible.value = false
    load()
  } finally {
    submitting.value = false
  }
}

async function handleDelete(row) {
  await ElMessageBox.confirm('确定禁用该用户？', '提示', { type: 'warning' })
  await deleteUser(row.id)
  ElMessage.success('已禁用')
  load()
}

onMounted(() => load())
</script>
