// Runs in a disposable VS Code Extension Host, with a generated ZBS profile.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vscode = require("vscode");

const examples = [
  ["typescript", "example.ts", "esbenp.prettier-vscode",
    "const answer:number=42;\n", "const answer: number = 42;\n"],
  ["python", "example.py", "ms-python.black-formatter",
    "def answer( ):return 42\n", "def answer():\n    return 42\n"],
  ["go", "main.go", "golang.go",
    "package main\nfunc main(){println(42)}\n", "package main\n\nfunc main() { println(42) }\n"],
  ["rust", "src/main.rs", "rust-lang.rust-analyzer",
    "fn main(){let answer=42;}\n", "fn main() {\n    let answer = 42;\n}\n"],
];

async function check(folder, [language, filename, id, input, expected]) {
  const uri = vscode.Uri.joinPath(folder, filename);
  await vscode.workspace.fs.writeFile(uri, Buffer.from(input));
  const doc = await vscode.workspace.openTextDocument(uri);
  const editor = await vscode.window.showTextDocument(doc, {preview: false});
  assert.equal(doc.languageId, language);
  const config = vscode.workspace.getConfiguration("editor", doc);
  assert.equal(config.get("defaultFormatter"), id, language);
  const extension = vscode.extensions.getExtension(id);
  assert.ok(extension, "Missing " + id);
  await extension.activate();
  assert.ok(extension.isActive, "Inactive " + id);

  // Extension activation can open a welcome tab or a tool view. A provider
  // can return edits for the URI even when no text editor has focus.
  const deadline = Date.now() + 45000;
  let lastError;
  while (Date.now() < deadline) {
    try {
      const edits = await vscode.commands.executeCommand(
        "vscode.executeFormatDocumentProvider", uri, {tabSize: 4, insertSpaces: true});
      if (edits?.length) {
        await vscode.window.showTextDocument(doc, {
          viewColumn: editor.viewColumn,
          preserveFocus: false,
          preview: false,
        });
        assert.equal(vscode.window.activeTextEditor?.document.uri.fsPath, uri.fsPath);
        await vscode.commands.executeCommand("editor.action.formatDocument");
        if (doc.getText() !== input) break;
        lastError = "Format Document left the source unchanged";
      }
    } catch (error) {
      lastError = error;
    }
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  assert.equal(doc.getText(), expected, id + ": " + (lastError || "unexpected formatted text"));
  assert.ok(await doc.save(), "Could not save " + filename);
  assert.equal(fs.readFileSync(uri.fsPath, "utf8"), expected);
  return id + "@" + extension.packageJSON.version;
}

exports.run = async () => {
  const folder = vscode.workspace.workspaceFolders[0].uri;
  assert.equal(folder.fsPath, path.join(path.dirname(__dirname), "sample"));
  const results = {};
  for (const example of examples) {
    try {
      results[example[0]] = {provider: await check(folder, example)};
    } catch (error) {
      results[example[0]] = {error: error.stack || String(error)};
    }
    fs.writeFileSync(path.join(__dirname, "results.json"), JSON.stringify(results));
  }
  assert.ok(Object.values(results).every(r => r.provider), JSON.stringify(results));
};
