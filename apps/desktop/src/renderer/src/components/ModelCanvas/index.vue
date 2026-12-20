<template>
  <div ref="host" class="model-canvas">
    <div v-if="loading" class="model-canvas__status">{{ t('loading' /* i18n: 加载中… */) }}</div>
    <div v-else-if="error" class="model-canvas__status model-canvas__status--error">
      {{ t('previewFailed' /* i18n: 预览失败 */) }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { OBJLoader } from 'three/examples/jsm/loaders/OBJLoader.js'
import { FBXLoader } from 'three/examples/jsm/loaders/FBXLoader.js'
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js'

const { t } = useI18n()

const props = defineProps<{ src: string; format?: string }>()

const host = ref<HTMLElement | null>(null)
const loading = ref(true)
const error = ref(false)

let renderer: THREE.WebGLRenderer | null = null
let scene: THREE.Scene | null = null
let camera: THREE.PerspectiveCamera | null = null
let controls: OrbitControls | null = null
let frame = 0
let mixer: THREE.AnimationMixer | null = null
let observer: ResizeObserver | null = null
let generation = 0
let currentRoot: THREE.Object3D | null = null

const clock = new THREE.Clock()

function extension(): string {
  if (props.format) return props.format.toLowerCase()
  const path = props.src.split('?')[0] ?? ''
  return path.split('.').pop()?.toLowerCase() ?? ''
}

function disposeObject(root: THREE.Object3D): void {
  root.traverse((child) => {
    const mesh = child as THREE.Mesh
    mesh.geometry?.dispose()
    const material = mesh.material
    if (Array.isArray(material)) material.forEach((item) => item.dispose())
    else material?.dispose()
  })
}

function disposeScene(): void {
  cancelAnimationFrame(frame)
  mixer?.stopAllAction()
  mixer = null
  currentRoot = null
  if (scene) {
    scene.clear()
    scene = null
  }
  controls?.dispose()
  controls = null
  renderer?.dispose()
  renderer = null
  camera = null
}

function setupScene(): void {
  const element = host.value
  if (!element) return
  const width = Math.max(element.clientWidth, 1)
  const height = Math.max(element.clientHeight, 1)
  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.setSize(width, height)
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.domElement.className = 'model-canvas__canvas'
  element.appendChild(renderer.domElement)

  scene = new THREE.Scene()
  camera = new THREE.PerspectiveCamera(45, width / height, 0.01, 10000)
  camera.position.set(2, 1.5, 3)
  controls = new OrbitControls(camera, renderer.domElement)
  controls.enableDamping = true
  controls.dampingFactor = 0.08

  scene.add(new THREE.HemisphereLight(0xffffff, 0x404050, 2.4))
  const key = new THREE.DirectionalLight(0xffffff, 2.2)
  key.position.set(4, 6, 5)
  scene.add(key)
  const fill = new THREE.DirectionalLight(0xffffff, 1.1)
  fill.position.set(-5, 2, -3)
  scene.add(fill)

  const tick = (): void => {
    frame = requestAnimationFrame(tick)
    mixer?.update(clock.getDelta())
    controls?.update()
    if (renderer && scene && camera) renderer.render(scene, camera)
  }
  frame = requestAnimationFrame(tick)

  observer = new ResizeObserver(() => {
    if (!renderer || !camera) return
    const nextWidth = Math.max(element.clientWidth, 1)
    const nextHeight = Math.max(element.clientHeight, 1)
    camera.aspect = nextWidth / nextHeight
    camera.updateProjectionMatrix()
    renderer.setSize(nextWidth, nextHeight)
  })
  observer.observe(element)
}

function fitCamera(root: THREE.Object3D): void {
  if (!camera || !controls) return
  const box = new THREE.Box3().setFromObject(root)
  if (box.isEmpty()) return
  const size = box.getSize(new THREE.Vector3())
  const center = box.getCenter(new THREE.Vector3())
  const maxDimension = Math.max(size.x, size.y, size.z) || 1
  camera.position.set(
    center.x + maxDimension * 1.2,
    center.y + maxDimension * 0.8,
    center.z + maxDimension * 1.6,
  )
  camera.near = Math.max(maxDimension / 1000, 0.001)
  camera.far = maxDimension * 100
  camera.updateProjectionMatrix()
  controls.target.copy(center)
  controls.update()
}

function keepMaterials(root: THREE.Object3D): void {
  root.traverse((child) => {
    const mesh = child as THREE.Mesh
    if (!mesh.isMesh) return
    if (!mesh.material) {
      mesh.material = new THREE.MeshStandardMaterial({ color: 0xc9d1dc, roughness: 0.65 })
    }
    mesh.castShadow = false
    mesh.receiveShadow = false
  })
}

function loadWith<T>(
  loader: {
    load: (
      src: string,
      done: (value: T) => void,
      progress: undefined,
      fail: (err: unknown) => void,
    ) => void
  },
  onLoad: (value: T) => void,
  onError: () => void,
): void {
  loader.load(props.src, onLoad, undefined, onError)
}

function finish(root: THREE.Object3D, animations: THREE.AnimationClip[] = []): void {
  if (!scene) return
  currentRoot = root
  scene.add(root)
  keepMaterials(root)
  fitCamera(root)
  if (animations.length) {
    mixer = new THREE.AnimationMixer(root)
    mixer.clipAction(animations[0]!).play()
  }
  loading.value = false
}

async function load(): Promise<void> {
  const run = ++generation
  loading.value = true
  error.value = false
  if (currentRoot) {
    scene?.remove(currentRoot)
    disposeObject(currentRoot)
    currentRoot = null
  }
  const ext = extension()
  const fail = (): void => {
    if (run !== generation) return
    error.value = true
    loading.value = false
  }
  try {
    if (ext === 'glb' || ext === 'gltf') {
      loadWith(
        new GLTFLoader(),
        (result) => {
          if (run !== generation) {
            disposeObject(result.scene)
            return
          }
          finish(result.scene, result.animations)
        },
        fail,
      )
    } else if (ext === 'obj') {
      loadWith(
        new OBJLoader(),
        (root) => {
          if (run !== generation) {
            disposeObject(root)
            return
          }
          finish(root)
        },
        fail,
      )
    } else if (ext === 'fbx') {
      loadWith(
        new FBXLoader(),
        (root) => {
          if (run !== generation) {
            disposeObject(root)
            return
          }
          finish(root, root.animations)
        },
        fail,
      )
    } else if (ext === 'stl') {
      loadWith(
        new STLLoader(),
        (geometry) => {
          if (run !== generation) {
            geometry.dispose()
            return
          }
          const material = new THREE.MeshStandardMaterial({
            color: 0xc9d1dc,
            roughness: 0.55,
            metalness: 0.05,
          })
          finish(new THREE.Mesh(geometry, material))
        },
        fail,
      )
    } else {
      fail()
    }
  } catch {
    fail()
  }
}

onMounted(() => {
  setupScene()
  void load()
})

onBeforeUnmount(() => {
  generation += 1
  const canvas = renderer?.domElement
  observer?.disconnect()
  observer = null
  disposeScene()
  canvas?.remove()
})

watch(
  () => [props.src, props.format],
  () => {
    if (scene) void load()
  },
)
</script>

<style scoped lang="less">
.model-canvas {
  position: absolute;
  inset: 0;
}

.model-canvas__canvas {
  display: block;
  width: 100%;
  height: 100%;
}

.model-canvas__status {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--sm-color-text-muted);
  pointer-events: none;
}

.model-canvas__status--error {
  color: var(--sm-color-danger);
}
</style>
