<template>
  <div class="file-icon-wrapper" :class="iconClass">
    <svg viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
      <path
        d="M12 6C12 4.89543 12.8954 4 14 4H28L38 14V42C38 43.1046 37.1046 44 36 44H14C12.8954 44 12 43.1046 12 42V6Z"
        :fill="iconColor"
      />
      <path
        d="M28 4L38 14H30C28.8954 14 28 13.1046 28 12V4Z"
        :fill="iconColorLight"
      />
      <path
        d="M28 4L38 14H30C28.8954 14 28 13.1046 28 12V4Z"
        fill="black"
        fill-opacity="0.1"
      />
      <text
        x="25"
        y="32"
        text-anchor="middle"
        fill="white"
        font-size="10"
        font-weight="bold"
        font-family="Arial, sans-serif"
      >
        {{ iconText }}
      </text>
    </svg>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  filename: {
    type: String,
    required: true
  }
})

const fileTypeConfig = computed(() => {
  const ext = props.filename.split('.').pop().toLowerCase()
  
  const configs = {
    pdf: { text: 'PDF', color: '#E53935', colorLight: '#EF5350', class: 'icon-pdf' },
    doc: { text: 'DOC', color: '#1565C0', colorLight: '#1E88E5', class: 'icon-doc' },
    docx: { text: 'DOC', color: '#1565C0', colorLight: '#1E88E5', class: 'icon-doc' },
    ppt: { text: 'PPT', color: '#D84315', colorLight: '#FF5722', class: 'icon-ppt' },
    pptx: { text: 'PPT', color: '#D84315', colorLight: '#FF5722', class: 'icon-ppt' },
    xls: { text: 'XLS', color: '#2E7D32', colorLight: '#43A047', class: 'icon-xls' },
    xlsx: { text: 'XLS', color: '#2E7D32', colorLight: '#43A047', class: 'icon-xls' },
    txt: { text: 'TXT', color: '#616161', colorLight: '#757575', class: 'icon-txt' },
    md: { text: 'MD', color: '#546E7A', colorLight: '#78909C', class: 'icon-txt' },
    markdown: { text: 'MD', color: '#546E7A', colorLight: '#78909C', class: 'icon-txt' },
    html: { text: 'HTML', color: '#6D4C41', colorLight: '#8D6E63', class: 'icon-txt' },
    htm: { text: 'HTML', color: '#6D4C41', colorLight: '#8D6E63', class: 'icon-txt' },
    css: { text: 'CSS', color: '#00838F', colorLight: '#00ACC1', class: 'icon-txt' },
    js: { text: 'JS', color: '#5D4037', colorLight: '#8D6E63', class: 'icon-txt' },
    ts: { text: 'TS', color: '#1565C0', colorLight: '#1E88E5', class: 'icon-txt' },
    jsx: { text: 'JSX', color: '#455A64', colorLight: '#607D8B', class: 'icon-txt' },
    tsx: { text: 'TSX', color: '#455A64', colorLight: '#607D8B', class: 'icon-txt' },
    csv: { text: 'CSV', color: '#2E7D32', colorLight: '#43A047', class: 'icon-xls' },
    json: { text: 'JSON', color: '#455A64', colorLight: '#607D8B', class: 'icon-txt' },
    xml: { text: 'XML', color: '#5D4037', colorLight: '#8D6E63', class: 'icon-txt' },
    yaml: { text: 'YAML', color: '#616161', colorLight: '#757575', class: 'icon-txt' },
    yml: { text: 'YAML', color: '#616161', colorLight: '#757575', class: 'icon-txt' },
    ini: { text: 'INI', color: '#757575', colorLight: '#9E9E9E', class: 'icon-txt' },
    conf: { text: 'CONF', color: '#757575', colorLight: '#9E9E9E', class: 'icon-txt' },
    log: { text: 'LOG', color: '#757575', colorLight: '#9E9E9E', class: 'icon-txt' },
    sql: { text: 'SQL', color: '#6A1B9A', colorLight: '#8E24AA', class: 'icon-txt' },
    jpg: { text: 'IMG', color: '#7B1FA2', colorLight: '#9C27B0', class: 'icon-img' },
    jpeg: { text: 'IMG', color: '#7B1FA2', colorLight: '#9C27B0', class: 'icon-img' },
    png: { text: 'IMG', color: '#7B1FA2', colorLight: '#9C27B0', class: 'icon-img' },
    gif: { text: 'IMG', color: '#7B1FA2', colorLight: '#9C27B0', class: 'icon-img' },
    mp4: { text: 'MP4', color: '#C62828', colorLight: '#E53935', class: 'icon-video' },
    avi: { text: 'AVI', color: '#C62828', colorLight: '#E53935', class: 'icon-video' },
    mp3: { text: 'MP3', color: '#00897B', colorLight: '#00ACC1', class: 'icon-audio' },
    wav: { text: 'WAV', color: '#00897B', colorLight: '#00ACC1', class: 'icon-audio' },
    zip: { text: 'ZIP', color: '#F57C00', colorLight: '#FF9800', class: 'icon-zip' },
    rar: { text: 'RAR', color: '#F57C00', colorLight: '#FF9800', class: 'icon-zip' },
  }
  
  return configs[ext] || { text: 'FILE', color: '#757575', colorLight: '#9E9E9E', class: 'icon-default' }
})

const iconText = computed(() => fileTypeConfig.value.text)
const iconColor = computed(() => fileTypeConfig.value.color)
const iconColorLight = computed(() => fileTypeConfig.value.colorLight)
const iconClass = computed(() => fileTypeConfig.value.class)
</script>

<style scoped>
.file-icon-wrapper {
  width: 36px;
  height: 36px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.3s ease;
}

.file-icon-wrapper svg {
  width: 100%;
  height: 100%;
  filter: drop-shadow(0 2px 4px rgba(0, 0, 0, 0.1));
}

.file-icon-wrapper:hover svg {
  transform: scale(1.05);
}

.icon-pdf svg {
  filter: drop-shadow(0 2px 8px rgba(229, 57, 53, 0.3));
}

.icon-doc svg,
.icon-docx svg {
  filter: drop-shadow(0 2px 8px rgba(21, 101, 192, 0.3));
}

.icon-ppt svg,
.icon-pptx svg {
  filter: drop-shadow(0 2px 8px rgba(216, 67, 21, 0.3));
}

.icon-xls svg,
.icon-xlsx svg {
  filter: drop-shadow(0 2px 8px rgba(46, 125, 50, 0.3));
}

.icon-img svg {
  filter: drop-shadow(0 2px 8px rgba(123, 31, 162, 0.3));
}

.icon-video svg {
  filter: drop-shadow(0 2px 8px rgba(198, 40, 40, 0.3));
}

.icon-audio svg {
  filter: drop-shadow(0 2px 8px rgba(0, 137, 123, 0.3));
}

.icon-zip svg {
  filter: drop-shadow(0 2px 8px rgba(245, 124, 0, 0.3));
}
</style>
