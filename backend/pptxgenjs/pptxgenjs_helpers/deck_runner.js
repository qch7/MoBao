"use strict";
/**
 * 墨宝 Agent PPT 引擎的构建框架。
 *
 * 每一页是一个独立模块（slide_01.js、slide_02.js …）：
 *
 *   module.exports = {
 *     title: "探究一：在方格纸上数面积",   // 用于大纲与报告
 *     notes: "教师讲稿……",                // 可选：演讲者备注
 *     footer: true,                        // 可选：封面可设为 false
 *     build(slide, ctx) { ... },           // 用 pptxgenjs 在 slide 上绘制内容
 *   };
 *
 * 框架统一负责：主题背景、页脚与页码、逐页错误隔离、布局检查（重叠 / 越界 / 文字溢出）、写出 .pptx，
 * 并在标准输出最后一行打印 JSON 报告（以 REPORT_MARKER 开头），供 Agent 读取后修正。
 */
const fs = require("fs");
const path = require("path");
const PptxGenJS = require("pptxgenjs");
const { svgToDataUri } = require("./svg");
const { latexToSvgDataUri } = require("./latex");
const { imageSizingContain, imageSizingCrop, getImageDimensions } = require("./image");
const { codeToRuns } = require("./code");
const layout = require("./layout");

const REPORT_MARKER = "@@DECK_REPORT@@";
const SLIDE_W = 13.333;
const SLIDE_H = 7.5;
const SLIDE_FILE_RE = /^slide_(\d{2})\.js$/;

const DEFAULT_THEME = {
  fontFace: "Microsoft YaHei",
  titleFontFace: "Microsoft YaHei",
  colors: {
    primary: "1F6F8B",
    secondary: "2A9D8F",
    accent: "E07A5F",
    text: "2B2D42",
    muted: "6B7280",
    background: "F8FAFC",
    surface: "FFFFFF",
  },
};

function mergeTheme(custom) {
  const t = custom && typeof custom === "object" ? custom : {};
  return {
    ...DEFAULT_THEME,
    ...t,
    colors: { ...DEFAULT_THEME.colors, ...(t.colors || {}) },
  };
}

const hex = (c) => String(c || "").replace(/^#/, "");

// ---------------------------------------------------------------------------
// 文字溢出估算：pptxgenjs 不排版，这里按字号粗略估算换行后的高度
// ---------------------------------------------------------------------------
// 中日韩字符和全角符号按 1 个字号宽计算，其余按 0.55 个字号宽
const isWide = (ch) => /[ᄀ-￿]/.test(ch) && !/[｡-ﾟ]/.test(ch);

function textWidthInches(text, fontSize) {
  let units = 0;
  for (const ch of text) units += isWide(ch) ? 1 : 0.55;
  return (units * fontSize) / 72;
}

function splitParagraphs(obj) {
  const base = obj.options || {};
  const runs = Array.isArray(obj.text)
    ? obj.text
    : typeof obj.text === "string"
      ? [{ text: obj.text, options: {} }]
      : [];
  const paragraphs = [];
  let current = null;
  const start = (opts) => {
    current = { text: "", fontSize: opts.fontSize || base.fontSize || 18, bullet: !!(opts.bullet || base.bullet), opts };
    paragraphs.push(current);
  };
  for (const run of runs) {
    const opts = (run && run.options) || {};
    const pieces = String((run && run.text) || "").split("\n");
    pieces.forEach((piece, i) => {
      if (!current || i > 0 || (opts.bullet && current.text)) start(opts);
      current.text += piece;
      current.fontSize = Math.max(current.fontSize, opts.fontSize || 0);
    });
    if (opts.breakLine) current = null;
  }
  return paragraphs;
}

function estimateTextOverflow(slide) {
  const findings = [];
  (slide._slideObjects || []).forEach((obj, index) => {
    if (obj._type !== "text" || obj.text == null) return;
    const o = obj.options || {};
    if (![o.x, o.y, o.w, o.h].every((v) => typeof v === "number")) return;
    if (o.fit === "shrink" || o.shrinkText) return;
    const innerW = Math.max(o.w - 0.2, 0.1);
    const innerH = Math.max(o.h - 0.1, 0.05);
    let needed = 0;
    let sample = "";
    for (const p of splitParagraphs(obj)) {
      const fs = p.fontSize || 18;
      const width = Math.max(innerW - (p.bullet ? 0.3 : 0), 0.1);
      const lines = Math.max(1, Math.ceil((textWidthInches(p.text, fs) * 1.05) / width));
      const spacing = o.lineSpacingMultiple || p.opts.lineSpacingMultiple || 1.2;
      needed += (lines * fs * spacing) / 72;
      needed += ((p.opts.paraSpaceBefore || o.paraSpaceBefore || 0) + (p.opts.paraSpaceAfter || o.paraSpaceAfter || 0)) / 72;
      if (!sample) sample = p.text.slice(0, 16);
    }
    if (needed > innerH * 1.1 + 0.05) {
      findings.push(
        `文本框 #${index}（"${sample}…"）估计需要高度 ${needed.toFixed(2)}in，实际只有 ${o.h.toFixed(2)}in，文字可能溢出：请减少文字、调小字号或加大文本框`
      );
    }
  });
  return findings;
}

function collectSlideText(slide) {
  const lines = [];
  for (const obj of slide._slideObjects || []) {
    if (obj._type !== "text" || obj.text == null) continue;
    for (const p of splitParagraphs(obj)) {
      const t = p.text.trim();
      if (t) lines.push(t);
    }
  }
  return lines;
}

// 捕获 layout 帮助函数打印的警告
function captureConsole(fn) {
  const lines = [];
  const original = { log: console.log, warn: console.warn, error: console.error };
  const sink = (...args) => lines.push(args.map(String).join(" "));
  console.log = sink;
  console.warn = sink;
  console.error = sink;
  try {
    fn();
  } finally {
    Object.assign(console, original);
  }
  return lines;
}

function errorLocation(err, file) {
  const stack = String((err && err.stack) || "");
  const escaped = file.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const m = stack.match(new RegExp(`${escaped}:(\\d+)(?::(\\d+))?`));
  return m ? `${file}:${m[1]}${m[2] ? ":" + m[2] : ""}` : file;
}

function errorDetail(err, file) {
  const message = String((err && err.message) || err);
  // 语法错误时 Node 会在栈的开头给出出错的源码行和指示符
  const stack = String((err && err.stack) || "");
  const snippet = err instanceof SyntaxError ? stack.split("\n").slice(1, 3).join("\n") : "";
  return { message, location: errorLocation(err, file), snippet };
}

// ---------------------------------------------------------------------------
// 构建
// ---------------------------------------------------------------------------
function makeContext(pptx, theme, deckTitle, index, total) {
  const c = theme.colors;
  const area = { x: 0.6, y: 1.45, w: SLIDE_W - 1.2, h: 5.35 };
  const ctx = {
    pptx,
    ShapeType: pptx.ShapeType,
    theme,
    colors: c,
    W: SLIDE_W,
    H: SLIDE_H,
    index,
    total,
    deckTitle,
    area,
    svg: (markup) => svgToDataUri(markup),
    latex: (tex, display = true) => latexToSvgDataUri(tex, display),
    codeRuns: (source, language) => codeToRuns(source, language),
    imageSizingContain,
    imageSizingCrop,
    getImageDimensions,
    /** 标准标题：返回内容区起始 y */
    addTitle(slide, title, opts = {}) {
      slide.addText(String(title || ""), {
        x: 0.6, y: 0.35, w: SLIDE_W - 1.2, h: 0.75,
        fontFace: theme.titleFontFace, fontSize: opts.fontSize || 28, bold: true,
        color: hex(opts.color || c.text), valign: "middle", margin: 0,
      });
      slide.addShape(pptx.ShapeType.rect, {
        x: 0.6, y: 1.12, w: 0.9, h: 0.06, fill: { color: hex(opts.barColor || c.accent) }, line: { type: "none" },
      });
      return area.y;
    },
    /** 公式：按高度等比缩放插入，返回实际宽度 */
    addFormula(slide, tex, opts = {}) {
      const uri = latexToSvgDataUri(tex, opts.display !== false);
      let svg = Buffer.from(uri.split(",")[1], "base64").toString("utf8");
      const color = hex(opts.color || c.text);
      svg = svg.replace(/#000000/g, `#${color}`);
      const wMatch = svg.match(/width="([0-9.]+)px"/);
      const hMatch = svg.match(/height="([0-9.]+)px"/);
      const ratio = wMatch && hMatch ? parseFloat(wMatch[1]) / parseFloat(hMatch[1]) : 4;
      const h = opts.h || 0.6;
      const w = Math.min(h * ratio, opts.maxW || SLIDE_W - (opts.x || 0) - 0.3);
      slide.addImage({ data: svgToDataUri(svg), x: opts.x || 0, y: opts.y || 0, w, h: w / ratio });
      return w;
    },
  };
  return ctx;
}

function addFooter(slide, pptx, theme, deckTitle, index, total) {
  const c = theme.colors;
  slide.addText(String(deckTitle || ""), {
    x: 0.6, y: 7.0, w: 8, h: 0.3, fontFace: theme.fontFace, fontSize: 10, color: hex(c.muted), margin: 0,
  });
  slide.addText(`${index} / ${total}`, {
    x: SLIDE_W - 2.6, y: 7.0, w: 2, h: 0.3, fontFace: theme.fontFace, fontSize: 10, color: hex(c.muted),
    align: "right", margin: 0,
  });
}

/**
 * slides: [{ file, mod } | { file, error }]
 * strict=true 时任何一页出错即以非零状态退出（最终构建），否则只写报告（检查构建）。
 */
async function buildDeck({ theme: customTheme, slides, outFile, strict = false }) {
  const theme = mergeTheme(customTheme);
  const deckTitle = theme.title || "课件";
  const pptx = new PptxGenJS();
  pptx.layout = "LAYOUT_WIDE";
  pptx.title = deckTitle;
  pptx.theme = { headFontFace: theme.titleFontFace, bodyFontFace: theme.fontFace };

  const total = slides.length;
  const report = { ok: true, outFile, slideCount: total, deckTitle, slides: [] };

  slides.forEach((entry, i) => {
    const index = i + 1;
    const item = {
      file: entry.file,
      index,
      title: "",
      error: null,
      issues: { severeOverlaps: 0, overlaps: 0, outOfBounds: 0, textOverflow: 0 },
      messages: [],
      text: [],
      notes: "",
    };
    report.slides.push(item);

    if (entry.error) {
      item.error = { stage: "load", ...errorDetail(entry.error, entry.file) };
      report.ok = false;
      return;
    }
    const mod = entry.mod || {};
    item.title = String(mod.title || "");
    item.notes = typeof mod.notes === "string" ? mod.notes : "";
    if (typeof mod.build !== "function") {
      item.error = { stage: "load", message: "模块必须导出 build(slide, ctx) 函数", location: entry.file, snippet: "" };
      report.ok = false;
      return;
    }

    const slide = pptx.addSlide();
    slide.background = { color: hex(theme.colors.background) };
    try {
      mod.build(slide, makeContext(pptx, theme, deckTitle, index, total));
    } catch (err) {
      item.error = { stage: "build", ...errorDetail(err, entry.file) };
      report.ok = false;
      return;
    }
    item.text = collectSlideText(slide).slice(0, 30);
    if (mod.footer !== false) addFooter(slide, pptx, theme, deckTitle, index, total);
    if (item.notes) slide.addNotes(item.notes);

    const overlapLines = captureConsole(() => layout.warnIfSlideHasOverlaps(slide, pptx));
    const boundsLines = captureConsole(() => layout.warnIfSlideElementsOutOfBounds(slide, pptx));
    const overflow = estimateTextOverflow(slide);

    const severe = overlapLines.filter((l) => l.includes("Severe text overlap"));
    const plain = overlapLines.filter((l) => l.includes("Overlap detected between"));
    const bounds = boundsLines.filter((l) => l.includes("exceeds slide bounds"));
    item.issues = {
      severeOverlaps: severe.length,
      overlaps: plain.length,
      outOfBounds: bounds.length,
      textOverflow: overflow.length,
    };
    item.messages = [...severe, ...bounds, ...overflow].slice(0, 6).map((m) => m.slice(0, 400));
  });

  if (report.ok || !strict) {
    await pptx.writeFile({ fileName: outFile });
  }
  process.stdout.write(`\n${REPORT_MARKER}${JSON.stringify(report)}\n`);
  if (strict && !report.ok) process.exitCode = 1;
  return report;
}

/** 检查构建：从工作目录加载 theme.js 和 slide_XX.js（逐个 require，单页语法错误不影响其他页）。 */
async function runFromDir(dir, { outFile }) {
  let theme = {};
  const themePath = path.join(dir, "theme.js");
  if (fs.existsSync(themePath)) {
    try {
      theme = require(themePath);
    } catch (err) {
      process.stdout.write(`theme.js 加载失败，使用默认主题：${err.message}\n`);
    }
  }
  const files = fs
    .readdirSync(dir)
    .filter((f) => SLIDE_FILE_RE.test(f))
    .sort();
  const slides = files.map((file) => {
    try {
      return { file, mod: require(path.join(dir, file)) };
    } catch (error) {
      return { file, error };
    }
  });
  return buildDeck({ theme, slides, outFile, strict: false });
}

module.exports = { buildDeck, runFromDir, REPORT_MARKER, DEFAULT_THEME };
