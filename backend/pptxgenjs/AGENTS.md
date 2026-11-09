# PPT Generation Guide

You are working inside the `backend/pptxgenjs` runtime used to generate teaching PPT files with `pptxgenjs`.

## Available dependencies

- `pptxgenjs`: Node.js library for generating `.pptx` files
- `pptxgenjs_helpers/`: helper modules. Import each module directly; only these work in the execution sandbox:
  - `layout`: `warnIfSlideHasOverlaps`, `warnIfSlideElementsOutOfBounds`, `alignSlideElements`, `distributeSlideElements`, `getSlideDimensions`
  - `svg`: `svgToDataUri`, `sanitizeSvg`, `toDataUri` (draw diagrams as SVG, then `slide.addImage({ data })`)
  - `image`: `getImageDimensions`, `imageSizingContain`, `imageSizingCrop`
  - `latex`: `latexToSvgDataUri("a^2+b^2=c^2")` for math formulas (renders to an SVG image)
  - `code`: `codeToRuns(source, language)` for syntax-highlighted code text runs
  - `util`

## Execution sandbox

The generated script is run with the Node.js permission model:

- It can read only this runtime (`node_modules`, `pptxgenjs_helpers`) and its own working directory, and write only to its working directory.
- Child processes, worker threads, native addons and (on Node.js >= 25) network access are blocked; `process.env` contains no secrets.
- Therefore do NOT require `pptxgenjs_helpers/index`, `text` or `layout_builders` (they need the native `skia-canvas` addon), and do not fetch remote images at run time. Embed images as data URIs or files in the working directory.

## Working directory expectations

- The active working directory may be `output/<session-id>/` instead of the runtime root.
- Create the target `.js` file in the current working directory only.
- Save the generated `.pptx`, `.png`, and `.txt` artifacts in the current working directory only.
- When importing helpers from a nested `output/<session-id>/` directory, use relative paths like `../../pptxgenjs_helpers/...`.

## Generation rules

1. Generate one standalone `.js` file that can be executed directly with Node.js.
2. Save the PPT with `pptx.writeFile({ fileName: "output-file.pptx" })`.
3. Use `LAYOUT_WIDE` for slide size.
4. Keep the output compatible with Chinese content and use `Microsoft YaHei` where appropriate.
5. Do not create extra directories or write files outside the current working directory.

## Helper example

```javascript
const PptxGenJS = require("pptxgenjs");
const { imageSizingContain } = require("../../pptxgenjs_helpers/image");
const { svgToDataUri } = require("../../pptxgenjs_helpers/svg");
const { latexToSvgDataUri } = require("../../pptxgenjs_helpers/latex");
const {
  warnIfSlideHasOverlaps,
  warnIfSlideElementsOutOfBounds,
} = require("../../pptxgenjs_helpers/layout");
```

## Do not

- Do not modify files inside `pptxgenjs_helpers/`
- Do not write to absolute Windows paths
- Do not create temp directories outside the current working directory
