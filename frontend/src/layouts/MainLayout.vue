<template>
  <el-container class="main-layout">
    <el-aside width="200px" class="aside">
      <div class="logo">SOETree</div>
      <el-menu
        :default-active="$route.path"
        router
        background-color="#304156"
        text-color="#bfcbd9"
        active-text-color="#409EFF"
      >
        <el-menu-item index="/home">
          <el-icon><HomeFilled /></el-icon>
          <span>首页</span>
        </el-menu-item>
        <el-menu-item index="/group1">
          <el-icon><OfficeBuilding /></el-icon>
          <span>一级集团名单</span>
        </el-menu-item>
        <div class="menu-divider" />
        <el-menu-item index="/import/equity" v-if="userStore.role === 'admin'">
          <el-icon><Upload /></el-icon>
          <span>导入产权数据</span>
        </el-menu-item>
        <el-menu-item index="/batch">
          <el-icon><VideoPlay /></el-icon>
          <span>批量生成层级表</span>
        </el-menu-item>
        <el-menu-item index="/hierarchy">
          <el-icon><List /></el-icon>
          <span>主业与层级维护</span>
        </el-menu-item>
        <el-menu-item index="/manual" v-if="userStore.role === 'admin' || userStore.role === 'entry'">
          <el-icon><Document /></el-icon>
          <span>手工填报</span>
        </el-menu-item>
        <div class="menu-divider" />
        <el-menu-item index="/tree">
          <el-icon><Share /></el-icon>
          <span>组织层级树</span>
        </el-menu-item>
        <el-menu-item index="/history">
          <el-icon><Clock /></el-icon>
          <span>历史对比</span>
        </el-menu-item>
        <div class="menu-divider" />
        <el-menu-item index="/users" v-if="userStore.role === 'admin'">
          <el-icon><User /></el-icon>
          <span>用户管理</span>
        </el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <span class="title">国有企业层级与产权信息报送系统</span>
        <div class="user">
          <span>{{ userStore.username }}</span>
          <el-button type="danger" link @click="logout">退出</el-button>
        </div>
      </el-header>
      <el-main class="main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { HomeFilled, OfficeBuilding, Upload, VideoPlay, List, Document, Share, Clock, User } from '@element-plus/icons-vue'
import { useUserStore } from '../store/user'
import { useRouter } from 'vue-router'

const userStore = useUserStore()
const router = useRouter()

function logout() {
  userStore.logout()
  router.push('/login')
}
</script>

<style scoped>
.main-layout { height: 100vh; }
.aside {
  background: #304156;
}
.logo {
  height: 50px;
  line-height: 50px;
  text-align: center;
  color: #fff;
  font-weight: bold;
  font-size: 16px;
}
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #fff;
  box-shadow: 0 1px 4px rgba(0,0,0,0.08);
  padding: 0 20px;
}
.title { font-size: 16px; font-weight: 500; }
.user { display: flex; align-items: center; gap: 12px; }
.main {
  background: #f0f2f5;
  padding: 20px;
}
.menu-divider {
  margin: 8px 0;
  height: 1px;
  background-color: rgba(255, 255, 255, 0.12);
}
</style>
