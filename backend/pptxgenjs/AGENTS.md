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
5. 语言设置为 `zh-CN`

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

## 禁止
- 不要修改 `pptxgenjs_helpers/` 目录中的代码
