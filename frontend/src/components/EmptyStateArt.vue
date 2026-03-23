<template>
  <div class="empty-art" :class="[`empty-art--${size}`, { 'empty-art--compact': compact }]">
    <img v-if="showImage" class="empty-art__image" :src="resolvedImage" :alt="altText" />
    <p v-if="title" class="empty-art__title serif">{{ title }}</p>
    <p v-if="description" class="empty-art__desc">{{ description }}</p>
    <div v-if="$slots.default" class="empty-art__actions">
      <slot />
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import intentEmptyImage from '../assets/empty/intent-empty.png'

const props = defineProps({
  title: {
    type: String,
    default: '',
  },
  description: {
    type: String,
    default: '',
  },
  altText: {
    type: String,
    default: '\u7a7a\u6001\u63d0\u793a\u56fe',
  },
  imageSrc: {
    type: String,
    default: '',
  },
  showImage: {
    type: Boolean,
    default: true,
  },
  size: {
    type: String,
    default: 'md',
  },
  compact: {
    type: Boolean,
    default: false,
  },
})

const resolvedImage = computed(() => props.imageSrc || intentEmptyImage)
</script>

<style scoped>
.empty-art {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 10px;
  padding: 20px 0;
  color: var(--text-muted);
}

.empty-art__image {
  width: min(100%, 320px);
  height: auto;
  display: block;
  border-radius: 16px;
  filter: saturate(0.94) contrast(0.98);
}

.empty-art__title {
  font-size: 16px;
  font-weight: 700;
  color: var(--ink-black);
  letter-spacing: 1px;
}

.empty-art__desc {
  max-width: 32ch;
  font-size: 13px;
  line-height: 1.7;
  color: var(--text-muted);
}

.empty-art__actions {
  margin-top: 4px;
  display: flex;
  justify-content: center;
  gap: 10px;
  flex-wrap: wrap;
}

.empty-art--sm {
  gap: 8px;
  padding: 12px 0;
}

.empty-art--sm .empty-art__image {
  width: min(100%, 180px);
  border-radius: 12px;
}

.empty-art--sm .empty-art__title {
  font-size: 14px;
}

.empty-art--sm .empty-art__desc {
  font-size: 12px;
  max-width: 28ch;
}

.empty-art--lg .empty-art__image {
  width: min(100%, 360px);
}

.empty-art--compact {
  padding: 8px 0;
}

.empty-art--compact .empty-art__image {
  width: min(100%, 140px);
  border-radius: 10px;
}

.empty-art--compact .empty-art__title {
  font-size: 13px;
}

.empty-art--compact .empty-art__desc {
  font-size: 12px;
  max-width: 24ch;
}
</style>
