# JavaScript SDK

> 面向 TypeSafe AI 的官方 JavaScript 与 TypeScript SDK（`@typesafe-ai/sdk`）。

用于 [TypeSafe AI](https://typesafe.ai) 的 JavaScript 和 TypeScript SDK。

## 快速开始

安装 SDK（需要 **Node.js 22** 或更新版本）：

```sh theme={null}
npm install @typesafe-ai/sdk
```

在环境中设置 `TYPESAFE_API_KEY`，然后创建并使用客户端：

```ts theme={null}
import { choice, TypeSafeClient } from "@typesafe-ai/sdk";

const client = new TypeSafeClient();
const response = await client.systemOne({
  state: { ticket: "I was charged twice. Please fix this ASAP." },
  questions: {
    category: choice("What is this ticket about?", {
      billing: null,
      technical: null,
      other: null,
    }),
  },
});

console.log(response.answers.category.choice);
```

答案类型会根据你定义的问题自动推断。该软件包包含 ESM、CommonJS 和 TypeScript 声明文件。

## 图像（Images）

使用 `image()` 从文件字节或 `Blob`/`File` 创建图像，或用 `Image.fromBase64()` 从 base64 文本创建。仅支持 PNG 或 JPEG（API 会从字节检测格式，WebP 与 GIF 会返回 `BadRequestError`）。

图像属于实验性功能，需携带 `TypeSafe-Danger-Zone-Images: true` 请求头启用：

```ts theme={null}
const client = new TypeSafeClient({
  defaultHeaders: { "TypeSafe-Danger-Zone-Images": "true" },
});
```

也可在单次调用的 `headers` 选项中传入。三种放图方式可以混用：

### 直接放入内容对象

```ts theme={null}
import { openAsBlob } from "node:fs";
import { image, noul, score, TypeSafeClient } from "@typesafe-ai/sdk";

const client = new TypeSafeClient();
const photo = image(await openAsBlob("returns/RMA-1042.jpg"));

const { answers } = await client.systemOne({
  state: { claim: "The mug arrived with a chipped rim.", photo },
  questions: {
    damaged: noul("Is the product in the photo damaged?"),
    severity: score("How severe is the damage?", ["none", "cosmetic", "unusable"]),
  },
});
console.log(answers.damaged.noul, answers.severity.score);
```

### 用 `withAssets` 写入文本

用 `withAssets` 标签模板在句子中引用图像，每张图无论引用几次只上传一次；用 `withAssets.join` 拼接图像数组：

```ts theme={null}
import { image, noul, TypeSafeClient, withAssets } from "@typesafe-ai/sdk";

const uploads = (form.getAll("photos") as File[]).map((file) => image(file));
const state = withAssets`The seller uploaded ${withAssets.join(uploads, ", ")}.`;
```

直接写进未加标签的模板字符串会在发请求前抛出 `TypeSafeError`。

### 用 `assets` 自定义引用键

当问题模板保存在配置中时，可在 `assets` 中显式指定引用键（建议使用 `<delivered>` 等不易冲突的定界符）：

```ts theme={null}
import { readFile } from "node:fs/promises";
import { image, noul, TypeSafeClient } from "@typesafe-ai/sdk";

const client = new TypeSafeClient();

const { answers } = await client.systemOne({
  state: "A customer returned <delivered>. The catalog photo is <catalog>.",
  questions: { matches: noul("Is <delivered> the product shown in <catalog>?") },
  assets: {
    "<delivered>": image(await readFile("returns/RMA-1042.jpg")),
    "<catalog>": image(await readFile("catalog/mug.png")),
  },
});
console.log(answers.matches.noul);
```

`assets` 中声明的每个键都必须在请求中被引用，否则 SDK 会在发送前抛出 `TypeSafeError`。

### 使用 `box` 定位目标

```ts theme={null}
import { openAsBlob } from "node:fs";
import { box, image, TypeSafeClient } from "@typesafe-ai/sdk";

const client = new TypeSafeClient();

const { answers } = await client.systemOne({
  state: image(await openAsBlob("returns/RMA-1042.jpg")),
  questions: { damage: box("The damaged area of the product") },
  model: "jev-preview",
});
const { top, bottom, left, right } = answers.damage.box;
```

含图请求会通过 `multipart/form-data` 上传，每张图像独立成一个文件分片。详见[图像输入（Images）](/images)与 [Box](/primitives/box)。

## 请求压缩

客户端默认用 **zstd** 压缩大于等于 **1 KiB** 的请求体，减少大状态上传体积与耗时。zstd 需要 **Node.js 22.15** 或更新版本；更早版本会发送未压缩请求体。如需关闭压缩，传入 `compression: false`：

```ts theme={null}
const client = new TypeSafeClient({ compression: false });
```

## 文档

在[中文版 Jev 开发文档](/introduction)或 [TypeSafe 官方文档](https://docs.typesafe.ai/)中了解更多用法。
查看 SDK 的 [client](https://github.com/typesafe-ai/typesafe-sdk-js/blob/v0.7.0/src/client.ts) 和 [types](https://github.com/typesafe-ai/typesafe-sdk-js/blob/v0.7.0/src/types.ts) 了解 API 选项与默认值。
