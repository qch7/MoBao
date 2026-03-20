# PPT 生成指引

你在这个工作目录中，需要使用 `pptxgenjs` 库生成教学用 PPT 文件。

## 可用依赖

- `pptxgenjs`：用于生成 PPTX 文件的 Node.js 库
- `./pptxgenjs_helpers/`：一套辅助模块，提供布局检测、图片尺寸、SVG 转换等功能

## 生成规则

1. 生成一个 **单独的 `.js` 文件**，运行后直接在当前目录产出 `.pptx` 文件
2. 文件名使用小写英文 + 下划线，如 `lesson_output.js`
3. 使用 `pptx.writeFile({ fileName: "输出文件名.pptx" })` 保存文件
4. 幻灯片尺寸使用宽屏 `LAYOUT_WIDE`（13.333 x 7.5 英寸）
5. 中文字体使用 `Microsoft YaHei`
6. 语言设置为 `zh-CN`

## helpers 使用示例

```javascript
const PptxGenJS = require("pptxgenjs");
const { imageSizingContain } = require("./pptxgenjs_helpers/image");
const { svgToDataUri } = require("./pptxgenjs_helpers/svg");
const {
  warnIfSlideHasOverlaps,
  warnIfSlideElementsOutOfBounds,
} = require("./pptxgenjs_helpers/layout");
```

## 风格要求

- 颜色方案应不刺眼，使用柔和配色
- 每页结构清晰：标题 + 要点 / 图表 / 对比卡片
- 所有页面添加页脚（课程名称 + 页码）
- 尽量使用 SVG 插图来丰富视觉效果
- 适当使用图表（pptx.ChartType.bar / doughnut / line 等）

## 禁止

- 不要使用 `require("fs")` 读取外部文件
- 不要使用 `fetch` 或任何网络请求
- 不要修改 `pptxgenjs_helpers/` 目录中的代码
- 不要创建除目标 `.js` 和 `.pptx` 以外的文件
