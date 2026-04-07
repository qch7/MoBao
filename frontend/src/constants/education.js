/**
 * 教育相关常量：年级、学科、教学风格
 */

export const GRADE_OPTIONS = [
  '小学一年级', '小学二年级', '小学三年级', '小学四年级', '小学五年级', '小学六年级',
  '初一', '初二', '初三', '高一', '高二', '高三', '大学',
]

export const K12_SUBJECT_OPTIONS = [
  '语文', '数学', '英语', '物理', '化学', '生物',
  '历史', '地理', '政治', '信息技术', '美术', '音乐', '其他',
]

export const UNIVERSITY_SUBJECT_OPTIONS = [
  '文学', '理学', '工学', '医学', '法学', '经济学',
  '管理学', '教育学', '艺术学', '哲学', '历史学', '农学',
  '计算机科学', '电子信息', '机械工程', '其他',
]

export const TEACHING_STYLE_OPTIONS = [
  '启发引导', '互动讨论', '案例教学', '情境创设', '讲授为主',
  '项目驱动', '翻转课堂', '游戏化教学', '分层教学', '探究式学习',
  '逻辑推导', '题型精讲',
]

/**
 * 根据年级获取对应的学科选项
 */
export function getSubjectOptions(grade) {
  return grade === '大学' ? UNIVERSITY_SUBJECT_OPTIONS : K12_SUBJECT_OPTIONS
}
