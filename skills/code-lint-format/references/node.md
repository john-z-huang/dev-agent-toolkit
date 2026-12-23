# Node.js 格式化与静态检查

用项目 Prettier 格式化、ESLint 检查，TypeScript 另跑已核实的类型检查脚本。记录范围和命令，失败先核对版本与开发依赖。

获准配置时只补缺项。以下为 npm 项目示例，先核实 [ESLint 运行时](https://eslint.org/docs/latest/use/getting-started#prerequisites)和 [typescript-eslint 兼容性](https://typescript-eslint.io/users/dependency-versions/)。ESLint 10 示例适用于 Node.js 20.19+（20.x）、22.13+（22.x）或 24+。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 在已获准配置的 npm 项目中添加开发依赖并更新锁文件
set -e
npm install --save-dev eslint@10 @eslint/js@10 globals eslint-config-prettier
npm install --save-dev --save-exact prettier@3
BASH
```

TypeScript 项目按需补兼容的 `typescript` 和 `typescript-eslint`，保留编译器版本。下列脚本合入 `package.json`。单配置可加 `"typecheck": "tsc --noEmit --project tsconfig.json"`，项目引用和框架沿用原入口。

```json
{
  "scripts": {
    "format": "prettier --write .",
    "format:check": "prettier --check .",
    "lint": "eslint ."
  }
}
```

`eslint.config.mjs` 混合项目示例如下。纯 JavaScript 去掉 `typescript-eslint` 导入、TypeScript 规则块和首组 TypeScript 后缀。`.js` 默认按模块处理，CommonJS 按文件指定 `sourceType`。浏览器、框架、测试分别配置全局变量。`eslint-config-prettier` 放在规则后。

```javascript
// 按文件类型配置规则，最后关闭与格式化冲突的检查
import js from "@eslint/js";
import prettier from "eslint-config-prettier/flat";
import { defineConfig, globalIgnores } from "eslint/config";
import globals from "globals";
import tseslint from "typescript-eslint";

export default defineConfig(
  globalIgnores(["**/dist/", "**/build/", "**/coverage/"]),
  {
    files: ["**/*.{js,mjs,cjs,ts,mts,cts,tsx}"],
    extends: [js.configs.recommended],
    languageOptions: { globals: globals.nodeBuiltin },
  },
  {
    files: ["**/*.{ts,mts,cts,tsx}"],
    extends: [tseslint.configs.recommended],
  },
  prettier,
);
```

在已有配置或 `.prettierrc.json` 中沿用项目风格。在 `.prettierignore` 排除构建产物、覆盖率和锁文件，ESLint 忽略项独立维护。参见 [Prettier 配置](https://prettier.io/docs/configuration)。

`format` 会写入所有未忽略的匹配文件。仅改指定文件时直接向已安装的 Prettier 传路径，不向已有 `.` 的脚本追加参数。

```bash
/opt/homebrew/bin/bash -s -- 'src/path with spaces.ts' <<'BASH'
# 将示例路径替换为本次允许格式化的文件
npm exec --no -- prettier --write -- "$@"
BASH
```

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 使用项目脚本只检查格式与规则
set -e
npm run format:check
npm run lint
BASH
```
