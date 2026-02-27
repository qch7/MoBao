/**
 * Markdown + LaTeX 数学公式渲染工具
 *
 * 策略：先将 $...$ 和 $$...$$ 中的公式提取为占位符，
 * 用 marked 解析 Markdown，再将占位符替换回 KaTeX 渲染结果。
 * 这样可以避免 marked 破坏 LaTeX 语法。
 */
import { marked } from 'marked'
import katex from 'katex'
import 'katex/dist/katex.min.css'

// marked 配置
marked.setOptions({
    breaks: true,       // 换行转 <br>
    gfm: true,          // GitHub Flavored Markdown
})

/**
 * 将内容中的 LaTeX 公式渲染为 HTML
 * @param {string} text - 原始文本（可能包含 Markdown + LaTeX）
 * @returns {string} 渲染后的 HTML
 */
export function renderMarkdown(text) {
    if (!text || typeof text !== 'string') return ''

    const placeholders = []
    let idx = 0

    // 1. 提取 \[...\] 块级公式
    let processed = text.replace(/\\\[([\s\S]+?)\\\]/g, (_, formula) => {
        const key = `%%MATH_BLOCK_${idx++}%%`
        placeholders.push({ key, formula: formula.trim(), displayMode: true })
        return key
    })

    // 2. 提取 $$...$$ 块级公式
    processed = processed.replace(/\$\$([\s\S]+?)\$\$/g, (_, formula) => {
        const key = `%%MATH_BLOCK_${idx++}%%`
        placeholders.push({ key, formula: formula.trim(), displayMode: true })
        return key
    })

    // 3. 提取 \(...\) 行内公式
    processed = processed.replace(/\\\(([\s\S]+?)\\\)/g, (_, formula) => {
        const key = `%%MATH_INLINE_${idx++}%%`
        placeholders.push({ key, formula: formula.trim(), displayMode: false })
        return key
    })

    // 4. 提取 $...$ 行内公式（排除 $$ 开头的情况）
    processed = processed.replace(/(?<!\$)\$(?!\$)((?:[^$\\]|\\.)+?)\$/g, (_, formula) => {
        const key = `%%MATH_INLINE_${idx++}%%`
        placeholders.push({ key, formula: formula.trim(), displayMode: false })
        return key
    })

    // 5. Markdown 解析
    let html = marked.parse(processed)

    // 6. 将占位符替换回 KaTeX 渲染结果
    for (const { key, formula, displayMode } of placeholders) {
        try {
            const rendered = katex.renderToString(formula, {
                displayMode,
                throwOnError: false,    // 公式有误时降级显示原始文本
                strict: false,
                trust: true,
            })
            html = html.replace(key, rendered)
        } catch {
            // KaTeX 渲染失败时，显示原始公式文本
            const escapedFormula = formula
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
            const wrapper = displayMode
                ? `<div class="math-error">$$${escapedFormula}$$</div>`
                : `<code>$${escapedFormula}$</code>`
            html = html.replace(key, wrapper)
        }
    }

    return html
}
