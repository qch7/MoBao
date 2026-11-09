# pptxgenjs 运行时（Agent PPT 引擎 / Codex 引擎共用）

这里是墨宝 Agent PPT 引擎的 Node.js 运行时，安装方式：在本目录执行 `npm ci`。

- `node_modules/`：`pptxgenjs`、`mathjax-full`（公式）、`prismjs`（代码高亮）
- `pptxgenjs_helpers/deck_runner.js`：构建框架（主题、页脚页码、逐页错误隔离、布局检查、写出 .pptx 与 JSON 报告）
- `pptxgenjs_helpers/{layout,svg,image,latex,code,util}.js`：deck_runner 使用的辅助模块
- `output/`：生成时的临时工作目录（`output/<会话ID>_<运行ID>/`），生成结束后自动清理

## 页面模块约定

Agent 在工作目录里编写 `theme.js` 和 `slide_01.js`、`slide_02.js` …，每页导出：

```javascript
module.exports = {
  title: "本页标题",
  notes: "讲稿（可选）",
  footer: true,            // 封面可设为 false
  build(slide, ctx) { /* 用 pptxgenjs 绘制 */ },
};
```

`ctx` 提供 `W/H`、`area`（内容区）、`colors/theme`、`addTitle`、`addFormula`、`svg`、`codeRuns`、`ShapeType`、`index/total` 等，
完整说明见 `backend/app/agents/prompts/SOUL.md` 的 `generators.agent_ppt.system`。

- 检查构建：`build.js` 调用 `deck_runner.runFromDir()`，逐个 require 页面文件，单页出错不影响其他页。
- 最终产物：通过检查的页面被内联成一个独立脚本 `gen_<主题>_<运行ID>.js`（调用 `deck_runner.buildDeck()`），
  与 .pptx 一起保存，课件"对话修改"功能会在这个脚本上打补丁后重新构建。

## 执行沙箱

所有脚本都通过 `app/agents/services/node_sandbox.py` 在 Node.js 权限模型下运行：只能读取本运行时和自己的工作目录、
只能写自己的工作目录，禁止子进程、worker、原生插件；Node.js >= 25 时禁止联网；环境变量中没有任何密钥。
因此不要使用需要原生插件的 `pptxgenjs_helpers/index.js`、`text.js`、`layout_builders.js`（依赖 skia-canvas）。

## Codex 引擎

Codex 引擎同样使用本运行时：Codex CLI 在 `output/<会话ID>/` 中编写一个完整的独立脚本，
它读取本目录的 `AGENTS.md` 作为工作说明（因此 `AGENTS.md` 保持面向 Codex 的英文说明）。
生成的脚本同样在上述沙箱中执行。
