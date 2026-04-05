<template>
  <div ref="containerRef" class="three-ambient"></div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import * as THREE from 'three'

const containerRef = ref(null)

let renderer, scene, camera
let animFrameId = null
let mouseX = 0, mouseY = 0

// ── 品牌色（更柔和的内页版本）──
const PALETTE = [
  new THREE.Color(0xC53D43),
  new THREE.Color(0x3D5A80),
  new THREE.Color(0xC9A96E),
  new THREE.Color(0x5B8C5A),
  new THREE.Color(0xB0A89A),
]

const PARTICLE_COUNT = 180

function createParticles() {
  const geometry = new THREE.BufferGeometry()
  const positions = new Float32Array(PARTICLE_COUNT * 3)
  const colors = new Float32Array(PARTICLE_COUNT * 3)
  const sizes = new Float32Array(PARTICLE_COUNT)
  const velocities = []

  for (let i = 0; i < PARTICLE_COUNT; i++) {
    positions[i * 3]     = (Math.random() - 0.5) * 60
    positions[i * 3 + 1] = (Math.random() - 0.5) * 45
    positions[i * 3 + 2] = (Math.random() - 0.5) * 25

    const color = PALETTE[Math.floor(Math.random() * PALETTE.length)]
    colors[i * 3]     = color.r
    colors[i * 3 + 1] = color.g
    colors[i * 3 + 2] = color.b

    sizes[i] = Math.random() * 0.25 + 0.05

    velocities.push({
      x: (Math.random() - 0.5) * 0.004,
      y: (Math.random() - 0.5) * 0.003,
      z: (Math.random() - 0.5) * 0.002,
    })
  }

  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3))
  geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3))
  geometry.setAttribute('size', new THREE.BufferAttribute(sizes, 1))

  const material = new THREE.ShaderMaterial({
    uniforms: {
      uPixelRatio: { value: Math.min(window.devicePixelRatio, 2) },
    },
    vertexShader: `
      attribute float size;
      varying vec3 vColor;
      uniform float uPixelRatio;
      void main() {
        vColor = color;
        vec4 mvPos = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = size * uPixelRatio * (220.0 / -mvPos.z);
        gl_Position = projectionMatrix * mvPos;
      }
    `,
    fragmentShader: `
      varying vec3 vColor;
      void main() {
        float dist = length(gl_PointCoord - vec2(0.5));
        if (dist > 0.5) discard;
        float alpha = 1.0 - smoothstep(0.1, 0.5, dist);
        alpha *= 0.3;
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

// ── 浮动几何装饰（更少、更透明）──
function createFloatingGeometries() {
  const group = new THREE.Group()
  const configs = [
    { geo: new THREE.OctahedronGeometry(1.6, 0),      pos: [-18, 8, -14],  color: 0xC53D43, speed: 0.0015 },
    { geo: new THREE.DodecahedronGeometry(1.2, 0),     pos: [20, -6, -16],  color: 0x3D5A80, speed: 0.002  },
    { geo: new THREE.IcosahedronGeometry(1.0, 0),      pos: [0, 12, -10],   color: 0xC9A96E, speed: 0.0025 },
  ]

  configs.forEach(cfg => {
    const material = new THREE.MeshBasicMaterial({
      color: cfg.color,
      wireframe: true,
      transparent: true,
      opacity: 0.06,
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

// ── 连线（极少量）──
function createConnections(particles) {
  const maxLines = 80
  const lineGeo = new THREE.BufferGeometry()
  const linePositions = new Float32Array(maxLines * 6)
  const lineColors = new Float32Array(maxLines * 6)
  lineGeo.setAttribute('position', new THREE.BufferAttribute(linePositions, 3))
  lineGeo.setAttribute('color', new THREE.BufferAttribute(lineColors, 3))
  lineGeo.setDrawRange(0, 0)

  const lineMaterial = new THREE.LineBasicMaterial({
    vertexColors: true,
    transparent: true,
    opacity: 0.15,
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
  const maxDist = 6.0
  let lineIdx = 0

  for (let i = 0; i < PARTICLE_COUNT && lineIdx < maxLines; i++) {
    for (let j = i + 1; j < PARTICLE_COUNT && lineIdx < maxLines; j++) {
      const dx = pPositions[i * 3] - pPositions[j * 3]
      const dy = pPositions[i * 3 + 1] - pPositions[j * 3 + 1]
      const dz = pPositions[i * 3 + 2] - pPositions[j * 3 + 2]
      const dist = Math.sqrt(dx * dx + dy * dy + dz * dz)

      if (dist < maxDist) {
        const offset = lineIdx * 6
        linePositions[offset]     = pPositions[i * 3]
        linePositions[offset + 1] = pPositions[i * 3 + 1]
        linePositions[offset + 2] = pPositions[i * 3 + 2]
        linePositions[offset + 3] = pPositions[j * 3]
        linePositions[offset + 4] = pPositions[j * 3 + 1]
        linePositions[offset + 5] = pPositions[j * 3 + 2]

        const alpha = (1 - dist / maxDist) * 0.5
        const r = (pColors[i * 3] + pColors[j * 3]) * 0.5 * alpha
        const g = (pColors[i * 3 + 1] + pColors[j * 3 + 1]) * 0.5 * alpha
        const b = (pColors[i * 3 + 2] + pColors[j * 3 + 2]) * 0.5 * alpha
        lineColors[offset]     = r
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

function init() {
  const container = containerRef.value
  if (!container) return

  const w = container.clientWidth
  const h = container.clientHeight

  scene = new THREE.Scene()
  camera = new THREE.PerspectiveCamera(50, w / h, 0.1, 120)
  camera.position.set(0, 0, 28)

  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
  renderer.setSize(w, h)
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.setClearColor(0x000000, 0)
  container.appendChild(renderer.domElement)

  const particles = createParticles()
  scene.add(particles)

  const connections = createConnections(particles)
  scene.add(connections)

  const geometries = createFloatingGeometries()
  scene.add(geometries)

  const clock = new THREE.Clock()
  let frameCount = 0

  function animate() {
    animFrameId = requestAnimationFrame(animate)
    const elapsed = clock.getElapsedTime()
    frameCount++

    const positions = particles.geometry.attributes.position.array
    const velocities = particles.userData.velocities

    for (let i = 0; i < PARTICLE_COUNT; i++) {
      positions[i * 3]     += velocities[i].x
      positions[i * 3 + 1] += velocities[i].y
      positions[i * 3 + 2] += velocities[i].z

      if (Math.abs(positions[i * 3]) > 30) velocities[i].x *= -1
      if (Math.abs(positions[i * 3 + 1]) > 22) velocities[i].y *= -1
      if (Math.abs(positions[i * 3 + 2]) > 12) velocities[i].z *= -1
    }
    particles.geometry.attributes.position.needsUpdate = true

    // 非常缓慢地旋转整体
    particles.rotation.y += 0.00025
    particles.rotation.x += 0.0001

    // 每 5 帧更新一次连线
    if (frameCount % 5 === 0) {
      updateConnections(connections)
    }
    connections.rotation.copy(particles.rotation)

    // 浮动几何体
    geometries.children.forEach(mesh => {
      mesh.rotation.x += mesh.userData.rotSpeed
      mesh.rotation.y += mesh.userData.rotSpeed * 0.6
      mesh.position.y = mesh.userData.baseY + Math.sin(elapsed * 0.3 + mesh.userData.floatOffset) * 0.8
    })

    // 鼠标视差（非常轻微）
    camera.position.x += (mouseX * 1.5 - camera.position.x) * 0.01
    camera.position.y += (-mouseY * 1.0 - camera.position.y) * 0.01
    camera.lookAt(0, 0, 0)

    renderer.render(scene, camera)
  }

  animate()
}

function onMouseMove(e) {
  mouseX = (e.clientX / window.innerWidth) * 2 - 1
  mouseY = (e.clientY / window.innerHeight) * 2 - 1
}

function onResize() {
  const container = containerRef.value
  if (!container || !renderer || !camera) return
  const w = container.clientWidth
  const h = container.clientHeight
  camera.aspect = w / h
  camera.updateProjectionMatrix()
  renderer.setSize(w, h)
}

onMounted(() => {
  init()
  window.addEventListener('mousemove', onMouseMove, { passive: true })
  window.addEventListener('resize', onResize)
})

onUnmounted(() => {
  if (animFrameId) cancelAnimationFrame(animFrameId)
  window.removeEventListener('mousemove', onMouseMove)
  window.removeEventListener('resize', onResize)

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
.three-ambient {
  position: fixed;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
  overflow: hidden;
}
</style>
