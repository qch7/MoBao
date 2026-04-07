<template>
  <div ref="containerRef" class="three-bg"></div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import * as THREE from 'three'

const containerRef = ref(null)

let renderer, scene, camera
let animFrameId = null
let mouseX = 0, mouseY = 0
let scrollY = 0
let isVisible = true
let observer = null

// ── 品牌色 ──
const PALETTE = [
  new THREE.Color(0xC53D43), // 朱砂
  new THREE.Color(0x3D5A80), // 靛蓝
  new THREE.Color(0xC9A96E), // 琥珀
  new THREE.Color(0x5B8C5A), // 翠绿
  new THREE.Color(0x8A8A8A), // 墨灰
  new THREE.Color(0xD4585E), // 浅朱砂
]

// ── 粒子系统 ──
const PARTICLE_COUNT = 200

function createParticles() {
  const geometry = new THREE.BufferGeometry()
  const positions = new Float32Array(PARTICLE_COUNT * 3)
  const colors = new Float32Array(PARTICLE_COUNT * 3)
  const sizes = new Float32Array(PARTICLE_COUNT)
  const velocities = []

  for (let i = 0; i < PARTICLE_COUNT; i++) {
    // 位置 — 扩展到 3D 空间
    positions[i * 3] = (Math.random() - 0.5) * 50
    positions[i * 3 + 1] = (Math.random() - 0.5) * 40
    positions[i * 3 + 2] = (Math.random() - 0.5) * 30

    // 颜色
    const color = PALETTE[Math.floor(Math.random() * PALETTE.length)]
    colors[i * 3] = color.r
    colors[i * 3 + 1] = color.g
    colors[i * 3 + 2] = color.b

    // 大小
    sizes[i] = Math.random() * 0.35 + 0.08

    // 漂浮速度
    velocities.push({
      x: (Math.random() - 0.5) * 0.008,
      y: (Math.random() - 0.5) * 0.006,
      z: (Math.random() - 0.5) * 0.005,
    })
  }

  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3))
  geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3))
  geometry.setAttribute('size', new THREE.BufferAttribute(sizes, 1))

  // 自定义着色器让粒子带高斯模糊边缘 + 发光
  const material = new THREE.ShaderMaterial({
    uniforms: {
      uTime: { value: 0 },
      uPixelRatio: { value: Math.min(window.devicePixelRatio, 2) },
    },
    vertexShader: `
      attribute float size;
      varying vec3 vColor;
      uniform float uPixelRatio;
      void main() {
        vColor = color;
        vec4 mvPos = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = size * uPixelRatio * (280.0 / -mvPos.z);
        gl_Position = projectionMatrix * mvPos;
      }
    `,
    fragmentShader: `
      varying vec3 vColor;
      void main() {
        float dist = length(gl_PointCoord - vec2(0.5));
        if (dist > 0.5) discard;
        float alpha = 1.0 - smoothstep(0.15, 0.5, dist);
        alpha *= 0.55;
        gl_FragColor = vec4(vColor, alpha);
      }
    `,
    transparent: true,
    depthWrite: false,
    vertexColors: true,
    blending: THREE.AdditiveBlending,
  })

  const points = new THREE.Points(geometry, material)
  points.userData.velocities = velocities
  return points
}

// ── 连接线 ──
function createConnections(particles) {
  const maxLines = 200
  const lineGeo = new THREE.BufferGeometry()
  const linePositions = new Float32Array(maxLines * 6)
  const lineColors = new Float32Array(maxLines * 6)
  lineGeo.setAttribute('position', new THREE.BufferAttribute(linePositions, 3))
  lineGeo.setAttribute('color', new THREE.BufferAttribute(lineColors, 3))
  lineGeo.setDrawRange(0, 0)

  const lineMaterial = new THREE.LineBasicMaterial({
    vertexColors: true,
    transparent: true,
    opacity: 0.3,
    blending: THREE.NormalBlending,
    depthWrite: false,
  })

  const lines = new THREE.LineSegments(lineGeo, lineMaterial)
  lines.userData.maxLines = maxLines
  lines.userData.particles = particles
  return lines
}

function updateConnections(lines) {
  const particles = lines.userData.particles
  const pPositions = particles.geometry.attributes.position.array
  const pColors = particles.geometry.attributes.color.array
  const linePositions = lines.geometry.attributes.position.array
  const lineColors = lines.geometry.attributes.color.array
  const maxLines = lines.userData.maxLines
  const maxDist = 5.0
  let lineIdx = 0

  for (let i = 0; i < PARTICLE_COUNT && lineIdx < maxLines; i++) {
    for (let j = i + 1; j < PARTICLE_COUNT && lineIdx < maxLines; j++) {
      const dx = pPositions[i * 3] - pPositions[j * 3]
      const dy = pPositions[i * 3 + 1] - pPositions[j * 3 + 1]
      const dz = pPositions[i * 3 + 2] - pPositions[j * 3 + 2]
      const dist = Math.sqrt(dx * dx + dy * dy + dz * dz)

      if (dist < maxDist) {
        const offset = lineIdx * 6
        linePositions[offset] = pPositions[i * 3]
        linePositions[offset + 1] = pPositions[i * 3 + 1]
        linePositions[offset + 2] = pPositions[i * 3 + 2]
        linePositions[offset + 3] = pPositions[j * 3]
        linePositions[offset + 4] = pPositions[j * 3 + 1]
        linePositions[offset + 5] = pPositions[j * 3 + 2]

        const alpha = 1 - dist / maxDist
        const r = (pColors[i * 3] + pColors[j * 3]) * 0.5 * alpha
        const g = (pColors[i * 3 + 1] + pColors[j * 3 + 1]) * 0.5 * alpha
        const b = (pColors[i * 3 + 2] + pColors[j * 3 + 2]) * 0.5 * alpha
        lineColors[offset] = r
        lineColors[offset + 1] = g
        lineColors[offset + 2] = b
        lineColors[offset + 3] = r
        lineColors[offset + 4] = g
        lineColors[offset + 5] = b

        lineIdx++
      }
    }
  }

  lines.geometry.setDrawRange(0, lineIdx * 2)
  lines.geometry.attributes.position.needsUpdate = true
  lines.geometry.attributes.color.needsUpdate = true
}

// ── 浮动几何体 ──
function createFloatingGeometries() {
  const group = new THREE.Group()

  const configs = [
    { geo: new THREE.DodecahedronGeometry(2.2, 0), pos: [-12, 5, -8], color: 0xC53D43, speed: 0.003 },
    { geo: new THREE.OctahedronGeometry(1.8, 0), pos: [14, -4, -12], color: 0x3D5A80, speed: 0.004 },
    { geo: new THREE.IcosahedronGeometry(1.5, 0), pos: [-8, -7, -6], color: 0xC9A96E, speed: 0.005 },
    { geo: new THREE.TetrahedronGeometry(2.0, 0), pos: [10, 8, -10], color: 0x5B8C5A, speed: 0.0035 },
  ]

  configs.forEach(cfg => {
    const material = new THREE.MeshBasicMaterial({
      color: cfg.color,
      wireframe: true,
      transparent: true,
      opacity: 0.12,
    })
    const mesh = new THREE.Mesh(cfg.geo, material)
    mesh.position.set(...cfg.pos)
    mesh.userData.rotSpeed = cfg.speed
    mesh.userData.floatOffset = Math.random() * Math.PI * 2
    mesh.userData.baseY = cfg.pos[1]
    group.add(mesh)
  })

  return group
}

// ── 初始化场景 ──
function init() {
  const container = containerRef.value
  if (!container) return

  const w = container.clientWidth
  const h = container.clientHeight

  // 场景
  scene = new THREE.Scene()

  // 相机
  camera = new THREE.PerspectiveCamera(55, w / h, 0.1, 100)
  camera.position.set(0, 0, 22)

  // 渲染器
  renderer = new THREE.WebGLRenderer({
    antialias: true,
    alpha: true,
  })
  renderer.setSize(w, h)
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.setClearColor(0x000000, 0)
  container.appendChild(renderer.domElement)

  // 粒子
  const particles = createParticles()
  scene.add(particles)

  // 连接线
  const connections = createConnections(particles)
  scene.add(connections)

  // 几何体
  const geometries = createFloatingGeometries()
  scene.add(geometries)

  // 非常微弱的环境光
  const ambient = new THREE.AmbientLight(0xffffff, 0.3)
  scene.add(ambient)

  // ── 动画循环 ──
  const clock = new THREE.Clock()
  let frameCount = 0

  function animate() {
    animFrameId = requestAnimationFrame(animate)
    if (!isVisible) return
    const elapsed = clock.getElapsedTime()
    frameCount++

    // 更新粒子位置
    const positions = particles.geometry.attributes.position.array
    const velocities = particles.userData.velocities

    for (let i = 0; i < PARTICLE_COUNT; i++) {
      positions[i * 3] += velocities[i].x
      positions[i * 3 + 1] += velocities[i].y
      positions[i * 3 + 2] += velocities[i].z

      // 边界弹回
      if (Math.abs(positions[i * 3]) > 25) velocities[i].x *= -1
      if (Math.abs(positions[i * 3 + 1]) > 20) velocities[i].y *= -1
      if (Math.abs(positions[i * 3 + 2]) > 15) velocities[i].z *= -1
    }
    particles.geometry.attributes.position.needsUpdate = true

    // 粒子整体缓慢旋转 + 滚动加速
    const scrollBoost = 1 + scrollY * 0.0003
    particles.rotation.y += 0.0006 * scrollBoost
    particles.rotation.x += 0.0002 * scrollBoost

    // 每 3 帧更新一次连接线（性能优化）
    if (frameCount % 3 === 0) {
      updateConnections(connections)
    }
    connections.rotation.copy(particles.rotation)

    // 浮动几何体
    geometries.children.forEach(mesh => {
      mesh.rotation.x += mesh.userData.rotSpeed
      mesh.rotation.y += mesh.userData.rotSpeed * 0.7
      mesh.position.y = mesh.userData.baseY + Math.sin(elapsed * 0.5 + mesh.userData.floatOffset) * 1.2
    })

    // 鼠标驱动摄像机
    camera.position.x += (mouseX * 3 - camera.position.x) * 0.02
    camera.position.y += (-mouseY * 2 - camera.position.y) * 0.02
    camera.lookAt(0, 0, 0)

    // 着色器时间
    particles.material.uniforms.uTime.value = elapsed

    renderer.render(scene, camera)
  }

  animate()
}

// ── 事件 ──
function onMouseMove(e) {
  mouseX = (e.clientX / window.innerWidth) * 2 - 1
  mouseY = (e.clientY / window.innerHeight) * 2 - 1
}

function onScroll() {
  scrollY = window.scrollY || document.documentElement.scrollTop
}

function onResize() {
  const container = containerRef.value
  if (!container || !renderer || !camera) return
  const w = container.clientWidth
  const h = container.clientHeight
  camera.aspect = w / h
  camera.updateProjectionMatrix()
  renderer.setSize(w, h)
  if (scene) {
    scene.traverse(obj => {
      if (obj.material && obj.material.uniforms && obj.material.uniforms.uPixelRatio) {
        obj.material.uniforms.uPixelRatio.value = Math.min(window.devicePixelRatio, 2)
      }
    })
  }
}

// ── 生命周期 ──
onMounted(() => {
  init()
  window.addEventListener('mousemove', onMouseMove, { passive: true })
  window.addEventListener('scroll', onScroll, { passive: true })
  window.addEventListener('resize', onResize)

  // 离屏时暂停渲染
  if (containerRef.value && window.IntersectionObserver) {
    observer = new IntersectionObserver(
      ([entry]) => { isVisible = entry.isIntersecting },
      { threshold: 0 }
    )
    observer.observe(containerRef.value)
  }
})

onUnmounted(() => {
  if (animFrameId) cancelAnimationFrame(animFrameId)
  if (observer) { observer.disconnect(); observer = null }
  window.removeEventListener('mousemove', onMouseMove)
  window.removeEventListener('scroll', onScroll)
  window.removeEventListener('resize', onResize)

  // 清理 GPU 资源
  if (scene) {
    scene.traverse(obj => {
      if (obj.geometry) obj.geometry.dispose()
      if (obj.material) {
        if (Array.isArray(obj.material)) {
          obj.material.forEach(m => m.dispose())
        } else {
          obj.material.dispose()
        }
      }
    })
  }
  if (renderer) {
    renderer.dispose()
    containerRef.value?.removeChild(renderer.domElement)
  }
  scene = null
  camera = null
  renderer = null
})
</script>

<style scoped>
.three-bg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
  overflow: hidden;
}
</style>
