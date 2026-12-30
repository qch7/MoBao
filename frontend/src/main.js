import { createApp } from 'vue'
import { createPinia } from 'pinia'
import {
    ElButton, ElCheckbox, ElDialog, ElDrawer, ElDropdown, ElDropdownItem, ElDropdownMenu,
    ElInput, ElOption, ElScrollbar, ElSelect, ElSkeleton, ElSwitch, ElTabPane, ElTabs,
    ElTooltip, ElUpload, provideGlobalConfig,
} from 'element-plus'
import 'element-plus/dist/index.css'
import App from './App.vue'
import router from './router'
import './assets/main.css'
import './assets/select-theme.css'

const app = createApp(App)

// 只注册页面用到的组件，其余不进打包产物。模板里用到新的 el-* 组件时在这里补上；
// tests/elementComponents.test.js 会检查有没有漏掉。
const elementComponents = [
    ElButton, ElCheckbox, ElDialog, ElDrawer, ElDropdown, ElDropdownItem, ElDropdownMenu,
    ElInput, ElOption, ElScrollbar, ElSelect, ElSkeleton, ElSwitch, ElTabPane, ElTabs,
    ElTooltip, ElUpload,
]
for (const component of elementComponents) {
    app.component(component.name, component)
}

app.use(createPinia())
app.use(router)
provideGlobalConfig({ size: 'default', zIndex: 3000 }, app, true)
app.mount('#app')
