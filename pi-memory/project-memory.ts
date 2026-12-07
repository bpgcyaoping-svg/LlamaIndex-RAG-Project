/**
 * pi 项目长期记忆扩展（作业一）
 *
 * 四个动作：写入、按项目查找并读取、更新、删除。
 * 持久化：<项目工作目录>/.project-memory/memory.json（可用 PROJECT_MEMORY_FILE 覆盖）。
 *
 * 用法：
 *   pi -e ./pi-memory/project-memory.ts -p "把会话测试入口记到项目长期记忆里"
 */

import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { basename, dirname, join, resolve } from "node:path";
import { createHash } from "node:crypto";

type JsonSchema = Record<string, unknown>;

interface MemoryEntry {
  id: string;
  project: string;
  title: string;
  content: string;
  source: string[];
  tags: string[];
  created_at: string;
  updated_at: string;
  revision: number;
}

interface MemoryStore {
  version: number;
  project: string;
  file: string;
  entries: Record<string, MemoryEntry>;
}

const TOOL_WRITE = "project_memory_write";
const TOOL_READ = "project_memory_read";
const TOOL_UPDATE = "project_memory_update";
const TOOL_DELETE = "project_memory_delete";
const TOOL_READ_FILE = "project_read_file";

function nowIso(): string {
  return new Date().toISOString();
}

function memoryFilePath(): string {
  const override = process.env.PROJECT_MEMORY_FILE;
  if (override && override.trim()) return resolve(override);
  return join(process.cwd(), ".project-memory", "memory.json");
}

function projectName(): string {
  return process.env.PROJECT_MEMORY_PROJECT || basename(process.cwd()) || "default";
}

function emptyStore(file: string): MemoryStore {
  return { version: 1, project: projectName(), file, entries: {} };
}

function loadStore(): MemoryStore {
  const file = memoryFilePath();
  if (!existsSync(file)) return emptyStore(file);
  const raw = readFileSync(file, "utf8").trim();
  if (!raw) return emptyStore(file);
  const parsed = JSON.parse(raw) as Partial<MemoryStore>;
  return {
    version: typeof parsed.version === "number" ? parsed.version : 1,
    project: typeof parsed.project === "string" && parsed.project ? parsed.project : projectName(),
    file,
    entries: parsed.entries && typeof parsed.entries === "object" ? parsed.entries : {},
  };
}

function saveStore(store: MemoryStore): string {
  const file = store.file;
  mkdirSync(dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.tmp`;
  writeFileSync(tmp, `${JSON.stringify(store, null, 2)}\n`, "utf8");
  renameSync(tmp, file);
  return file;
}

function normalizeId(input: string): string {
  const cleaned = input
    .trim()
    .replace(/\\/g, "/")
    .replace(/^\/+|\/+$/g, "");
  const segments = cleaned
    .split("/")
    .map((segment) => segment.trim().replace(/\s+/g, "-"))
    .filter(Boolean);
  if (segments.length > 0) return segments.join("/");
  return `entry-${createHash("sha1").update(input).digest("hex").slice(0, 8)}`;
}

function slugify(input: string): string {
  const ascii = input
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[^\w\s/-]/g, "")
    .trim()
    .replace(/[\s_]+/g, "-")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "");
  if (ascii) return normalizeId(ascii);
  return `entry-${createHash("sha1").update(input).digest("hex").slice(0, 8)}`;
}

function normalizeSource(value: unknown): string[] {
  if (Array.isArray(value)) return value.filter((item): item is string => typeof item === "string" && item.trim() !== "");
  if (typeof value === "string" && value.trim() !== "") return [value.trim()];
  return [];
}

function requireText(value: unknown, field: string): string {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error(`${field} 不能为空`);
  }
  return value.trim();
}

function searchEntries(store: MemoryStore, query: string, limit: number): MemoryEntry[] {
  const needle = query.trim().toLowerCase();
  const all = Object.values(store.entries);
  if (needle === "") return all.slice(0, limit);
  const scored: Array<{ entry: MemoryEntry; score: number }> = [];
  for (const entry of all) {
    let score = 0;
    if (entry.id.toLowerCase().includes(needle)) score += 4;
    if (entry.title.toLowerCase().includes(needle)) score += 3;
    if (entry.content.toLowerCase().includes(needle)) score += 2;
    if (entry.tags.some((tag) => tag.toLowerCase().includes(needle))) score += 2;
    if (entry.source.some((src) => src.toLowerCase().includes(needle))) score += 1;
    if (score > 0) scored.push({ entry, score });
  }
  return scored
    .sort((left, right) => right.score - left.score || left.entry.id.localeCompare(right.entry.id))
    .slice(0, limit)
    .map((item) => item.entry);
}

function renderEntry(entry: MemoryEntry, full: boolean): string {
  const head = `- [${entry.id}] ${entry.title}（${entry.project} · rev ${entry.revision} · ${entry.updated_at}）`;
  if (!full) return head;
  const lines = [head, `  content: ${entry.content}`];
  if (entry.source.length) lines.push(`  source: ${entry.source.join("; ")}`);
  if (entry.tags.length) lines.push(`  tags: ${entry.tags.join(", ")}`);
  return lines.join("\n");
}

function memoryDigest(store: MemoryStore, maxChars = 4000): string {
  const entries = Object.values(store.entries);
  if (entries.length === 0) {
    return [
      "## 项目长期记忆（持久化）",
      `存储文件：${store.file}`,
      "当前还没有记录。读到值得跨会话复用的事实时，用 project_memory_write 写入。",
    ].join("\n");
  }
  const lines = entries.slice(0, 20).map((entry) => renderEntry(entry, false));
  let text = [
    "## 项目长期记忆（持久化）",
    `存储文件：${store.file}`,
    `当前项目：${store.project}；共 ${entries.length} 条记录。`,
    ...lines,
    "需要细节用 project_memory_read（可按 query 或 id）；维护用 project_memory_update / project_memory_delete。",
  ].join("\n");
  if (text.length > maxChars) text = `${text.slice(0, maxChars)}\n…（已截断）`;
  return text;
}

const WRITE_PARAMS: JsonSchema = {
  type: "object",
  properties: {
    id: { type: "string", description: "记录 ID，例如 testing/session-entry；不传则由 title 生成" },
    title: { type: "string", description: "一句话标题" },
    content: { type: "string", description: "记录正文：测试路径、运行命令、事实与结论" },
    source: {
      type: "array",
      items: { type: "string" },
      description: "来源文件或命令，例如 tests/test_session.py、docs/testing-guide.md",
    },
    tags: { type: "array", items: { type: "string" }, description: "标签，便于检索" },
  },
  required: ["title", "content"],
  additionalProperties: false,
};

const READ_PARAMS: JsonSchema = {
  type: "object",
  properties: {
    id: { type: "string", description: "按 ID 读全文；与 query 二选一" },
    query: { type: "string", description: "关键词检索标题、正文、标签与来源" },
    limit: { type: "number", description: "最多返回条数，默认 20" },
  },
  additionalProperties: false,
};

const UPDATE_PARAMS: JsonSchema = {
  type: "object",
  properties: {
    id: { type: "string", description: "要更新的记录 ID" },
    title: { type: "string", description: "新标题（可选）" },
    content: { type: "string", description: "新正文（可选）" },
    source: { type: "array", items: { type: "string" }, description: "新来源列表（可选）" },
    tags: { type: "array", items: { type: "string" }, description: "新标签列表（可选）" },
  },
  required: ["id"],
  additionalProperties: false,
};

const DELETE_PARAMS: JsonSchema = {
  type: "object",
  properties: {
    id: { type: "string", description: "要删除的记录 ID" },
  },
  required: ["id"],
  additionalProperties: false,
};

export default function projectMemoryExtension(pi: any) {
  pi.registerTool({
    name: TOOL_WRITE,
    label: "Project Memory Write",
    description:
      "把一条跨会话值得复用的项目事实写入项目长期记忆（JSON 持久化）。返回实际保存路径。已存在同 ID 时请改用 update。",
    parameters: WRITE_PARAMS,
    async execute(_toolCallId: string, params: Record<string, unknown>) {
      const store = loadStore();
      const title = requireText(params.title, "title");
      const content = requireText(params.content, "content");
      const id = typeof params.id === "string" && params.id.trim() ? normalizeId(params.id) : slugify(title);
      if (store.entries[id]) throw new Error(`记录 ${id} 已存在；更新请用 ${TOOL_UPDATE}`);
      const stamp = nowIso();
      const entry: MemoryEntry = {
        id,
        project: store.project,
        title,
        content,
        source: normalizeSource(params.source),
        tags: normalizeSource(params.tags),
        created_at: stamp,
        updated_at: stamp,
        revision: 1,
      };
      store.entries[id] = entry;
      const file = saveStore(store);
      return {
        content: [{ type: "text", text: `已写入项目长期记忆\nID: ${id}\n保存路径: ${file}\n\n${renderEntry(entry, true)}` }],
        details: { id, file, entry },
      };
    },
  });

  pi.registerTool({
    name: TOOL_READ,
    label: "Project Memory Read",
    description:
      "按项目查找并读取项目长期记忆。给 id 读一条全文；给 query 检索多条；都不给则列出当前项目的全部记录。",
    parameters: READ_PARAMS,
    async execute(_toolCallId: string, params: Record<string, unknown>) {
      const store = loadStore();
      const file = store.file;
      const id = typeof params.id === "string" && params.id.trim() ? normalizeId(params.id) : "";
      if (id) {
        const entry = store.entries[id];
        if (!entry) throw new Error(`${file} 中没有记录 ${id}`);
        return {
          content: [{ type: "text", text: `读取路径: ${file}\n\n${renderEntry(entry, true)}` }],
          details: { id, file, entry },
        };
      }
      const query = typeof params.query === "string" ? params.query : "";
      const limit = typeof params.limit === "number" && params.limit > 0 ? Math.min(params.limit, 100) : 20;
      const hits = searchEntries(store, query, limit);
      const total = Object.keys(store.entries).length;
      const body =
        hits.length === 0
          ? `当前项目 ${store.project} 有 ${total} 条记录，但没有命中「${query}」。`
          : [`当前项目 ${store.project} 有 ${total} 条记录，命中 ${hits.length} 条：`, ...hits.map((entry) => renderEntry(entry, true))].join("\n");
      return {
        content: [{ type: "text", text: `读取路径: ${file}\n\n${body}` }],
        details: { file, query, hits: hits.map((entry) => entry.id) },
      };
    },
  });

  pi.registerTool({
    name: TOOL_UPDATE,
    label: "Project Memory Update",
    description: "更新项目长期记忆中的一条记录（保留 created_at，递增 revision，刷新 updated_at）。",
    parameters: UPDATE_PARAMS,
    async execute(_toolCallId: string, params: Record<string, unknown>) {
      const store = loadStore();
      const rawId = requireText(params.id, "id");
      const id = normalizeId(rawId);
      const entry = store.entries[id];
      if (!entry) throw new Error(`${store.file} 中没有记录 ${id}；请先用 ${TOOL_READ} 确认 ID`);
      if (params.title !== undefined) entry.title = requireText(params.title, "title");
      if (params.content !== undefined) entry.content = requireText(params.content, "content");
      if (params.source !== undefined) entry.source = normalizeSource(params.source);
      if (params.tags !== undefined) entry.tags = normalizeSource(params.tags);
      entry.updated_at = nowIso();
      entry.revision += 1;
      const file = saveStore(store);
      return {
        content: [{ type: "text", text: `已更新项目长期记忆\n保存路径: ${file}\n\n${renderEntry(entry, true)}` }],
        details: { id, file, entry },
      };
    },
  });

  pi.registerTool({
    name: TOOL_DELETE,
    label: "Project Memory Delete",
    description: "删除项目长期记忆中的一条记录。",
    parameters: DELETE_PARAMS,
    async execute(_toolCallId: string, params: Record<string, unknown>) {
      const store = loadStore();
      const id = normalizeId(requireText(params.id, "id"));
      const entry = store.entries[id];
      if (!entry) throw new Error(`${store.file} 中没有记录 ${id}`);
      delete store.entries[id];
      const file = saveStore(store);
      return {
        content: [{ type: "text", text: `已删除记录 ${id}\n保存路径: ${file}\n剩余记录数: ${Object.keys(store.entries).length}` }],
        details: { id, file },
      };
    },
  });

  pi.registerTool({
    name: TOOL_READ_FILE,
    label: "Project Read File",
    description: "只读读取当前项目工作目录内的文本文件，用于核对记忆里记录的文件是否存在、内容是否一致。",
    parameters: {
      type: "object",
      properties: {
        path: { type: "string", description: "相对项目工作目录的文件路径，例如 tests/test_session.py" },
        max_chars: { type: "number", description: "最多返回字符数，默认 12000" },
      },
      required: ["path"],
      additionalProperties: false,
    },
    async execute(_toolCallId: string, params: Record<string, unknown>) {
      const root = process.cwd();
      const rel = requireText(params.path, "path").replace(/\\/g, "/");
      const target = resolve(root, rel);
      if (!target.startsWith(resolve(root))) throw new Error(`拒绝读取项目目录之外的路径：${rel}`);
      if (!existsSync(target)) throw new Error(`文件不存在：${rel}`);
      const maxChars = typeof params.max_chars === "number" && params.max_chars > 0 ? params.max_chars : 12000;
      const text = readFileSync(target, "utf8");
      const clipped = text.length > maxChars ? `${text.slice(0, maxChars)}\n…（截断，原文 ${text.length} 字符）` : text;
      return {
        content: [{ type: "text", text: `读取：${rel}\n\n${clipped}` }],
        details: { path: rel, chars: text.length },
      };
    },
  });

  // 每次开工前自动回读：把当前项目的记忆目录追加进系统提示词。
  pi.on("before_agent_start", async (event: any) => {
    const store = loadStore();
    return { systemPrompt: `${event.systemPrompt}\n\n${memoryDigest(store)}` };
  });
}
