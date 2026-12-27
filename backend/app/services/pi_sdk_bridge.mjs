/**
 * PiAgent SDK 桥接：让 AgentFlow 的「自定义模型」走 Pi 官方 SDK。
 *
 * 由 Python 侧 PiAgentRunner 以 `node pi_sdk_bridge.mjs <config.json>` 启动。
 * 配置文件由 Python 写到临时目录，包含：
 *   {
 *     "cwd": "<工作区绝对路径>",
 *     "prompt": "<完整任务提示词>",
 *     "systemPrompt": "<系统提示词>",
 *     "skills": ["<SKILL.md 路径>", "..."],
 *     "model": { "provider": "af-custom", "baseUrl": "...", "apiKey": "...", "id": "..." }
 *   }
 *
 * 输出与 `pi --mode json` 兼容的 JSON-lines 事件到 stdout，
 * 让 Python 侧复用同一个 PiEventParser / 产物收集 / 超时终止逻辑。
 *
 * 依赖：全局安装的 @earendil-works/pi-coding-agent（与 pi CLI 同源）。
 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

const require = createRequire(import.meta.url);

async function resolveSdk() {
  const candidates = [
    "@earendil-works/pi-coding-agent",
    path.join(
      os.homedir(),
      "AppData", "Roaming", "npm", "node_modules",
      "@earendil-works", "pi-coding-agent",
    ),
  ];
  for (const candidate of candidates) {
    try {
      // 新版 Pi 只导出 ESM 的 import 入口。全局目录需先解析到入口文件。
      const specifier = path.isAbsolute(candidate)
        ? pathToFileURL(require.resolve(candidate)).href
        : candidate;
      return await import(specifier);
    } catch {
      // 兼容只提供 CommonJS 入口或通过 NODE_PATH 安装的旧版本。
      try {
        return require(candidate);
      } catch {
        // 继续找下一个位置
      }
    }
  }
  throw new Error(
    "找不到 @earendil-works/pi-coding-agent SDK，请先安装：npm install -g @earendil-works/pi-coding-agent",
  );
}

const emit = (event) => {
  process.stdout.write(JSON.stringify(event) + "\n");
};

async function main() {
  const configPath = process.argv[2];
  if (!configPath) {
    throw new Error("缺少配置文件路径参数");
  }
  const cfg = JSON.parse(fs.readFileSync(configPath, "utf8"));
  const sdk = await resolveSdk();
  const { createAgentSession, ModelRuntime, SessionManager, DefaultResourceLoader, getAgentDir } = sdk;

  const cwd = cfg.cwd || process.cwd();
  const modelInfo = cfg.model || {};
  const provider = modelInfo.provider || "af-custom";
  const modelId = modelInfo.id || modelInfo.model;
  if (!modelId) {
    throw new Error("自定义模型配置缺少模型名");
  }

  // 动态生成 models.json / auth.json，把用户填的端点与密钥注入 SDK。
  // 密钥只经环境变量 AF_PI_API_KEY 传递，models.json 里用 ${AF_PI_API_KEY}
  // 插值，避免明文密钥落到磁盘；进程退出前删除临时目录。
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "af-pi-sdk-"));
  const modelsPath = path.join(tmpDir, "models.json");
  const authPath = path.join(tmpDir, "auth.json");
  const apiKey = process.env.AF_PI_API_KEY || modelInfo.apiKey || "";
  const modelsDoc = {
    providers: {
      [provider]: {
        baseUrl: modelInfo.baseUrl || "",
        api: "openai-completions",
        apiKey: apiKey ? "${AF_PI_API_KEY}" : "not-needed",
        models: [{ id: modelId }],
      },
    },
  };
  fs.writeFileSync(modelsPath, JSON.stringify(modelsDoc, "utf8"));
  fs.writeFileSync(authPath, JSON.stringify({}, "utf8"));

  let session;
  try {
    const modelRuntime = await ModelRuntime.create({ modelsPath, authPath, refreshOnCreate: false });
    const model = modelRuntime.getModel(provider, modelId);
    if (!model) {
      throw new Error(`SDK 未找到自定义模型：${provider}/${modelId}`);
    }

    // CLI 的 --skill 会把 SKILL.md 注入系统提示词；这里直接把文件内容拼到
    // systemPrompt 末尾，避免依赖 SDK 的 skillsOverride 细节，行为更稳定。
    let systemPrompt = cfg.systemPrompt || "";
    if (Array.isArray(cfg.skills) && cfg.skills.length) {
      const blocks = cfg.skills
        .filter((file) => fs.existsSync(file))
        .map((file) => {
          const name = path.basename(path.dirname(file)) || path.basename(file);
          return `## 技能：${name}\n${fs.readFileSync(file, "utf8")}`;
        });
      if (blocks.length) {
        systemPrompt = systemPrompt + "\n\n" + blocks.join("\n\n");
      }
    }

    const loader = new DefaultResourceLoader({
      cwd,
      agentDir: getAgentDir(),
      systemPromptOverride: () => systemPrompt,
      appendSystemPromptOverride: () => [],
    });
    await loader.reload();

    const created = await createAgentSession({
      cwd,
      model,
      modelRuntime,
      resourceLoader: loader,
      sessionManager: cfg.sessionFile
        ? SessionManager.open(cfg.sessionFile, undefined, cwd)
        : SessionManager.inMemory(),
    });
    session = created.session;

    let settled = false;
    session.subscribe((event) => {
      const type = event.type;
      if (type === "turn_start") {
        emit({ type: "turn_start" });
      } else if (type === "message_start") {
        emit({ type: "message_start", message: { role: event.message?.role || "assistant" } });
      } else if (type === "message_update") {
        // 去掉 partial 累积快照，只保留 delta，与 CLI 的 json-event 协议一致
        const ae = event.assistantMessageEvent;
        if (ae) {
          const clean = { type: ae.type };
          for (const key of ["delta", "name", "toolName", "toolCallId", "arguments"]) {
            if (ae[key] !== undefined) clean[key] = ae[key];
          }
          emit({ type: "message_update", assistantMessageEvent: clean });
        }
      } else if (type === "message_end") {
        emit({ type: "message_end", message: { role: event.message?.role || "assistant" } });
      } else if (type === "agent_end" || type === "agent_settled") {
        if (!settled) {
          settled = true;
          emit({ type: "agent_end" });
        }
      }
    });

    await session.prompt(cfg.prompt || "");
    if (!settled) {
      settled = true;
      emit({ type: "agent_end" });
    }
    emit({ type: "done", returncode: 0 });
  } finally {
    try {
      session?.dispose();
    } catch {
      // 退出阶段忽略清理异常
    }
    try {
      fs.rmSync(tmpDir, { recursive: true, force: true });
    } catch {
      // 临时目录清理失败不影响主流程
    }
  }
}

main().catch((err) => {
  process.stderr.write(String(err?.stack || err) + "\n");
  emit({ type: "error", content: String(err?.message || err) });
  process.exitCode = 1;
});
