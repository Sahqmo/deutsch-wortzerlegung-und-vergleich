// 한 창에서 모든 서버를 띄운다: 분석 서비스(8000) + 분해 판정 서비스(8003) + 웹 서버(3000).
// 독일어 단어 트리(8001)는 잠시 닫아 두었다: 아래 TREE_ENABLED 를 true 로 바꾸면 다시 함께 뜬다 (next.config.mjs 의 TREE_ENABLED 도 함께).
// run.bat 이 준비(설치 확인)를 마친 뒤 `node dev-all.mjs` 로 부른다. 새 패키지 없이 Node 기본 기능만 쓴다.
//  - 로그는 한 창에 [nlp] [verify] [web] 머리말을 붙여 섞어 보여준다.
//  - 이미 그 포트에서 돌고 있는 서버는 건너뛴다(두 번 실행해도 겹치지 않는다).
//  - 하나가 멈추면 3초 뒤 다시 켠다. 그 사이 다른 프로그램이 포트를 잡았으면 다시 켜지 않는다.
//  - Ctrl+C 나 창 닫기로 전부 함께 끝난다.

import { spawn, execFile } from "node:child_process";
import { existsSync } from "node:fs";
import net from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const PY = path.join(ROOT, "nlp", ".venv", ...(process.platform === "win32" ? ["Scripts", "python.exe"] : ["bin", "python"]));
const RESTART_MS = 3000;
const TREE_ENABLED = false; // 단어 트리(/tree)를 잠시 닫아 두는 동안 false. 이미 떠 있는 8001 은 건드리지 않는다

const COLORS = { nlp: 36, tree: 32, verify: 34, web: 35 }; // 청록·초록·파랑·자주
const tag = (name) => `\x1b[${COLORS[name] ?? 37}m[${name}]\x1b[0m`;
const say = (msg) => console.log(`\x1b[33m[run]\x1b[0m ${msg}`);

const SERVICES = [
  {
    name: "nlp",
    port: 8000,
    cwd: path.join(ROOT, "nlp"),
    cmd: PY,
    args: ["-m", "uvicorn", "server:app", "--host", "127.0.0.1", "--port", "8000", "--reload"],
  },
  {
    name: "verify",
    port: 8003,
    cwd: path.join(ROOT, "verify"),
    cmd: PY,
    args: ["-m", "uvicorn", "verify_server:app", "--host", "127.0.0.1", "--port", "8003", "--reload"],
  },
  {
    name: "tree",
    port: 8001,
    disabled: !TREE_ENABLED,
    cwd: path.join(ROOT, "tree"),
    cmd: PY,
    args: ["-m", "uvicorn", "tree_server:app", "--host", "127.0.0.1", "--port", "8001", "--reload"],
    // 인덱스가 없으면 띄우지 않고 만드는 법을 알려 준다(메인 진단은 트리 없이도 돈다. /tree 만 안 된다)
    missing: () =>
      existsSync(path.join(ROOT, "tree", "tree.sqlite"))
        ? null
        : "tree\\tree.sqlite 가 없어서 단어 트리(8001)는 띄우지 않아요. 한 번 만들어 주세요(처음 약 18분): cd tree 후 ..\\nlp\\.venv\\Scripts\\python.exe build_index.py",
  },
  {
    name: "web",
    port: 3000,
    cwd: ROOT,
    cmd: "npm run dev",
    args: [],
    shell: true, // npm 은 Windows 에서 npm.cmd 라 셸로 부른다
  },
];

/** 그 포트에서 무언가 듣고 있는가 (IPv4·IPv6 둘 다 본다: next dev 는 :: 에서 들을 수 있다) */
function listening(port) {
  const probe = (host) =>
    new Promise((resolve) => {
      const s = net.createConnection({ host, port });
      const done = (ok) => {
        s.destroy();
        resolve(ok);
      };
      s.setTimeout(700, () => done(false));
      s.once("connect", () => done(true));
      s.once("error", () => done(false));
    });
  return probe("127.0.0.1").then((ok) => ok || probe("::1"));
}

/** 출력을 줄 단위로 나눠 머리말을 붙인다 */
function pipe(stream, name) {
  let buf = "";
  stream.setEncoding("utf8");
  stream.on("data", (chunk) => {
    buf += chunk;
    const lines = buf.split(/\r?\n/);
    buf = lines.pop() ?? "";
    for (const line of lines) console.log(`${tag(name)} ${line}`);
  });
  stream.on("end", () => buf && console.log(`${tag(name)} ${buf}`));
}

const children = new Map();
let stopping = false;

function start(svc) {
  const child = spawn(svc.cmd, svc.args, {
    cwd: svc.cwd,
    shell: Boolean(svc.shell),
    env: { ...process.env, PYTHONUNBUFFERED: "1", PYTHONIOENCODING: "utf-8", FORCE_COLOR: "1" },
    windowsHide: true,
  });
  children.set(svc.name, child);
  pipe(child.stdout, svc.name);
  pipe(child.stderr, svc.name);
  child.on("error", (err) => console.log(`${tag(svc.name)} 실행하지 못했어요: ${err.message}`));
  child.on("exit", async (code) => {
    children.delete(svc.name);
    if (stopping) return;
    say(`${svc.name} 가 멈췄어요(코드 ${code}). ${RESTART_MS / 1000}초 뒤 다시 켭니다.`);
    await new Promise((r) => setTimeout(r, RESTART_MS));
    if (stopping) return;
    if (await listening(svc.port)) {
      say(`포트 ${svc.port} 를 다른 프로그램이 쓰고 있어서 ${svc.name} 는 다시 켜지 않아요.`);
      return;
    }
    start(svc);
  });
}

/** 자식과 그 아래 프로세스까지 끝낸다 (Windows 는 셸 아래의 node 가 남지 않게 taskkill /T) */
function stopAll() {
  if (stopping) return;
  stopping = true;
  for (const child of children.values()) {
    if (child.pid === undefined) continue;
    if (process.platform === "win32") execFile("taskkill", ["/pid", String(child.pid), "/T", "/F"], () => {});
    else child.kill("SIGTERM");
  }
  setTimeout(() => process.exit(0), 800);
}
process.on("SIGINT", stopAll);
process.on("SIGTERM", stopAll);
process.on("SIGHUP", stopAll); // 창을 닫을 때

let started = 0;
for (const svc of SERVICES) {
  if (svc.disabled) continue;
  const why = svc.missing?.();
  if (why) {
    say(`\x1b[31m${why}\x1b[0m`);
    continue;
  }
  if (await listening(svc.port)) {
    say(`${svc.name}: 포트 ${svc.port} 에서 이미 돌고 있어서 그대로 둬요.`);
    continue;
  }
  say(`${svc.name} 를 포트 ${svc.port} 에서 켭니다.`);
  start(svc);
  started++;
}

if (started === 0) {
  say("모든 서버가 이미 돌고 있어요. 이 창은 닫아도 돼요.");
  process.exit(0);
}
say("Ctrl+C 를 누르거나 이 창을 닫으면 여기서 켠 서버가 모두 함께 꺼져요.");
