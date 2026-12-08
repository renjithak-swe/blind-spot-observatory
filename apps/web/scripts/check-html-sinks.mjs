#!/usr/bin/env node
// Fails when web source uses a raw-HTML or code-from-string sink (M02-S1A, C5 regression guard).
// Syntax-aware: parses every .ts/.tsx file with the TypeScript compiler API (already a devDependency),
// so comments, strings and look-alike names do not count, and `el["innerHTML"] = x` does.
//   node scripts/check-html-sinks.mjs              scan src/
//   node scripts/check-html-sinks.mjs --self-test  check the detector on built-in samples
// Exit 0 clean, 1 findings (or nothing scanned).
// Limits: dynamic keys (el[k] = v, { [k]: v }), aliasing (const f = el.insertAdjacentHTML) and sinks inside
// third-party code are not seen. A sanitiser is not a reason to allowlist (D-S1-2).
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";

const WEB = fileURLToPath(new URL("..", import.meta.url));
const PROPERTY_WRITES = new Set(["innerHTML", "outerHTML", "srcdoc"]);
const METHOD_CALLS = new Set(["insertAdjacentHTML", "setHTML", "setHTMLUnsafe", "createContextualFragment", "parseHTMLUnsafe"]);
const DOCUMENT_CALLS = new Set(["write", "writeln"]);
const JSX_ATTRS = new Set(["dangerouslySetInnerHTML", "srcDoc", "srcdoc"]);
const GLOBAL_CODE = new Set(["eval", "Function"]);
const STRING_TIMERS = new Set(["setTimeout", "setInterval"]);
// "path:line" -> reason. Empty on purpose; any entry needs review and a DECISION_LOG row.
const ALLOW = new Map();

function memberName(node) {
  if (ts.isPropertyAccessExpression(node)) return node.name.text;
  if (ts.isElementAccessExpression(node) && ts.isStringLiteralLike(node.argumentExpression)) {
    return node.argumentExpression.text;
  }
  return undefined;
}

function isAssignment(kind) {
  return kind >= ts.SyntaxKind.FirstAssignment && kind <= ts.SyntaxKind.LastAssignment;
}

export function findSinks(fileName, text) {
  const kind = fileName.endsWith(".tsx") ? ts.ScriptKind.TSX : ts.ScriptKind.TS;
  const sf = ts.createSourceFile(fileName, text, ts.ScriptTarget.Latest, true, kind);
  const found = [];
  const add = (node, rule) => {
    const { line, character } = sf.getLineAndCharacterOfPosition(node.getStart(sf));
    found.push({ line: line + 1, col: character + 1, rule });
  };
  const visit = (node) => {
    if (ts.isBinaryExpression(node) && isAssignment(node.operatorToken.kind)) {
      const name = memberName(node.left);
      if (name && PROPERTY_WRITES.has(name)) add(node, `write to .${name}`);
    }
    if (ts.isCallExpression(node) || ts.isNewExpression(node)) {
      const callee = node.expression;
      const name = memberName(callee);
      if (name && METHOD_CALLS.has(name)) add(node, `call .${name}()`);
      if (name && DOCUMENT_CALLS.has(name) && ts.isIdentifier(callee.expression) && callee.expression.text === "document") {
        add(node, `call document.${name}()`);
      }
      if (name === "setAttribute" && node.arguments?.[0] && ts.isStringLiteralLike(node.arguments[0])) {
        const attr = node.arguments[0].text.toLowerCase();
        if (attr === "srcdoc" || attr.startsWith("on")) add(node, `setAttribute("${attr}")`);
      }
      if (ts.isIdentifier(callee) && GLOBAL_CODE.has(callee.text)) add(node, `${callee.text}() from a string`);
      if (ts.isIdentifier(callee) && STRING_TIMERS.has(callee.text) && node.arguments?.[0] && ts.isStringLiteralLike(node.arguments[0])) {
        add(node, `${callee.text}() with a string`);
      }
    }
    if (ts.isJsxAttribute(node) && JSX_ATTRS.has(node.name.getText(sf))) add(node, `JSX ${node.name.getText(sf)}`);
    // Object literals reach sinks via Object.assign(el, {...}), createElement props or JSX spread.
    if ((ts.isPropertyAssignment(node) || ts.isShorthandPropertyAssignment(node)) && node.name) {
      const key = ts.isIdentifier(node.name) || ts.isStringLiteralLike(node.name) ? node.name.text : undefined;
      if (key && (PROPERTY_WRITES.has(key) || JSX_ATTRS.has(key))) add(node, `object key ${key}`);
    }
    if (ts.isCallExpression(node) && memberName(node.expression) === "set" && ts.isIdentifier(node.expression.expression)
        && node.expression.expression.text === "Reflect" && node.arguments[1] && ts.isStringLiteralLike(node.arguments[1])
        && PROPERTY_WRITES.has(node.arguments[1].text)) {
      add(node, `Reflect.set ${node.arguments[1].text}`);
    }
    ts.forEachChild(node, visit);
  };
  visit(sf);
  return found;
}

function sourceFiles(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = join(dir, e.name);
    if (e.isDirectory()) return sourceFiles(p);
    return /\.(ts|tsx)$/.test(e.name) && !e.name.endsWith(".d.ts") ? [p] : [];
  });
}

function selfTest() {
  const cases = [
    ["a.ts", "el.innerHTML = x;", 1],
    ["a.ts", 'el["innerHTML"] = x;', 1],
    ["a.ts", "el.outerHTML += x;", 1],
    ["a.ts", "frame.srcdoc = x;", 1],
    ["a.ts", 'el.insertAdjacentHTML("beforeend", x);', 1],
    ["a.ts", "new maplibregl.Popup().setLngLat(p).setHTML(`<p>${x}</p>`).addTo(m);", 1],
    ["a.ts", "range.createContextualFragment(x);", 1],
    ["a.ts", "document.write(x);", 1],
    ["a.ts", 'el.setAttribute("onclick", x); el.setAttribute("srcdoc", y);', 2],
    ["a.ts", 'eval(x); new Function("return 1"); setTimeout("alert(1)", 1);', 3],
    ["a.tsx", "const c = <div dangerouslySetInnerHTML={{ __html: x }} />;", 1],
    ["a.tsx", "const c = <iframe srcDoc={x} />;", 1],
    ["a.ts", "Object.assign(el, { innerHTML: x }); Reflect.set(el, \"outerHTML\", x);", 2],
    ["a.ts", 'React.createElement("div", { dangerouslySetInnerHTML: { __html: x } });', 1],
    ["a.tsx", "const c = <div {...{ dangerouslySetInnerHTML: { __html: x } }} />;", 1],
    ["a.ts", "el?.insertAdjacentHTML('afterend', x); popup?.setHTML?.(x);", 2],
    ["a.ts", "el[`innerHTML`] = x; (el as HTMLElement)['outerHTML'] = x;", 2],
    ["a.ts", "if (el) (el.innerHTML = x);", 1],
    ["a.tsx", "const c = <iframe srcdoc={x} />;", 1],
    // must NOT be flagged
    ["a.ts", "const o = { html: x, text: el.innerHTML }; Reflect.get(el, 'innerHTML');", 0],
    ["a.ts", "// el.innerHTML = x; setHTML(x)\nconst s = 'el.innerHTML = x';", 0],
    ["a.ts", "const t = el.innerHTML; popup.setDOMContent(node); el.textContent = x;", 0],
    ["a.ts", 'writer.write(x); el.setAttribute("class", x); setTimeout(() => f(), 1);', 0],
    ["a.tsx", "const c = <p title={x}>{x}</p>;", 0],
  ];
  for (const [file, code, want] of cases) {
    const got = findSinks(file, code).length;
    if (got !== want) throw new Error(`self-test: ${JSON.stringify(code)} gave ${got}, want ${want}`);
  }
  console.log(`html-sinks: self-test ok (${cases.length} cases)`);
}

function main() {
  if (process.argv.includes("--self-test")) return selfTest();
  const files = sourceFiles(join(WEB, "src"));
  if (files.length === 0) {
    console.error("html-sinks: FAIL, no source files found");
    process.exit(1);
  }
  const bad = [];
  for (const f of files) {
    const rel = relative(WEB, f);
    for (const s of findSinks(f, readFileSync(f, "utf8"))) {
      const key = `${rel}:${s.line}`;
      if (ALLOW.has(key)) console.log(`html-sinks: allowed ${key} ${s.rule} (${ALLOW.get(key)})`);
      else bad.push(`  ${rel}:${s.line}:${s.col} ${s.rule}`);
    }
  }
  if (bad.length) {
    console.error("html-sinks: FAIL, raw-HTML / code-from-string sinks (render text with textContent or JSX):\n" + bad.join("\n"));
    process.exit(1);
  }
  console.log(`html-sinks: ok (${files.length} files parsed)`);
}

main();
